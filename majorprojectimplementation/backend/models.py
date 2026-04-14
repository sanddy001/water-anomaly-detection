import pandas as pd
import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

def fit_arima_model(series, order=(1, 1, 1)):
    """
    Fits ARIMA(p,d,q) model to a time series.
    Returns the model model_fit.
    """
    try:
        model = ARIMA(series, order=order)
        model_fit = model.fit()
        return model_fit
    except Exception as e:
        print(f"ARIMA fitting failed: {e}")
        return None

def detect_anomalies_arima(series, model_fit, threshold_sigma=3):
    """
    Prediction-Based Anomaly Detection Using ARIMA.
    """
    # In-sample prediction or out-of-sample forecast
    # For anomaly detection on historical data, we look at residuals.
    residuals = model_fit.resid
    std_resid = np.std(residuals)
    
    anomalies = []
    
    # Simple thresholding on residuals
    # Adaptive Cumulative Sum Thresholding could be applied here too.
    upper_bound = 3 * std_resid
    lower_bound = -3 * std_resid
    
    anomalies = np.where((residuals > upper_bound) | (residuals < lower_bound))[0]
    
    return anomalies, residuals

def cluster_users(df_features, n_clusters=3):
    """
    Clustering-Based Behavioral Profiling Using KMeans and PCA.
    df_features: DataFrame with user_id as index and features columns.
    """
    # Standardize
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(df_features)
    
    # Dimensionality Reduction via PCA
    pca = PCA(n_components=2)
    pca_features = pca.fit_transform(scaled_features)
    
    # Addressing Density Variance with L2-Weighted K-Means (Standard K-Means is approx L2)
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    labels = kmeans.fit_predict(scaled_features) # Use scaled full features or PCA features? Usually full suited for clustering logic, PCA for viz.
    # User asked for "Clustering-Based ... Using KMeans" and "Dimensionality Reduction via PCA".
    # Often PCA is done BEFORE KMeans to reduce noise. Let's do that.
    
    kmeans_pca = KMeans(n_clusters=n_clusters, random_state=42)
    labels_pca = kmeans_pca.fit_predict(pca_features)
    
    return labels_pca, pca_features

def extract_features(df):
    """
    Extracts features for clustering from the raw time series dataframe.
    """
    features = []
    for meter_id, group in df.groupby('meter_id'):
        # Example features: Mean flow, Max flow, Std flow, Morning/Evening usage ratio
        mean_flow = group['flow_rate'].mean()
        max_flow = group['flow_rate'].max()
        std_flow = group['flow_rate'].std()
        
        # Simple Diurnal Feature Engineering
        # Morning (6-9) vs Total
        group['hour'] = pd.to_datetime(group['timestamp']).dt.hour
        morning_flow = group[group['hour'].between(6, 9)]['flow_rate'].sum()
        total_flow = group['flow_rate'].sum()
        
        morning_ratio = morning_flow / total_flow if total_flow > 0 else 0
        
        features.append({
            'meter_id': meter_id,
            'mean_flow': mean_flow,
            'max_flow': max_flow,
            'std_flow': std_flow,
            'morning_ratio': morning_ratio
        })
        
    return pd.DataFrame(features).set_index('meter_id')

def train_classifier_pseudo_labeling(X_labeled, y_labeled, X_unlabeled, model_class=None):
    """
    Supervised Classification and Pseudo-Labeling Logic.
    Uses a small set of labeled data (e.g., from initial anomalies) to train a classifier,
    then predicts on unlabeled data, adds high-confidence predictions to the training set,
    and retrains.
    """
    from sklearn.ensemble import RandomForestClassifier
    
    if model_class is None:
        model = RandomForestClassifier(n_estimators=100, random_state=42)
    else:
        model = model_class
        
    # Initial training
    model.fit(X_labeled, y_labeled)
    
    # Predict on unlabeled
    probs = model.predict_proba(X_unlabeled)
    max_probs = np.max(probs, axis=1)
    preds = model.predict(X_unlabeled)
    
    # Pseudo-labeling threshold
    threshold = 0.9
    high_conf_indices = np.where(max_probs >= threshold)[0]
    
    if len(high_conf_indices) > 0:
        # Add to training set
        X_new = X_unlabeled.iloc[high_conf_indices]
        y_new = preds[high_conf_indices]
        
        X_combined = pd.concat([X_labeled, X_new])
        y_combined = np.concatenate([y_labeled, y_new])
        
        # Retrain
        model.fit(X_combined, y_combined)
        
    return model
