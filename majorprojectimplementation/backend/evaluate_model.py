"""
Model Performance Evaluation Script
Computes and displays classification metrics for anomaly detection
"""
import pandas as pd
import numpy as np
import sys
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix, classification_report

sys.path.insert(0, '.')
from app.core.preprocessing import reconstruct_sequences, handle_missing_values, add_temporal_features
from app.core.models.anomaly_arima import fit_arima_model, detect_anomalies_arima
from app.core.models.clustering import extract_features, cluster_users

def print_header(title):
    print("\n" + "="*60)
    print(f" {title}")
    print("="*60)

def print_metric(name, value, width=30):
    print(f"  {name:<{width}} : {value}")

def evaluate_model(data_path="../synthetic_daiad_data.csv"):
    print_header("WATER ANOMALY DETECTION - MODEL EVALUATION")
    
    # 1. Load Data
    print("\n[1/5] Loading dataset...")
    df = pd.read_csv(data_path)
    print(f"  Loaded {len(df)} records from {data_path}")
    print(f"  Columns: {list(df.columns)}")
    
    # Check if ground truth exists
    has_ground_truth = 'isAnomalous' in df.columns
    if has_ground_truth:
        print(f"  Ground truth column 'isAnomalous' found!")
        anomaly_counts = df['isAnomalous'].value_counts()
        print(f"  Normal samples: {anomaly_counts.get(0, 0)}")
        print(f"  Anomaly samples: {anomaly_counts.get(1, 0)}")
    else:
        print("  WARNING: No ground truth column 'isAnomalous' found")
    
    # 2. Preprocessing
    print("\n[2/5] Preprocessing data...")
    df = reconstruct_sequences(df)
    df_clean = handle_missing_values(df)
    df_clean = add_temporal_features(df_clean)
    print(f"  Processed data shape: {df_clean.shape}")
    
    # 3. Anomaly Detection
    print("\n[3/5] Running ARIMA Anomaly Detection...")
    devices = df_clean['deviceId'].unique()
    print(f"  Analyzing {len(devices)} devices...")
    
    all_predictions = []
    all_actuals = []
    device_results = []
    
    for device in devices:
        device_data = df_clean[df_clean['deviceId'] == device].copy()
        device_data = device_data.sort_values('time')
        series = device_data.set_index('time')['consume']
        
        # Fit ARIMA and detect anomalies
        model = fit_arima_model(series, order=(2, 1, 0))
        if model:
            anomaly_indices, residuals = detect_anomalies_arima(series, model)
            
            # Create prediction array (0 = normal, 1 = anomaly)
            predictions = np.zeros(len(series))
            predictions[anomaly_indices] = 1
            
            # Get actual labels if available
            if has_ground_truth and 'isAnomalous' in device_data.columns:
                actuals = device_data['isAnomalous'].values
                # Handle any non-numeric values
                actuals = np.array([0 if pd.isna(x) or x == 'U' else int(x) for x in actuals])
                all_actuals.extend(actuals[:len(predictions)])
                all_predictions.extend(predictions[:len(actuals)])
            
            device_results.append({
                'deviceId': device,
                'total_points': len(series),
                'anomalies_detected': len(anomaly_indices)
            })
    
    print(f"  Completed analysis for {len(device_results)} devices")
    
    # 4. Clustering
    print("\n[4/5] Running K-Means Clustering...")
    features = extract_features(df_clean)
    labels, pca_coords = cluster_users(features)
    n_clusters = len(set(labels))
    print(f"  Extracted {features.shape[1]} features from {features.shape[0]} devices")
    print(f"  Identified {n_clusters} behavioral clusters")
    
    # 5. Performance Metrics
    print_header("MODEL PERFORMANCE METRICS")
    
    if has_ground_truth and len(all_actuals) > 0:
        y_true = np.array(all_actuals)
        y_pred = np.array(all_predictions)
        
        # Classification Metrics
        print("\n>> ANOMALY DETECTION METRICS (ARIMA)")
        print("-" * 45)
        
        accuracy = accuracy_score(y_true, y_pred)
        precision = precision_score(y_true, y_pred, zero_division=0)
        recall = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        
        print_metric("Accuracy", f"{accuracy:.4f} ({accuracy*100:.2f}%)")
        print_metric("Precision", f"{precision:.4f}")
        print_metric("Recall (Sensitivity)", f"{recall:.4f}")
        print_metric("F1-Score", f"{f1:.4f}")
        
        # Confusion Matrix
        print("\n>> CONFUSION MATRIX")
        print("-" * 45)
        cm = confusion_matrix(y_true, y_pred)
        print(f"                    Predicted")
        print(f"                  Normal  Anomaly")
        print(f"  Actual Normal   {cm[0][0]:6d}  {cm[0][1]:6d}")
        print(f"  Actual Anomaly  {cm[1][0]:6d}  {cm[1][1]:6d}")
        
        tn, fp, fn, tp = cm.ravel()
        print("\n  True Negatives (TN):", tn)
        print("  False Positives (FP):", fp)
        print("  False Negatives (FN):", fn)
        print("  True Positives (TP):", tp)
        
        # Additional Metrics
        print("\n>> ADDITIONAL METRICS")
        print("-" * 45)
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
        print_metric("Specificity", f"{specificity:.4f}")
        print_metric("Total Samples", len(y_true))
        print_metric("Predicted Anomalies", int(y_pred.sum()))
        print_metric("Actual Anomalies", int(y_true.sum()))
    else:
        print("\n  Cannot compute classification metrics without ground truth labels")
        print("  Summary of detected anomalies:")
        total_anomalies = sum(d['anomalies_detected'] for d in device_results)
        print_metric("Total Anomalies Detected", total_anomalies)
        print_metric("Devices Analyzed", len(device_results))
    
    # Clustering Metrics
    print("\n>> CLUSTERING METRICS (K-MEANS)")
    print("-" * 45)
    print_metric("Number of Clusters", n_clusters)
    print_metric("Devices Clustered", features.shape[0])
    print_metric("Features Used", features.shape[1])
    
    # Per-cluster distribution
    print("\n  Cluster Distribution:")
    for i in range(n_clusters):
        count = sum(1 for l in labels if l == i)
        print(f"    Cluster {i}: {count} devices")
    
    # Summary
    print_header("SUMMARY")
    print("\n  Model: ARIMA(2,1,0) for Anomaly Detection")
    print("  Clustering: K-Means with PCA Visualization")
    if has_ground_truth:
        print(f"  Overall F1-Score: {f1:.4f}")
        print(f"  Overall Accuracy: {accuracy*100:.2f}%")
    print("\n" + "="*60)
    print(" Evaluation Complete!")
    print("="*60 + "\n")

if __name__ == "__main__":
    import warnings
    warnings.filterwarnings('ignore')
    
    data_path = "../synthetic_daiad_data.csv"
    if len(sys.argv) > 1:
        data_path = sys.argv[1]
    
    evaluate_model(data_path)
