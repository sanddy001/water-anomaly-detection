from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
import pandas as pd
import io
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from app.core.preprocessing import reconstruct_sequences, handle_missing_values, add_temporal_features
from app.core.models.anomaly_arima import fit_arima_model, detect_anomalies_arima
from app.core.models.clustering import extract_features, cluster_users, predict_cluster
from pydantic import BaseModel
from typing import Optional
import asyncio
import random
from datetime import datetime
import numpy as np # Ensure numpy is available
import glob

# Path Handling
BASE_DIR = Path(__file__).resolve().parent.parent.parent # reach root (water-anomaly-detection)
DATA_PATH = BASE_DIR / "synthetic_daiad_data.csv"
FRONTEND_DIR = BASE_DIR / "frontend"
DATASETS_DIR = BASE_DIR / "backend" / "datasets"
MODEL_PATH = BASE_DIR / "backend" / "kmeans_model.pkl"
STATE_FILE = BASE_DIR / "backend" / "system_state.json"

import logging

# Setup Logging
logging.basicConfig(filename='backend_error.log', level=logging.ERROR, 
                    format='%(asctime)s %(levelname)s:%(message)s')

PROCESSED_DATA = None
ANOMALY_RESULTS = {}
CLUSTERING_RESULTS = {}
METRICS_CACHE = {"mse": 0, "rmse": 0, "silhouette_score": 0}
FORECAST_CACHE = {} # deviceId -> List[{time, forecast}]

import math
import numpy as np

# In-Memory Simulation State
ACTIVE_SIMULATIONS = {} # deviceId -> { current_total, hour_index }
SIMULATION_TASK = None


import json

def save_state():
    """Persist analysis results to disk."""
    try:
        state = {
            "ANOMALY_RESULTS": ANOMALY_RESULTS,
            "CLUSTERING_RESULTS": CLUSTERING_RESULTS,
            "METRICS_CACHE": METRICS_CACHE,
            "FORECAST_CACHE": FORECAST_CACHE
        }
        with open(STATE_FILE, 'w') as f:
            json.dump(state, f)
        print("System state saved successfully.")
    except Exception as e:
        print(f"Error saving state: {e}")

def load_state():
    """Load analysis results from disk."""
    global ANOMALY_RESULTS, CLUSTERING_RESULTS, METRICS_CACHE, FORECAST_CACHE
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                state = json.load(f)
                ANOMALY_RESULTS = state.get("ANOMALY_RESULTS", {})
                CLUSTERING_RESULTS = state.get("CLUSTERING_RESULTS", {})
                METRICS_CACHE = state.get("METRICS_CACHE", {"mse": 0, "rmse": 0, "silhouette_score": 0})
                FORECAST_CACHE = state.get("FORECAST_CACHE", {})
            print("System state loaded successfully.")
            return True
        except Exception as e:
            print(f"Error loading state: {e}")
    return False

def df_to_json_safe(df):
    """Convert DataFrame to JSON-safe list of dicts, handling NaN/Inf values."""
    result = []
    for _, row in df.iterrows():
        record = {}
        for col in df.columns:
            val = row[col]
            # Handle NaN, Inf, -Inf
            if pd.isna(val):
                record[col] = None
            elif isinstance(val, (float, np.floating)):
                if math.isnan(val) or math.isinf(val):
                    record[col] = None
                else:
                    record[col] = float(val)
            elif isinstance(val, (np.integer,)):
                record[col] = int(val)
            else:
                record[col] = val
        result.append(record)
    return result

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load data on startup if exists
    load_state() 
    
    if os.path.exists(DATA_PATH):
        print(f"Loading initial data from {DATA_PATH}")
        try:
            df = pd.read_csv(DATA_PATH)
            # Fix for Mixed Date Formats (ISO8601 vs custom)
            if 'time' in df.columns or 'timestamp' in df.columns:
                 col = 'time' if 'time' in df.columns else 'timestamp'
                 # Normalize mixed timezone aware / naive datetimes into UTC naive
                 df[col] = pd.to_datetime(df[col], format='mixed', errors='coerce', utc=True)
                 try:
                     df[col] = df[col].dt.tz_convert('UTC').dt.tz_localize(None)
                 except Exception:
                     pass
                 
            # Basic validation
            if not df.empty:
                # Normalize columns (Fix for meter_id vs deviceId)
                mapping = {
                    'meter_id': 'deviceId',
                    'timestamp': 'time',
                    'volume_total': 'totalConsume',
                    'flow_rate': 'consume'
                }
                df.rename(columns=mapping, inplace=True)
                
                # Overwrite file with corrected columns to prevent future issues
                if 'meter_id' in pd.read_csv(DATA_PATH, nrows=1).columns:
                     df.to_csv(DATA_PATH, index=False)
                     
                print("Data loaded and normalized successfully.")
        except Exception as e:
            print(f"Error loading initial data: {e}")
            logging.error(f"Error loading initial data: {e}")
            
    # Start Simulation Background Task
    global SIMULATION_TASK
    SIMULATION_TASK = asyncio.create_task(run_simulation_loop())
    
    # OPTIMIZATION: Auto-Run Analysis on Startup
    # This prevents the "empty dashboard" issue.
    # if os.path.exists(DATA_PATH) or (os.path.exists(DATASETS_DIR) and glob.glob(str(DATASETS_DIR / "*.csv"))):
    #     print("Startup: auto-running analysis on existing datasets...")
    #     try:
    #          # Run in a separate thread/task so we don't block startup? 
    #          # For simplicity in this sync implementation, we call it directly, 
    #          # but strictly it should be background. However, since we want data READY, synchronous is okay for now.
    #          # Or better, loop.run_in_executor
    #          loop = asyncio.get_running_loop()
    #          loop.run_in_executor(None, train_and_detect)
    #          print("Startup: Analysis triggered successfully.")
    #     except Exception as e:
    #          print(f"Startup Analysis Failed: {e}")
    
    yield
    print("Shutting down")
    if SIMULATION_TASK:
        SIMULATION_TASK.cancel()

