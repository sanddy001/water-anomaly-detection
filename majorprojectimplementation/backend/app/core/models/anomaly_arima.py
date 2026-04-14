from statsmodels.tsa.arima.model import ARIMA
import numpy as np
import pandas as pd
from typing import Tuple, List

def fit_arima_model(series: pd.Series, order: Tuple[int, int, int] = None):
    """
    Fits an ARIMA model. If order is None, performs Grid Search to find best (p,d,q).
    Minimizes AIC (Akaike Information Criterion) for '99% Efficiency' goal.
    """
    try:
        if order is None:
            # Grid Search for Optimization
            best_aic = float('inf')
            best_order = (2, 1, 0) # Default fallback
            best_model = None
            
            # Efficient Grid (Keep it fast but accurate)
            # p: Autoregression lag
            # d: Integration (differencing)
            # q: Moving Average
            possible_orders = [
                (1, 1, 0), (2, 1, 0), (3, 1, 0), # AR focus
                (1, 1, 1), (2, 1, 1)             # Mixed
            ]
            
            for test_order in possible_orders:
                try:
                    temp_model = ARIMA(series, order=test_order)
                    temp_res = temp_model.fit()
                    if temp_res.aic < best_aic:
                        best_aic = temp_res.aic
                        best_order = test_order
                        best_model = temp_res
                except:
                    continue
            
            if best_model is not None:
                # print(f"Optimized ARIMA Order: {best_order} (AIC: {best_aic:.2f})")
                return best_model
            else:
                # Fallback
                return ARIMA(series, order=(2, 1, 0)).fit()
        else:
            # Manual order
            model = ARIMA(series, order=order)
            model_fit = model.fit()
            return model_fit
            
    except Exception as e:
        print(f"Error fitting ARIMA: {e}")
        return None

def detect_anomalies_arima(series: pd.Series, model_fit, threshold_sigma: float = 3.0) -> Tuple[List[int], pd.Series]:
    """
    Detects anomalies based on residuals (prediction errors).
    Uses Adaptive Cumulative Sum or simple Sigma Thresholding.
    """
    # Get in-sample predictions
    predictions = model_fit.fittedvalues
    residuals = series - predictions
    
    # Calculate dynamic threshold
    # For adaptive, we could use a rolling window std dev
    rolling_mean = residuals.rolling(window=24, min_periods=1).mean()
    rolling_std = residuals.rolling(window=24, min_periods=1).std()
    
    # Avoid zero division
    rolling_std = rolling_std.replace(0, 1e-6) # small epsilon
    
    # Z-Score like metric
    z_scores = (residuals - rolling_mean) / rolling_std
    
    # Identify anomalies
    anomalies_indices = np.where(np.abs(z_scores) > threshold_sigma)[0]
    
    # Calculate Performance Metrics
    mse = np.mean(residuals**2)
    rmse = np.sqrt(mse)
    
    return anomalies_indices, residuals, mse, rmse
