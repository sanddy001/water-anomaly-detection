import pandas as pd
import numpy as np

def reconstruct_sequences(df: pd.DataFrame) -> pd.DataFrame:
    """
    Handles non-monotonic sequences in 'totalConsume' (e.g., counter resets).
    Assumes df is sorted by time for each device.
    """
    df = df.sort_values(by=['deviceId', 'time'])
    
    # Calculate difference between consecutive readings
    # We group by deviceId to ensure we don't diff across devices
    df['diff'] = df.groupby('deviceId')['totalConsume'].diff()
    
    # Identify resets: where diff < 0
    # In a real counter, if it resets, the new value is small, so diff is negative.
    # We assume 'consume' column holds the actual delta if available, 
    # but if we rely on totalConsume, we need to fix it.
    # If 'consume' is provided in the dataset, we might trust it more.
    # User said dataset has 'consume' AND 'totalConsume'.
    # We will prioritize 'consume' if it looks valid, but let's verify totalConsume consistency.
    
    # If delta is negative, implies a reset. 
    # Logic: If reset, the actual consumption is likely just the new counter value (if it started from 0)
    # plus the leftover from max value of previous counter (if we knew it).
    # Simple approach: If diff < 0, replace diff with the current totalConsume value 
    # (assuming it reset to 0 and counted up to current value).
    
    mask = df['diff'] < 0
    df.loc[mask, 'diff'] = df.loc[mask, 'totalConsume']
    
    # Update 'consume' column to be consistent with reconstructed diff
    # But only if we suspect 'consume' is wrong or missing. 
    # Let's assume 'consume' is the ground truth for interval consumption if available.
    # However, for the project requirement "Logical Reconstruction of Non-Monotonic Sequences",
    # we usually reconstruct the cumulative counter.
    
    # Let's create a 'corrected_totalConsume'
    df['corrected_totalConsume'] = df.groupby('deviceId')['diff'].cumsum()
    
    return df

def handle_missing_values(df: pd.DataFrame, freq: str = '1h') -> pd.DataFrame:
    """
    Resamples data to a fixed frequency and imputes missing values.
    """
    # Ensure time is datetime and timezone-normalized to UTC
    df['time'] = pd.to_datetime(df['time'], utc=True, errors='coerce')
    try:
        df['time'] = df['time'].dt.tz_convert('UTC').dt.tz_localize(None)
    except Exception:
        pass
    
    # Set index for resampling
    df_indexed = df.set_index('time')
    
    # Group by device and resample
    # We'll use mean for consumption rates or sum for total volume?
    # 'consume' is usually volume in the interval. Resampling to larger interval -> sum.
    # Resampling to smaller -> ffill or divide?
    # Let's assume we resample to Hourly ('H') and sum the consumption.
    
    resampled_dfs = []
    for device_id, group in df_indexed.groupby('deviceId'):
        # Resample 'consume' by summing
        # For 'totalConsume', take the max or last
        agg_dict = {
            'consume': 'sum',
            'totalConsume': 'last',
            'userId': 'first'
        }
        
        if 'isAtHome' in group.columns:
            agg_dict['isAtHome'] = 'first'
        if 'isAnomalous' in group.columns:
            agg_dict['isAnomalous'] = 'max'
            
        r_group = group.resample(freq).agg(agg_dict)
        
        # Impute missing 'consume' with linear interpolation or 0 if appropriate
        # Water consumption might be 0, so filling with 0 is risky if it's actually missing data.
        # But 'sum' of empty window is 0. 
        # If we have NaNs because of alignment (e.g. gaps in data):
        r_group['consume'] = r_group['consume'].fillna(0) 
        
        # Forward fill other static/state columns
        r_group['userId'] = r_group['userId'].ffill().bfill()
        r_group['totalConsume'] = r_group['totalConsume'].interpolate(method='linear').ffill().bfill().fillna(0)
        
        # Add back deviceId
        r_group['deviceId'] = device_id
        
        # Fill NaN in optional columns
        if 'isAtHome' in r_group.columns:
            r_group['isAtHome'] = r_group['isAtHome'].fillna('U')
        if 'isAnomalous' in r_group.columns:
            r_group['isAnomalous'] = r_group['isAnomalous'].fillna(0)
        
        resampled_dfs.append(r_group)
        
    return pd.concat(resampled_dfs).reset_index()

def add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extracts diurnal and other temporal features.
    """
    df['time'] = pd.to_datetime(df['time'], utc=True, errors='coerce')
    try:
        df['time'] = df['time'].dt.tz_convert('UTC').dt.tz_localize(None)
    except Exception:
        pass
    df['hour_of_day'] = df['time'].dt.hour
    df['day_of_week'] = df['time'].dt.dayofweek
    df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
    
    # Cyclic encoding for Hour of Day to capture 23:00 close to 00:00
    df['hour_sin'] = np.sin(2 * np.pi * df['hour_of_day'] / 24)
    df['hour_cos'] = np.cos(2 * np.pi * df['hour_of_day'] / 24)
    
    return df