app = FastAPI(title="Water Consumption Anomaly Detection", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve Static Files
# Mount frontend as static for assets (css/js)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.get("/")
def read_root():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.post("/upload")
async def upload_data(file: UploadFile = File(...)):
    """
    Upload a CSV dataset. Map columns if necessary.
    Stops any active simulation to ensure clean analysis of the uploaded file.
    """
    global SIMULATION_TASK, PROCESSED_DATA, ACTIVE_SIMULATIONS
    
    # 1. Stop Background Simulation
    if SIMULATION_TASK:
        SIMULATION_TASK.cancel()
        SIMULATION_TASK = None
        print("Simulation stopped for static file analysis.")
        
    # 2. Clear In-Memory State
    PROCESSED_DATA = None
    ACTIVE_SIMULATIONS = {}
    ANOMALY_RESULTS = {}
    CLUSTERING_RESULTS = {}
    METRICS_CACHE = {"mse": 0, "rmse": 0, "silhouette_score": 0}
    
    file_extension = file.filename.split('.')[-1].lower()
    try:
        content = await file.read()
        if file_extension in ['xlsx', 'xls']:
            df = pd.read_excel(io.BytesIO(content), engine='openpyxl')
        else:
            df = pd.read_csv(io.BytesIO(content))
        
        # SMART MAPPING LOGIC
        # 1. Normalize headers (lowercase, strip)
        df.columns = [c.strip().lower() for c in df.columns]
        
        # 2. Flexible Mapping Dictionary
        column_map = {
            # Target: [Possible Variants]
            'deviceId': ['meter_id', 'meterid', 'device_id', 'deviceid', 'id', 'meter', 'meter number'],
            'time': ['timestamp', 'date', 'datetime', 'time', 't', 'service end date', 'revenue month'],
            'consume': ['flow_rate', 'flow', 'value', 'usage', 'consumption', 'reading', 'water_usage_m3', 'water_usage', 'consumption (hcf)', 'water_consumption'],
            'totalConsume': ['volume_total', 'total_volume', 'total', 'accumulated', 'reading_total', 'current charges'],
            'userId': ['user_id', 'userid', 'customer_id', 'account', 'account name']
        }
        
        # Track if we need conversion (m3/HCF -> L)
        conversion_factor = 1.0
        
        for target, variants in column_map.items():
            if target not in df.columns:
                for variant in variants:
                    if variant in df.columns:
                        # Check for unit in name
                        if target == 'consume':
                            if 'm3' in variant:
                                 conversion_factor = 1000.0
                            elif 'hcf' in variant:
                                 conversion_factor = 2831.68 # 1 HCF = 2831.68 Liters
                             
                        df.rename(columns={variant: target}, inplace=True)
                        break
        
        # Apply Conversion
        if conversion_factor != 1.0:
             print(f"Detected Unit Conversion. Factor: {conversion_factor}")
             df['consume'] = df['consume'] * conversion_factor

        # 3. Default Injection & Calculations
        # Ensure deviceId
        if 'deviceId' not in df.columns:
            # If completely missing, generate a generic one or error if strictly needed.
            # Allowing generic for robustness.
            df['deviceId'] = 'UNKNOWN_METER_01'
            
        # Ensure userId (Fallback to deviceId)
        if 'userId' not in df.columns:
            df['userId'] = df['deviceId']
            
        # Ensure Total Consume (Calculate if missing)
        if 'totalConsume' not in df.columns and 'consume' in df.columns:
            # Simple cumulative sum assumption
            df['totalConsume'] = df.groupby('deviceId')['consume'].cumsum()
        elif 'totalConsume' not in df.columns:
             df['totalConsume'] = 0.0

        # Validate strictly required minimums
        if 'time' not in df.columns or 'consume' not in df.columns:
             error_msg = f"Upload Failed: Could not find 'time' or 'consumption' columns. Found: {list(df.columns)}"
             logging.error(error_msg)
             raise HTTPException(status_code=400, detail=error_msg)
        
        # Replace NaN values with None for JSON compatibility
        df = df.where(pd.notnull(df), None)
        
        # Save to disk
        print(f"Saving uploaded data to {DATA_PATH}...")
        df.to_csv(DATA_PATH, index=False)
        print(f"Saved {len(df)} rows to disk.")
        
        # Return JSON-safe response
        return {"message": "Data uploaded successfully", "rows": int(len(df))}
    except Exception as e:
        print(f"Upload error: {e}")
        logging.error(f"Upload exception: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

class StreamingData(BaseModel):
    deviceId: str
    time: str
    consume: float
    totalConsume: float
    userId: Optional[str] = None

@app.post("/stream")
async def stream_data(data: StreamingData):
    """
    Ingest a single data point from a smart meter.
    Appends to in-memory dataset and auto-saves to disk periodically.
    """
    global PROCESSED_DATA
    
    try:
        new_row = {
            "deviceId": data.deviceId,
            "time": data.time,
            "consume": data.consume,
            "totalConsume": data.totalConsume,
            "userId": data.userId if data.userId else data.deviceId
        }
        
        # 1. Update In-Memory Data
        new_df = pd.DataFrame([new_row])
        
        # Preprocess the new row immediately (add temporal features)
        new_df['time'] = pd.to_datetime(new_df['time'], utc=True, errors='coerce')
        try:
            new_df['time'] = new_df['time'].dt.tz_convert('UTC').dt.tz_localize(None)
        except Exception:
            pass
        new_df['hour_of_day'] = new_df['time'].dt.hour
        new_df['day_of_week'] = new_df['time'].dt.dayofweek
        new_df['is_weekend'] = new_df['day_of_week'].isin([5, 6]).astype(int)
        new_df['hour_sin'] = np.sin(2 * np.pi * new_df['hour_of_day'] / 24)
        new_df['hour_cos'] = np.cos(2 * np.pi * new_df['hour_of_day'] / 24)
        
        if PROCESSED_DATA is not None:
            PROCESSED_DATA = pd.concat([PROCESSED_DATA, new_df], ignore_index=True)
        else:
            PROCESSED_DATA = new_df

        # 2. Persist to Disk
        # We must align columns with the existing CSV to avoid corruption
        if os.path.exists(DATA_PATH):
            try:
                # Read just the header to get column order
                existing_cols = pd.read_csv(DATA_PATH, nrows=0).columns.tolist()
            except:
                 # Fallback if file is empty/corrupt
                 existing_cols = ["id", "userId", "deviceId", "time", "consume", "totalConsume", "isAtHome", "isAnomalous"]
        else:
            existing_cols = ["id", "userId", "deviceId", "time", "consume", "totalConsume", "isAtHome", "isAnomalous"]

        # Prepare formatting for save
        save_df = pd.DataFrame([new_row])
        
        # Ensure correct columns (fill missing with defaults)
        for col in existing_cols:
            if col not in save_df.columns:
                if col == 'id':
                    save_df[col] = int(time.time() * 1000) # Fake ID
                elif col == 'isAtHome':
                    save_df[col] = 'U'
                elif col == 'isAnomalous':
                    save_df[col] = 0
                else:
                    save_df[col] = None
                    
        # Reorder to match file
        save_df = save_df[existing_cols]
        
        # Append
        header = not os.path.exists(DATA_PATH)
        save_df.to_csv(DATA_PATH, mode='a', header=header, index=False)
        
        return {"status": "success", "message": "Data stream received"}
        
    except Exception as e:
        print(f"Stream Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/connect-meter")
async def connect_meter(deviceId: str):
    """
    Simulates connecting a physical smart meter to the system.
    Returns a configuration object.
    """
    return {
        "status": "connected",
        "deviceId": deviceId,
        "config": {
            "report_interval_seconds": 120,
            "endpoint": "/stream"
        },
        "message": f"Meter {deviceId} successfully registered."
    }

@app.post("/verify-key")
async def verify_key(key: str, deviceId: str):
    """
    Verifies API Key. If it's a demo key, starts a virtual simulation for this device.
    """
    if key == "DEMO_KEY_123":
        # Start Simulation for this device
        if deviceId not in ACTIVE_SIMULATIONS:
            ACTIVE_SIMULATIONS[deviceId] = {
                "total_consume": 1000.0 + random.uniform(0, 500),
                "hour_index": datetime.now().hour
            }
        return {"status": "success", "message": f"Global API Key Verified. Virtual Stream started for {deviceId}."}
    
    if key.startswith("sk_live_"):
         return {"status": "success", "message": "Physical Meter Key Verified. Waiting for data stream...", "mode": "physical"}
         
    raise HTTPException(status_code=401, detail="Invalid API Key")

async def run_simulation_loop():
    """
    Background task to generate data for virtual meters.
    """
    print("Starting In-Process Simulation Loop...")
    while True:
        try:
            if ACTIVE_SIMULATIONS:
                current_time = datetime.now()
                hour = current_time.hour
                
                for device_id, state in ACTIVE_SIMULATIONS.items():
                    # Generate logical reading
                    # Diurnal pattern
                    if 2 <= hour <= 5: factor = 0.1
                    elif 6 <= hour <= 9: factor = 2.0
                    elif 17 <= hour <= 21: factor = 1.5
                    else: factor = 1.0
                    
                    flow = random.normalvariate(10.0 * factor, 2.0)
                    flow = max(0, flow)
                    
                    state['total_consume'] += flow
                    
                    # Create payload
                    payload = StreamingData(
                        deviceId=device_id,
                        time=current_time.isoformat(),
                        consume=round(flow, 3),
                        totalConsume=round(state['total_consume'], 3),
                        userId=f"USER_{device_id}"
                    )
                    
                    # Call stream_data directly (internal call)
                    await stream_data(payload)
                    print(f"Simulated data for {device_id}: {flow:.2f}L")
                    
            await asyncio.sleep(60) # Update every 60 seconds
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"Simulation Error: {e}")
            await asyncio.sleep(60)

@app.post("/train-and-detect")
def train_and_detect():
    """
    Triggers the full pipeline: Preprocessing -> Anomaly Detection -> Clustering.
    Agreggates all datasets found in DATASETS_DIR and DATA_PATH.
    """
    global PROCESSED_DATA, ANOMALY_RESULTS, CLUSTERING_RESULTS, FORECAST_CACHE
    
    if not os.path.exists(DATA_PATH) and not os.path.exists(DATASETS_DIR):
        raise HTTPException(status_code=404, detail="No data found. Please upload data first.")
    
    try:
        # Aggregate multiple datasets
        all_dfs = []
        
        # 1. Main Uploaded File
        if os.path.exists(DATA_PATH):
            try:
                all_dfs.append(pd.read_csv(DATA_PATH))
            except Exception as e:
                print(f"Error reading main data path: {e}")

        # 2. Additional Training Datasets
        if os.path.exists(DATASETS_DIR):
            dataset_files = glob.glob(str(DATASETS_DIR / "*.csv"))
            print(f"Found {len(dataset_files)} additional datasets in {DATASETS_DIR}")
            for ds_file in dataset_files:
                # OPTIMIZATION: Hybrid Limits (User Request)
                # - Big Background Data (swm_trialA): 5k random samples (Just enough for baseline)
                # - Standard/User Data: 200k samples (High fidelity)
                current_limit = 5000 if 'swm_trialA' in ds_file else 200000
                
                print(f"DEBUG: Loading {os.path.basename(ds_file)} with limit={current_limit}")
                ds_df = load_and_normalize_csv(ds_file, limit=current_limit)
                if ds_df is not None and not ds_df.empty:
                   all_dfs.append(ds_df)
                else:
                    print(f"Skipping invalid or empty dataset: {ds_file}")

        if not all_dfs:
             raise HTTPException(status_code=404, detail="No valid data files found.")

        # Concatenate
        try:
            # Align columns before concat to avoid mismatch
            # We want only relevant columns or all? Let's keep all but ensure intersection aligns if possible
            # But standard approach is concat and ignore_index.
            df = pd.concat(all_dfs, ignore_index=True)
            print(f"DEBUG: Aggregated Data Shape: {df.shape}")
        except Exception as e:
             raise HTTPException(status_code=500, detail=f"Error merging datasets: {e}")

        # Robust Date Parsing (Fix for Mixed Formats)
        if 'time' in df.columns or 'timestamp' in df.columns:
             col = 'time' if 'time' in df.columns else 'timestamp'
             df[col] = pd.to_datetime(df[col], format='mixed', errors='coerce', utc=True)
             try:
                 df[col] = df[col].dt.tz_convert('UTC').dt.tz_localize(None)
             except Exception:
                 pass
             
             # OPTIMIZATION: Drop NaT immediately
             # 'NaT' in index crashes resampling/normalization steps downstream
             initial_len = len(df)
             df = df.dropna(subset=[col])
             if len(df) < initial_len:
                 print(f"Dropped {initial_len - len(df)} rows with invalid dates.")
        
        # 1. Preprocessing
        print("Starting preprocessing...")
        try:
             # OPTIMIZATION: Memory Protection
             # If dataset is huge (> 500k rows), we simply cannot hold it all in memory/processed structures effectively in this demo.
             # We will take the LAST 500k rows (most recent) for the main flow to ensure continuity for ARIMA.
             if len(df) > 500000:
                 print(f"Data too large ({len(df)} rows). Truncating to last 500k rows for analysis.")
                 df = df.sort_values('time').iloc[-500000:]
            
             df = reconstruct_sequences(df)
             df_clean = handle_missing_values(df)
             df_clean = add_temporal_features(df_clean)
             
             print(f"DEBUG: Processed Data Time Range: {df_clean['time'].min()} to {df_clean['time'].max()}")
             PROCESSED_DATA = df_clean
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Preprocessing failed: {e}")
        
        # 2. Anomaly Detection (ARIMA)
        print("Starting Anomaly Detection...")
        anomalies_list = []
        
        # Metrics Tracking
        total_mse = 0
        total_rmse = 0
        model_count = 0
        # OPTIMIZATION: Limit to Top Devices
        # CRITICAL FIX: Always include devices from the USER'S uploaded file (DATA_PATH)
        # so they see their own results, even if the background dataset is huge.
        
        device_counts = df_clean['deviceId'].value_counts()
        target_devices = set(device_counts.head(50).index.tolist()) # Limit to Top 50
        
        try:
            if os.path.exists(DATA_PATH):
                # Read just the unique IDs from the user's file
                user_df = pd.read_csv(DATA_PATH, usecols=['deviceId']) if 'deviceId' in pd.read_csv(DATA_PATH, nrows=1).columns else pd.read_csv(DATA_PATH)
                if 'deviceId' in user_df.columns:
                     user_devices = user_df['deviceId'].unique().tolist()
                     # Add user devices (up to 5 to keep it fast)
                     target_devices.update(user_devices[:5])
                     print(f"DEBUG: Prioritizing User Devices: {user_devices[:5]}")
        except Exception as e:
            print(f"Warning: Could not prioritize user devices: {e}")
            
        target_devices = list(target_devices)
        print(f"DEBUG: Analyzing Devices: {target_devices}")
        
        for device in target_devices:
            device_data = df_clean[df_clean['deviceId'] == device].copy()
            if device_data.empty:
                continue
                
            # Sort by time
            device_data = device_data.sort_values('time')
            
            # OPTIMIZATION: Limit Series Length for ARIMA
            # ARIMA O(N^2) or worse. Limit to last 2000 points (~3 months hourly)
            if len(device_data) > 2000:
                series = device_data.set_index('time')['consume'].iloc[-2000:]
            else:
                series = device_data.set_index('time')['consume']
            
            # Fit ARIMA
            # Optimization Enabled: Passing None triggers Grid Search for best AIC
            model = fit_arima_model(series, order=None)
            
            if model:
                # Cache Forecast (Fitted Values)
                # Ensure index is datetime for alignment
                if hasattr(model, 'fittedvalues'):
                     fv = model.fittedvalues
                     # Align indices
                     forecast_list = []
                     for t, val in fv.items():
                         # Ensure valid ISO 8601 for Safari compatibility (requires 'T')
                         t_str = t.isoformat() if hasattr(t, 'isoformat') else str(t)
                         if 'T' not in t_str and ' ' in t_str:
                             t_str = t_str.replace(' ', 'T')
                         forecast_list.append({"time": t_str, "forecast": float(val)})
                     FORECAST_CACHE[str(device)] = forecast_list
                
                # UNPACK NEW METRICS
                anomalies_idx, residuals, mse, rmse = detect_anomalies_arima(series, model)
                
                # Track metrics
                total_mse += mse
                total_rmse += rmse
                model_count += 1
                
                if len(anomalies_idx) > 0:
                    # Get timestamps of anomalies
                    anomaly_times = series.iloc[anomalies_idx].index.astype(str).tolist()
                    anomalies_list.append({
                        "deviceId": str(device),
                        "anomaly_count": len(anomalies_idx),
                        "timestamps": anomaly_times
                    })
        
        ANOMALY_RESULTS = anomalies_list
        
        # Average Metrics
        avg_mse = total_mse / model_count if model_count > 0 else 0
        avg_rmse = total_rmse / model_count if model_count > 0 else 0
        METRICS_CACHE['mse'] = float(avg_mse)
        METRICS_CACHE['rmse'] = float(avg_rmse)
        
        # 3. Clustering
        print("Starting Clustering...")
        try:
            # OPTIMIZATION: Sampling for K-Means Training
            # If > 100k rows, sample down to 100k for feature extraction to speed up
            if len(df_clean) > 100000:
                print("Sampling 100k rows for Clustering...")
                df_cluster_input = df_clean.sample(n=100000, random_state=42)
            else:
                df_cluster_input = df_clean
                
            features = extract_features(df_cluster_input)
            
            # If sampling reduced us to too few devices (unlikely if stratified, but we did random), warn?
            # actually extract_features groups by deviceId. If we sample rows, we might lose some devices or sparse them out.
            # But with 100k rows, we should be fine.
            
            # Train and Save Model
            labels, pca_coords, sil_score = cluster_users(features, save_path=str(MODEL_PATH))
            
            METRICS_CACHE['silhouette_score'] = float(sil_score)
            
            clustering_list = []
            for i, device_id in enumerate(features.index):
                clustering_list.append({
                    "deviceId": str(device_id),
                    "cluster": int(labels[i]),
                    "pca_x": float(pca_coords[i][0]),
                    "pca_y": float(pca_coords[i][1])
                })
                
            CLUSTERING_RESULTS = clustering_list
        except Exception as e:
            print(f"Clustering error: {e}")
            # Non-fatal? Maybe, but let's report it
            raise HTTPException(status_code=500, detail=f"Clustering failed: {e}")
        
        save_state() # Persist results
        
        return {
            "message": "Analysis complete on aggregated datasets.",
            "datasets_count": len(all_dfs),
            "anomalies_detected_count": sum(item['anomaly_count'] for item in anomalies_list),
            "clusters_formed": len(set(labels))
        }

    except Exception as e:
        print(f"Error in analysis: {e}")
        logging.error(f"Analysis exception: {e}")
        import traceback
        logging.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/results/anomalies")
def get_anomalies():
    return ANOMALY_RESULTS

@app.get("/results/clustering")
def get_clustering():
    return CLUSTERING_RESULTS

@app.get("/results/performance")
def get_performance_metrics():
    """Get model performance metrics."""
    return METRICS_CACHE

@app.get("/results/forecast")
def get_forecast(deviceId: str = None):
    """Get ARIMA forecast data."""
    if deviceId and str(deviceId) in FORECAST_CACHE:
        return FORECAST_CACHE[str(deviceId)]
    return []

@app.get("/results/export-anomalies")
def export_anomalies():
    """
    Generate and download a CSV report of detected anomalies.
    """
    if not ANOMALY_RESULTS:
         raise HTTPException(status_code=404, detail="No anomalies to export. Run analysis first.")
         
    # Convert list of dicts to DataFrame
    df = pd.DataFrame(ANOMALY_RESULTS)
    
    # Select relevant columns
    cols = ['deviceId', 'anomaly_count', 'timestamps']
    # Ensure cols exist
    existing_cols = [c for c in cols if c in df.columns]
    df = df[existing_cols]
    
    # Create CSV in memory
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    
    response = StreamingResponse(iter([stream.getvalue()]),
                                 media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=anomaly_report.csv"
    return response

@app.get("/results/consumption")
def get_consumption_sample(deviceId: str = None, limit: int = 100):
    """
    Get consumption data for visualization.
    """
    if PROCESSED_DATA is None:
         # Try loading raw if processed not available
         if os.path.exists(DATA_PATH):
             df_temp = pd.read_csv(DATA_PATH).tail(limit)
             return df_to_json_safe(df_temp)
         return []
         
    if deviceId:
        df_res = PROCESSED_DATA[PROCESSED_DATA['deviceId'] == deviceId].tail(limit)
    else:
        # BUG FIX: Overview Chart
        # If we just take .head(limit), we get 200 different devices at the same timestamp (snapshot).
        # Frontend filters for data[0].deviceId -> gets 1 point -> Empty Chart.
        # Solution: Default to the first (or most active) device to show a valid time series.
        default_device = PROCESSED_DATA['deviceId'].iloc[0]
        df_res = PROCESSED_DATA[PROCESSED_DATA['deviceId'] == default_device].tail(limit)
    
    return df_to_json_safe(df_res)

@app.get("/devices")
def get_devices():
    """Get list of all device IDs."""
    if PROCESSED_DATA is not None:
        devices = PROCESSED_DATA['deviceId'].unique().tolist()
        return [str(d) for d in devices]
    if os.path.exists(DATA_PATH):
        df = pd.read_csv(DATA_PATH)
        return [str(d) for d in df['deviceId'].unique().tolist()]
    return []

@app.get("/results/hourly-pattern")
def get_hourly_pattern(deviceId: str = None):
    """Get hourly consumption pattern for heatmap visualization."""
    if PROCESSED_DATA is None:
        return []
    
    df = PROCESSED_DATA.copy()
    if deviceId:
        df = df[df['deviceId'] == str(deviceId)]
    
    # Group by hour and day of week
    if 'hour_of_day' not in df.columns or 'day_of_week' not in df.columns:
        return []
    
    pattern = df.groupby(['day_of_week', 'hour_of_day'])['consume'].mean().reset_index()
    return df_to_json_safe(pattern)

@app.get("/results/daily-consumption")
def get_daily_consumption(deviceId: str = None):
    """Get daily consumption totals for trend chart."""
    if PROCESSED_DATA is None:
        return []
    
    df = PROCESSED_DATA.copy()
    if deviceId:
        df = df[df['deviceId'] == str(deviceId)]
    
    df['date'] = pd.to_datetime(df['time'], utc=True, errors='coerce')
    try:
        df['date'] = df['date'].dt.tz_convert('UTC').dt.tz_localize(None)
    except Exception:
        pass
    df['date'] = df['date'].dt.date.astype(str)
    daily = df.groupby('date')['consume'].sum().reset_index()
    daily.columns = ['date', 'total_consumption']
    return df_to_json_safe(daily)

@app.get("/results/stats")
def get_stats(deviceId: str = None):
    """Get summary statistics for dashboard."""
    if PROCESSED_DATA is None:
        return {"devices": 0, "total_consumption": 0, "anomalies": 0, "clusters": 0}
    
    df = PROCESSED_DATA.copy()
    if deviceId:
        df = df[df['deviceId'] == str(deviceId)]
        total_consumption = float(df['consume'].sum())
        devices = 1
        # Find anomalies for this device
        anomalies = sum(item.get('anomaly_count', 0) for item in ANOMALY_RESULTS if str(item.get('deviceId')) == str(deviceId)) if ANOMALY_RESULTS else 0
        # Find cluster for this device
        cluster = next((item.get('cluster', 'N/A') for item in CLUSTERING_RESULTS if str(item.get('deviceId')) == str(deviceId)), 'N/A')
    else:
        total_consumption = float(df['consume'].sum())
        devices = len(df['deviceId'].unique())
        anomalies = sum(item.get('anomaly_count', 0) for item in ANOMALY_RESULTS) if ANOMALY_RESULTS else 0
        cluster = len(set(item.get('cluster', 0) for item in CLUSTERING_RESULTS)) if CLUSTERING_RESULTS else 0
    
    return {
        "devices": devices,
        "total_consumption": round(total_consumption, 2),
        "anomalies": anomalies,
        "clusters": cluster
    }


def load_and_normalize_csv(file_path, limit=200000):
    """
    Robust CSV loader that handles:
    1. Different delimiters (; vs ,)
    2. Missing headers (returns empty df if critical cols missing)
    3. Column renaming (smart mapping)
    4. Loading limits (nrows)
    """
    try:
        # 1. Detect Delimiter (simple sniffing)
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            first_line = f.readline()
            sep = ';' if ';' in first_line and ',' not in first_line else ','
        
        # OPTIMIZATION: Smart Sampling (Reservoir-ish)
        # Instead of just reading the first N rows (which might only have 1-2 devices),
        # we estimate the total rows and scan the WHOLE file, keeping rows with prob p.
        # This ensures diversity.
        
        file_size = os.path.getsize(file_path)
        # Estimate rows (assume ~100 bytes/row conservatively)
        estimated_rows = file_size / 50 
        
        skip_func = None
        if estimated_rows > limit:
            probability = limit / estimated_rows
            # Add 20% buffer to probability to ensure we get enough, then head(limit) later
            probability = min(1.0, probability * 1.2)
            
            # Identify seed for reproducibility
            random.seed(42)
            
            # Keep row 0 (header), skip others with prob (1-p)
            skip_func = lambda x: x > 0 and random.random() > probability
            print(f"DEBUG: Large file detected ({file_size/1e6:.1f}MB). Sampling with p={probability:.4f}")
        else:
            print(f"DEBUG: Reading full file {file_path} ({file_size/1e6:.1f}MB)")

        df = pd.read_csv(file_path, sep=sep, skiprows=skip_func)
        
        # If we got more than limit due to buffer, clamp it
        if len(df) > limit:
            df = df.sample(n=limit, random_state=42)
            
        print(f"DEBUG: Loaded {len(df)} rows from {os.path.basename(file_path)}")
        
        # 2. Smart Column Map (Reuse logic)
        # Normalize headers
        df.columns = [str(c).strip().lower() for c in df.columns]
        
        # Deduplicate columns (keep first)
        df = df.loc[:, ~df.columns.duplicated()]
        
        # 2b. Handle Split Date/Time (e.g., Date, Time)
        # Check standard normalizations first
        if 'date' in df.columns and 'time' in df.columns:
             print(f"DEBUG: Merging 'date' and 'time' columns for {file_path}")
             # Handle Time Ranges like "00:00-01:00" -> take "00:00"
             df['time_clean'] = df['time'].astype(str).apply(lambda x: x.split('-')[0].strip())
             df['combined_time'] = df['date'].astype(str) + ' ' + df['time_clean']
             df['time'] = pd.to_datetime(df['combined_time'], errors='coerce', utc=True)
             try:
                 df['time'] = df['time'].dt.tz_convert('UTC').dt.tz_localize(None)
             except Exception:
                 pass
             # Drop temp, but keep original date/time if needed? No, standardizing to 'time'
        
        column_map = {
            'deviceId': ['meter_id', 'meterid', 'device_id', 'deviceid', 'id', 'meter', 'user.key', 'user_key'],
            'time': ['timestamp', 'date', 'datetime', 'time', 't'],
            'consume': ['flow_rate', 'flow', 'value', 'usage', 'consumption', 'reading', 'water_usage_m3', 'water_usage', 'diff', 'difference'],
            'totalConsume': ['volume_total', 'total_volume', 'total', 'accumulated', 'reading_total', 'meter.reading', 'meter_reading'],
            'userId': ['user_id', 'userid', 'customer_id', 'account']
        }
        
        needs_conversion = False
        
        for target, variants in column_map.items():
            if target not in df.columns:
                for variant in variants:
                    if variant in df.columns:
                        if target == 'consume' and 'm3' in variant:
                             needs_conversion = True
                        df.rename(columns={variant: target}, inplace=True)
                        break
                        
        # 3. Validation
        required = {'time', 'consume'}
        if not required.issubset(df.columns):
            print(f"WARNING: Skipping {file_path} - Missing required columns {required - set(df.columns)}")
            return None
            
        # 4. Cleanup
        if 'deviceId' not in df.columns:
            # Generate a cleaner ID from filename
            # e.g. "waterconsumption_rawdata.csv" -> "Device_RawData"
            clean_name = os.path.splitext(os.path.basename(file_path))[0]
            # Remove underscores/spaces and Title Case
            clean_name = clean_name.replace('_', ' ').title().replace(' ', '')
            # Shorten if too long
            if len(clean_name) > 15:
                clean_name = clean_name[:15]
            
            df['deviceId'] = f"Device_{clean_name}"
        
        if needs_conversion:
             df['consume'] = df['consume'] * 1000.0
             
        # Ensure correct types
        # Fix for 'user.key' mapped to deviceId usually being a string
        df['deviceId'] = df['deviceId'].astype(str)
            
        return df

    except Exception as e:
        print(f"Error loading {file_path}: {e}")
        return None

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
