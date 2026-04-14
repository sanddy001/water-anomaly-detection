import pandas as pd
import sys
sys.path.insert(0, 'app')

from app.core.preprocessing import reconstruct_sequences, handle_missing_values, add_temporal_features
from app.core.models.anomaly_arima import fit_arima_model, detect_anomalies_arima
from app.core.models.clustering import extract_features, cluster_users

DATA_PATH = "../synthetic_daiad_data.csv"

print("Loading data...")
df = pd.read_csv(DATA_PATH)
print(f"Loaded {len(df)} rows")
print(f"Columns: {list(df.columns)}")

print("\n1. Preprocessing...")
try:
    df = reconstruct_sequences(df)
    print("   reconstruct_sequences: OK")
except Exception as e:
    print(f"   reconstruct_sequences: FAILED - {e}")

try:
    df_clean = handle_missing_values(df)
    print("   handle_missing_values: OK")
except Exception as e:
    print(f"   handle_missing_values: FAILED - {e}")
    df_clean = df

try:
    df_clean = add_temporal_features(df_clean)
    print("   add_temporal_features: OK")
except Exception as e:
    print(f"   add_temporal_features: FAILED - {e}")

print(f"\nProcessed data shape: {df_clean.shape}")
print(f"Columns after processing: {list(df_clean.columns)}")

# Check for NaN
nan_counts = df_clean.isna().sum()
print(f"\nNaN counts per column:")
for col in df_clean.columns:
    if nan_counts[col] > 0:
        print(f"   {col}: {nan_counts[col]}")

print("\n2. Anomaly Detection (first device only)...")
devices = df_clean['deviceId'].unique()[:1]
for device in devices:
    device_data = df_clean[df_clean['deviceId'] == device].copy()
    device_data = device_data.sort_values('time')
    series = device_data.set_index('time')['consume']
    print(f"   Device {device}: {len(series)} points")
    
    try:
        model = fit_arima_model(series, order=(2, 1, 0))
        if model:
            anomalies_idx, residuals = detect_anomalies_arima(series, model)
            print(f"   Anomalies found: {len(anomalies_idx)}")
    except Exception as e:
        print(f"   ARIMA failed: {e}")

print("\n3. Clustering...")
try:
    features = extract_features(df_clean)
    print(f"   Features shape: {features.shape}")
    labels, pca_coords = cluster_users(features)
    print(f"   Clusters: {len(set(labels))}")
except Exception as e:
    print(f"   Clustering failed: {e}")

print("\nTest complete!")
