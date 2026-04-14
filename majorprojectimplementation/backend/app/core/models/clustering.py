from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, Normalizer
import pandas as pd
import numpy as np
import joblib
import os

def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregates user data to creating behavioral profiles.
    Returns a dataframe where index is deviceId and columns are features.
    """
    # 1. Pivot: Hourly Profile (24 features)
    pivot = df.pivot_table(index='deviceId', columns='hour_of_day', values='consume', aggfunc='mean').fillna(0)
    
    # 2. Statistical Features
    stats = df.groupby('deviceId')['consume'].agg(['mean', 'std', 'max', 'sum'])
    
    # 3. Time-of-Use Features
    # Peak Hour (0-23) -> Cyclic Encoding
    peak_hour_series = df.loc[df.groupby('deviceId')['consume'].idxmax()][['deviceId', 'hour_of_day']].set_index('deviceId')
    
    # Convert to Radians (0-23 -> 0-2pi)
    peak_hour_rad = peak_hour_series['hour_of_day'] * (2.0 * np.pi / 24.0)
    
    peak_hour_sin = np.sin(peak_hour_rad)
    peak_hour_sin.name = 'peak_hour_sin'
    
    peak_hour_cos = np.cos(peak_hour_rad)
    peak_hour_cos.name = 'peak_hour_cos'
    
    # Weekend Ratio
    if 'is_weekend' in df.columns:
        weekend_usage = df[df['is_weekend'] == 1].groupby('deviceId')['consume'].sum()
        total_usage = df.groupby('deviceId')['consume'].sum()
        weekend_ratio = (weekend_usage / total_usage).fillna(0)
        weekend_ratio.name = 'weekend_ratio'
    else:
        weekend_ratio = pd.Series(0, index=stats.index, name='weekend_ratio')

    # Morning vs Evening Ratio
    # Morning: 6-12, Evening: 18-24
    morning_mask = (df['hour_of_day'] >= 6) & (df['hour_of_day'] < 12)
    evening_mask = (df['hour_of_day'] >= 18) & (df['hour_of_day'] <= 23)
    
    morning_vol = df[morning_mask].groupby('deviceId')['consume'].sum()
    evening_vol = df[evening_mask].groupby('deviceId')['consume'].sum()
    
    # Avoid div by zero
    total_vol = morning_vol + evening_vol
    morning_ratio = (morning_vol / (total_vol + 1e-6)).fillna(0.5) # Default to balanced
    morning_ratio.name = 'morning_preference'

    # Combine all
    # Combine all
    features = pd.concat([pivot, stats[['mean', 'std', 'max']], peak_hour_sin, peak_hour_cos, weekend_ratio, morning_ratio], axis=1)
    
    return features.fillna(0)

def cluster_users(features_df: pd.DataFrame, n_clusters: int = 3, save_path: str = None, load_path: str = None):
    """
    Applies PCA and K-Means clustering.
    Includes L2 Normalization for 'Density Variance'.
    """
    # 1. Scaling
    # Ensure all feature names are strings to avoid sklearn error
    features_df.columns = features_df.columns.astype(str)

    # Check for loading pre-trained model
    if load_path and os.path.exists(load_path):
        print(f"Loading pre-trained clustering model from {load_path}")
        return predict_cluster(features_df, load_path)
    
    scaler = StandardScaler()
    scaled_data = scaler.fit_transform(features_df)
    
    # 2. L2 Normalization (Addressing Density Variance)
    normalizer = Normalizer(norm='l2')
    normalized_data = normalizer.fit_transform(scaled_data)
    
    # Edge Case: Not enough data for PCA or Clustering
    n_samples, n_features = normalized_data.shape
    print(f"DEBUG: Clustering Samples: {n_samples}, Features: {n_features}")
    
    if n_samples < 2:
        print("DEBUG: Not enough samples for clustering (<2). returning 0.0")
        return np.zeros(n_samples), np.zeros((n_samples, 2)), 0.0

    # 3. PCA for Dimensionality Reduction
    # Ensure we don't ask for more components than possible
    n_components = min(2, n_features, n_samples)
    pca = PCA(n_components=n_components)
    pca_features = pca.fit_transform(normalized_data)
    
    # If we got 1D feature, pad with 0 to make it 2D for visualization
    if pca_features.shape[1] == 1:
        pca_features = np.hstack([pca_features, np.zeros((n_samples, 1))])
    
    # 4. K-Means with Silhouette Optimization
    best_score = -1
    best_k = n_clusters
    best_labels = None
    
    # Try k from 2 to 8 (or n_samples - 1)
    max_k = min(8, n_samples)
    if max_k < 2:
        max_k = 2
        
    possible_ks = range(2, max_k + 1)
    
    # If standard N is requested, we can stick to it, OR optimize.
    # User asked for efficiency/accuracy, so we optimize.
    
    for k in possible_ks:
        temp_kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        # CRITICAL CHANGE: Cluster on FULL DIMENSIONS (normalized_data)
        temp_labels = temp_kmeans.fit_predict(normalized_data)
        
        try:
            from sklearn.metrics import silhouette_score
            score = silhouette_score(normalized_data, temp_labels)
        except:
            score = -1
            
        if score > best_score:
            best_score = score
            best_k = k
            best_labels = temp_labels

    # Fallback/Final Fit
    if best_labels is None:
        kmeans = KMeans(n_clusters=n_clusters, random_state=42)
        labels = kmeans.fit_predict(normalized_data)
        best_k = n_clusters
    else:
        labels = best_labels
        
    print(f"Optimized Clusters: {best_k} (Silhouette: {best_score:.3f})") 
    
    # Use best_score if available
    if best_score > -1:
        sil_score = best_score
    else:
        # Fallback calculation if loop didn't run or fail (e.g. n_samples < 2)
        try:
            from sklearn.metrics import silhouette_score
            if len(set(labels)) > 1:
                sil_score = silhouette_score(normalized_data, labels)
            else:
                sil_score = 0.0
        except:
            sil_score = 0.0

    # Save Model (Pipeline) if requested
    if save_path:
        # Re-fit the best model object to ensure we have the correct one to save
        final_kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=10)
        final_kmeans.fit(normalized_data)
        
        model_data = {
            "scaler": scaler,
            "normalizer": normalizer,
            "pca": pca,
            "kmeans": final_kmeans,
            "k": best_k
        }
        
        joblib.dump(model_data, save_path)
        print(f"Model saved to {save_path}")

    return labels, pca_features, sil_score

def predict_cluster(features_df: pd.DataFrame, model_path: str):
    """
    Loads a saved model and predicts clusters for new features.
    """
    if not os.path.exists(model_path):
        return None, None, 0.0
        
    try:
        model_data = joblib.load(model_path)
        scaler = model_data["scaler"]
        normalizer = model_data["normalizer"]
        pca = model_data["pca"]
        kmeans = model_data["kmeans"]
        
        # Transform
        # Ensure columns align (might need robust handling in prod, but assuming consistent feature extraction here)
        features_df.columns = features_df.columns.astype(str)
        
        try:
            scaled = scaler.transform(features_df)
        except ValueError:
             # Retrain if feature mismatch? Or handle gracefully.
             # For now, return error or None
             print("Feature mismatch during prediction.")
             return None, None, 0.0
             
        normalized = normalizer.transform(scaled)
        pca_feat = pca.transform(normalized)
        
        # Predict
        labels = kmeans.predict(normalized)
        
        # Calculate silhouette on new data
        try:
            from sklearn.metrics import silhouette_score
            if len(set(labels)) > 1:
                sil_score = silhouette_score(normalized, labels)
            else:
                sil_score = 0.0
        except:
            sil_score = 0.0
            
        return labels, pca_feat, sil_score
        
    except Exception as e:
        print(f"Error loading model: {e}")
        return None, None, 0.0
