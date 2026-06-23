"""
Data Cleaning Script
Generates cleaned CSV files (Date, Open, High, Low, Close) for LSTM training
Based on EDA notebook requirements
"""
import os
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

# Configuration
RAW_DATA_DIR = Path(__file__).parent.parent / 'data' / 'raw'
PROCESSED_DATA_DIR = Path(__file__).parent.parent / 'data' / 'processed'

# Ensure processed directory exists
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Asset configuration
ASSETS = {
    'gold': 'gold_raw.csv',
    'silver': 'silver_raw.csv',
    'natgas': 'natgas_raw.csv',
    'oil': 'oil_raw.csv',
    'petrol': 'petrol_raw.csv'
}


def clean_asset_data(asset_name: str, raw_filename: str) -> bool:
    """
    Clean raw asset data by:
    1. Loading raw CSV
    2. Converting Date column to datetime
    3. Sorting chronologically
    4. Removing duplicates
    5. Filling missing dates (forward fill prices)
    6. Keeping only Date, Open, High, Low, Close columns
    7. Removing Volume column (OHLC homogeneity requirement)
    8. Saving to {asset}_cleaned.csv
    
    Args:
        asset_name: Name of the asset (e.g., 'gold', 'silver')
        raw_filename: Raw CSV filename
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'='*70}")
    print(f"Cleaning {asset_name.upper()} data")
    print(f"{'='*70}")
    
    try:
        # Load raw data
        raw_path = RAW_DATA_DIR / raw_filename
        if not raw_path.exists():
            print(f"❌ ERROR: Raw file not found: {raw_path}")
            return False
        
        df = pd.read_csv(raw_path)
        print(f"✓ Loaded {len(df)} records from {raw_filename}")
        print(f"  Columns: {list(df.columns)}")
        
        # Convert Date column to datetime
        df['Date'] = pd.to_datetime(df['Date'])
        print(f"✓ Converted Date column to datetime")
        
        # Sort by date
        df = df.sort_values('Date').reset_index(drop=True)
        print(f"✓ Sorted chronologically")
        
        # Remove duplicates
        initial_len = len(df)
        df = df.drop_duplicates(subset=['Date'], keep='first')
        if len(df) < initial_len:
            print(f"✓ Removed {initial_len - len(df)} duplicate dates")
        
        # Set Date as index for resampling
        df.set_index('Date', inplace=True)
        
        # Fill missing dates with forward fill
        # Create a complete date range
        date_range = pd.date_range(start=df.index.min(), end=df.index.max(), freq='D')
        df = df.reindex(date_range)
        
        # Count missing dates before filling
        missing_count = df['Close'].isna().sum()
        if missing_count > 0:
            print(f"✓ Found {missing_count} missing dates, filling with forward fill...")
            df = df.ffill()
        
        # Keep only OHLC columns (drop Volume if present)
        columns_to_keep = ['Open', 'High', 'Low', 'Close']
        available_columns = [col for col in columns_to_keep if col in df.columns]
        
        if len(available_columns) != 4:
            print(f"⚠️  WARNING: Not all OHLC columns present. Available: {available_columns}")
        
        df = df[available_columns]
        print(f"✓ Kept only OHLC columns (removed Volume)")
        
        # Remove any remaining NaN rows (if any at the beginning)
        initial_len = len(df)
        df = df.dropna()
        if len(df) < initial_len:
            print(f"✓ Removed {initial_len - len(df)} rows with NaN values")
        
        # Reset index to make Date a column again
        df.reset_index(inplace=True)
        df.rename(columns={'index': 'Date'}, inplace=True)
        
        # Display final statistics
        print(f"\n📊 Final Dataset Statistics:")
        print(f"   Shape: {df.shape}")
        print(f"   Columns: {list(df.columns)}")
        print(f"   Date Range: {df['Date'].min().date()} to {df['Date'].max().date()}")
        print(f"   Total Days: {len(df)}")
        print(f"   Missing Values: {df.isna().sum().sum()}")
        
        print(f"\n   First 3 rows:")
        print(df.head(3).to_string(index=False))
        print(f"\n   Last 3 rows:")
        print(df.tail(3).to_string(index=False))
        
        # Calculate basic statistics
        print(f"\n   Price Statistics (Close):")
        print(f"      Mean: ${df['Close'].mean():.2f}")
        print(f"      Std Dev: ${df['Close'].std():.2f}")
        print(f"      Min: ${df['Close'].min():.2f}")
        print(f"      Max: ${df['Close'].max():.2f}")
        
        # Save cleaned data
        output_filename = f"{asset_name}_cleaned.csv"
        output_path = PROCESSED_DATA_DIR / output_filename
        df.to_csv(output_path, index=False)
        
        print(f"\n✅ SUCCESS: {output_filename} saved successfully!")
        print(f"   Path: {output_path.absolute()}")
        print(f"   This file is ready for MinMaxScaler in the LSTM training pipeline.")
        
        return True
        
    except Exception as e:
        print(f"❌ ERROR cleaning {asset_name}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """
    Main function to clean all asset datasets
    """
    print("=" * 70)
    print("DATA CLEANING PIPELINE")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print(f"\nRaw Data Directory: {RAW_DATA_DIR.absolute()}")
    print(f"Processed Data Directory: {PROCESSED_DATA_DIR.absolute()}")
    
    success_count = 0
    failed_assets = []
    
    for asset_name, raw_filename in ASSETS.items():
        if clean_asset_data(asset_name, raw_filename):
            success_count += 1
        else:
            failed_assets.append(asset_name)
    
    # Final summary
    print("\n" + "=" * 70)
    print("CLEANING COMPLETE")
    print("=" * 70)
    print(f"✓ Successfully cleaned: {success_count}/{len(ASSETS)} assets")
    
    if failed_assets:
        print(f"❌ Failed assets: {', '.join(failed_assets)}")
    else:
        print("✓ All assets cleaned successfully!")
    
    print("\n📊 Next Step: Run lstm_tuner.py to train LSTM models")
    print("=" * 70)


if __name__ == "__main__":
    main()
