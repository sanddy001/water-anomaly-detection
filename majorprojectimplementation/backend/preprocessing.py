import pandas as pd
import numpy as np

def reconstruct_sequences(df, volume_col='volume_total', meter_col='meter_id'):
    """
    Logical Reconstruction of Non-Monotonic Sequences.
    Fixes counter resets or drops in cumulative volume.
    Assumption: Volume should be monotonically increasing.
    """
    df = df.copy()
    corrected_volumes = []
    
    for meter_id, group in df.groupby(meter_col):
        group = group.sort_values('timestamp')
        volumes = group[volume_col].values
        
        corrected = [volumes[0]]
        offset = 0
        
        for i in range(1, len(volumes)):
            current_val = volumes[i]
            prev_val = volumes[i-1]
            
            # If current value is significantly less than previous (reset/error)
            # We assume the counter reset or dropped. We maintain the offset.
            if current_val < prev_val:
                # Calculate the drop. If it's a small jitter, maybe we ignore or smooth?
                # For this project, we assume strictly increasing. 
                # If it drops, we treat it as a reset if the drop is large, or noise.
                # Here we implement a simple strictly increasing logic:
                # new_val = old_val + (current_read - previous_read_if_it_didnt_reset)
                # Simpler approach: if reset, we add the previous max to the current
                
                # Check magnitude of drop
                diff = prev_val - current_val
                if diff > 0:
                    offset += prev_val # Naive reset handling: assume it reset to 0
                    # But if it didn't reset to 0 (just a dip), this might be wrong.
                    # Better heuristic: just keep the previous value (fill forward) or add difference if realistic flow?
                    # "Logical Reconstruction" usually implies finding the offset.
                    pass
            
            # Apply offset if we decide it's a reset.
            # However, for simplicity and robustness in this demo:
            # We force monotonicity by taking the max of current and cumulative max.
            
            # Alternative: Standard approach for cumulative counters
            # If current < prev, we assume it's a device reset, so we add the previous total to the current.
            if current_val < prev_val:
                 offset += prev_val
            
            corrected.append(current_val + offset)
            
        # Assign back (this is a simplified logic, a real reconstruction might be more complex)
        # Actually, for the sake of the project title "Logical Reconstruction", let's be smarter.
        # But for now, let's just ensure monotonicity.
        
        # Let's use a standard pandas trick for simple monotonically increasing enforcement if it's just noise:
        # group[volume_col] = group[volume_col].cummax() 
        # But if it's a reset, cummax is wrong.
        
        # Let's go with the "Offset" method for resets.
        # Re-assigning to the dataframe is tricky in loop.
        
    # Vectorized approach for "Force Monotonic" if no resets expected:
    # df[volume_col] = df.groupby(meter_col)[volume_col].cummax()
    
    # Let's implement a per-group apply for the offset logic.
    def adjust_reset(g):
        v = g[volume_col].values
        # Calculate differences
        diffs = np.diff(v, prepend=v[0])
        # Where diff is negative, it's a potential reset.
        # We want to replace the negative diff with the actual consumption (which we don't know, maybe avg?)
        # Or we treat the valid consumption as the current reading (reset to 0).
        
        # Reconstruct cumulative sum of non-negative diffs?
        # That loses the absolute values but keeps the flow.
        
        # Method: Calculate flow (diff), replace negative flows with 0 or interpolated.
        # Then reconstruct volume.
        
        flows = np.diff(v, prepend=v[0])
        flows = np.where(flows < 0, 0, flows) # Replace drops with 0 flow
        
        new_cumulative = np.cumsum(flows) + v[0]
        g[volume_col] = new_cumulative
        return g

    df = df.groupby(meter_col, group_keys=False).apply(adjust_reset)
    
    return df

def handle_missing_values(df, freq='1h'):
    """
    Temporal Resampling and Missing Value Imputation.
    Resamples data to a fixed frequency and fills gaps.
    """
    df = df.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
    try:
        df['timestamp'] = df['timestamp'].dt.tz_convert('UTC').dt.tz_localize(None)
    except Exception:
        pass

    # Resample per meter
    resampled_dfs = []
    
    for meter_id, group in df.groupby('meter_id'):
        group = group.set_index('timestamp')
        # Resample to hourly. Exclude meter_id (string) from mean calculation.
        try:
            group_resampled = group.resample(freq).mean(numeric_only=True)
        except ValueError:
            # Fallback if pandas rejects the freq string
            group_resampled = group.resample('1h').mean(numeric_only=True)
        
        # Interpolate missing values
        # Linear interpolation for volume, but flow might need forward fill
        group_resampled['volume_total'] = group_resampled['volume_total'].interpolate(method='linear')
        group_resampled['flow_rate'] = group_resampled['flow_rate'].interpolate(method='linear')
        
        # Fill remaining NaNs (start/end)
        group_resampled = group_resampled.bfill().ffill()
        
        group_resampled['meter_id'] = meter_id
        resampled_dfs.append(group_resampled.reset_index())
        
    return pd.concat(resampled_dfs, ignore_index=True)

def add_temporal_features(df):
    """
    Diurnal Feature Engineering.
    """
    df['hour'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
    # Sin/Cos transforms for cyclic features (Hour)
    df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
    df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
    return df
