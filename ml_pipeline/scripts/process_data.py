"""
Data Processing Script for LSTM Training
Converts raw data to processed features with scaling
"""
import os
import sys
import pandas as pd
import numpy as np
import pickle
from sklearn.preprocessing import MinMaxScaler
from datetime import datetime

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Configuration
RAW_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')
PROCESSED_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'processed')
SCALER_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'scalers')

# Ensure directories exist
os.makedirs(PROCESSED_DATA_DIR, exist_ok=True)
os.makedirs(SCALER_DIR, exist_ok=True)

# Asset configuration
ASSETS = {
    'gold': {
        'raw_file': 'gold_raw.csv',
        'processed_file': 'gold_features.csv',
        'scaler_file': 'gold_scaler.pkl'
    },
    'silver': {
        'raw_file': 'silver_raw.csv',
        'processed_file': 'silver_features.csv',
        'scaler_file': 'silver_scaler.pkl'
    },
    'oil': {
        'raw_file': 'oil_raw.csv',
        'processed_file': 'oil_features.csv',
        'scaler_file': 'oil_scaler.pkl'
    },
    'natgas': {
        'raw_file': 'natgas_raw.csv',
        'processed_file': 'natgas_features.csv',
        'scaler_file': 'natgas_scaler.pkl'
    },
    'petrol': {
        'raw_file': 'petrol_raw.csv',
        'processed_file': 'petrol_features.csv',
        'scaler_file': 'petrol_scaler.pkl'
    }
}


def load_raw_data(asset_name: str) -> pd.DataFrame:
    """
    Load raw data for an asset
    
    Args:
        asset_name: Name of the asset
        
    Returns:
        DataFrame with raw data
    """
    raw_file = ASSETS[asset_name]['raw_file']
    filepath = os.path.join(RAW_DATA_DIR, raw_file)
    
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Raw data file not found: {filepath}")
    
    df = pd.read_csv(filepath)
    print(f"Loaded {len(df)} records from {raw_file}")
    
    return df


def add_technical_indicators(df: pd.DataFrame, asset_name: str) -> pd.DataFrame:
    """
    Add technical indicators/features specific to each asset
    
    Args:
        df: Raw DataFrame
        asset_name: Name of the asset
        
    Returns:
        DataFrame with added features
    """
    df = df.copy()
    
    # Ensure Date column is datetime
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date')
    
    # Common features for all assets
    # Moving Averages
    df['MA_5'] = df['Close'].rolling(window=5).mean()
    df['MA_10'] = df['Close'].rolling(window=10).mean()
    df['MA_20'] = df['Close'].rolling(window=20).mean()
    
    # Price changes
    df['Price_Change'] = df['Close'].diff()
    df['Price_Change_Pct'] = df['Close'].pct_change()
    
    # Volatility (standard deviation of returns)
    df['Volatility_5'] = df['Close'].rolling(window=5).std()
    df['Volatility_10'] = df['Close'].rolling(window=10).std()
    
    # Asset-specific indicators
    if asset_name in ['silver', 'gold']:
        # Precious metals: longer moving averages
        df['MA_50'] = df['Close'].rolling(window=50).mean()
        df['MA_100'] = df['Close'].rolling(window=100).mean()
    
    elif asset_name in ['natgas', 'oil', 'petrol']:
        # Energy: shorter volatility windows
        df['Volatility_3'] = df['Close'].rolling(window=3).std()
        df['Range'] = df['High'] - df['Low']
    
    # Forward fill any NaN values from indicators
    df = df.ffill()
    
    # Drop any remaining NaN rows
    df = df.dropna()
    
    return df


def scale_features(df: pd.DataFrame, asset_name: str, fit_new: bool = True) -> tuple:
    """
    Scale features to 0-1 range for LSTM
    
    Args:
        df: DataFrame with features
        asset_name: Name of the asset
        fit_new: Whether to fit a new scaler or load existing
        
    Returns:
        Tuple of (scaled_df, scaler)
    """
    scaler_file = ASSETS[asset_name]['scaler_file']
    scaler_path = os.path.join(SCALER_DIR, scaler_file)
    
    # Select numeric columns to scale (exclude Date)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    
    if fit_new:
        # Create and fit new scaler
        scaler = MinMaxScaler(feature_range=(0, 1))
        df[numeric_cols] = scaler.fit_transform(df[numeric_cols])
        
        # Save scaler
        with open(scaler_path, 'wb') as f:
            pickle.dump(scaler, f)
        print(f"Scaler saved to {scaler_file}")
    else:
        # Load existing scaler
        if os.path.exists(scaler_path):
            with open(scaler_path, 'rb') as f:
                scaler = pickle.load(f)
            df[numeric_cols] = scaler.transform(df[numeric_cols])
            print(f"Used existing scaler from {scaler_file}")
        else:
            raise FileNotFoundError(f"Scaler not found: {scaler_path}")
    
    return df, scaler


def save_processed_data(df: pd.DataFrame, asset_name: str):
    """
    Save processed data to CSV
    
    Args:
        df: Processed DataFrame
        asset_name: Name of the asset
    """
    processed_file = ASSETS[asset_name]['processed_file']
    filepath = os.path.join(PROCESSED_DATA_DIR, processed_file)
    
    df.to_csv(filepath, index=False)
    print(f"Processed data saved to {processed_file} ({len(df)} records)")


def process_asset(asset_name: str, fit_new_scaler: bool = True):
    """
    Process a single asset: load, add features, scale, save
    
    Args:
        asset_name: Name of the asset
        fit_new_scaler: Whether to fit a new scaler
    """
    print(f"\n{'='*60}")
    print(f"Processing {asset_name.upper()}")
    print(f"{'='*60}")
    
    try:
        # Load raw data
        df = load_raw_data(asset_name)
        
        # Add technical indicators
        df = add_technical_indicators(df, asset_name)
        print(f"Added technical indicators, {len(df.columns)} columns total")
        
        # Scale features
        df, scaler = scale_features(df, asset_name, fit_new=fit_new_scaler)
        
        # Save processed data
        save_processed_data(df, asset_name)
        
        print(f"✓ Successfully processed {asset_name}")
        return True
        
    except Exception as e:
        print(f"✗ Error processing {asset_name}: {str(e)}")
        return False


def main():
    """
    Main function to process all assets
    """
    print("=" * 60)
    print("Data Processing Pipeline")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    success_count = 0
    
    for asset_name in ASSETS.keys():
        if process_asset(asset_name, fit_new_scaler=True):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Processing Complete! {success_count}/{len(ASSETS)} assets processed")
    print("=" * 60)


if __name__ == "__main__":
    main()
