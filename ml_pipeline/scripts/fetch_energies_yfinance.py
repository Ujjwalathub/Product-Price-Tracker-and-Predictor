"""
Energy Commodities Data Fetcher using Yahoo Finance (yfinance)
Alternative fetcher for Natural Gas and Oil when Commodities-API is unavailable
"""
import os
import sys
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Configuration
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Energy commodities configuration using Yahoo Finance tickers
ENERGIES = {
    'natgas': {
        'ticker': 'NG=F',  # Natural Gas Futures
        'name': 'Natural Gas',
        'file': 'natgas_raw.csv'
    },
    'oil': {
        'ticker': 'BZ=F',  # Brent Crude Oil Futures
        'name': 'Brent Crude Oil',
        'file': 'oil_raw.csv'
    },
    'petrol': {
        'ticker': 'BZ=F',  # Brent Crude Oil Futures (same as oil)
        'name': 'Petrol (Brent)',
        'file': 'petrol_raw.csv'
    }
}


def fetch_commodity_data(ticker, period='1d', interval='1h'):
    """
    Fetch commodity data from Yahoo Finance
    
    Args:
        ticker: Yahoo Finance ticker symbol
        period: Historical period to fetch (1d, 5d, 1mo, 3mo, 1y, etc.)
        interval: Data interval (1m, 5m, 15m, 1h, 1d, etc.)
        
    Returns:
        DataFrame with fetched data
    """
    try:
        print(f"Fetching data for {ticker}...")
        data = yf.download(tickers=ticker, period=period, interval=interval, progress=False)
        
        if data.empty:
            print(f"Warning: No data returned for {ticker}")
            return None
        
        # Handle missing data with forward fill
        data = data.ffill()
        
        # Reset index to make Date/Datetime a column
        data = data.reset_index()
        
        # Rename the datetime column to 'Date' if needed
        if 'Datetime' in data.columns:
            data = data.rename(columns={'Datetime': 'Date'})
        
        print(f"Successfully fetched {len(data)} records for {ticker}")
        return data
        
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        return None


def append_to_csv(df: pd.DataFrame, filename: str):
    """
    Append DataFrame to CSV file, avoiding duplicates
    
    Args:
        df: DataFrame to append
        filename: Name of the CSV file
    """
    if df is None or df.empty:
        print(f"No data to append to {filename}")
        return False
    
    filepath = os.path.join(DATA_DIR, filename)
    
    try:
        # Check if file exists
        if os.path.exists(filepath):
            # Load existing data
            existing_df = pd.read_csv(filepath)
            
            # Combine and remove duplicates based on Date
            combined_df = pd.concat([existing_df, df], ignore_index=True)
            combined_df['Date'] = pd.to_datetime(combined_df['Date'])
            combined_df = combined_df.drop_duplicates(subset=['Date'], keep='last')
            combined_df = combined_df.sort_values('Date')
            
            # Forward fill missing values
            combined_df = combined_df.ffill()
            
            combined_df.to_csv(filepath, index=False)
            print(f"Updated {filename} ({len(combined_df)} total records)")
        else:
            # Create new file
            df.to_csv(filepath, index=False)
            print(f"Created new file: {filename} ({len(df)} records)")
        
        return True
        
    except Exception as e:
        print(f"Error saving to {filename}: {str(e)}")
        return False


def main():
    """
    Main function to fetch and save energy commodities data
    """
    print("=" * 60)
    print("Energy Commodities Data Fetch Script (Yahoo Finance)")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("\nNote: Using Yahoo Finance as alternative to Commodities-API")
    print()
    
    success_count = 0
    
    for commodity_key, commodity_config in ENERGIES.items():
        print(f"\nProcessing {commodity_config['name']}...")
        
        # Fetch data
        df = fetch_commodity_data(
            ticker=commodity_config['ticker'],
            period='1d',
            interval='1h'
        )
        
        if df is None or df.empty:
            print(f"Skipping {commodity_key} due to fetch error")
            continue
        
        # Append to CSV
        if append_to_csv(df, commodity_config['file']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Fetch Complete! Successfully processed {success_count}/{len(ENERGIES)} commodities")
    print("=" * 60)


if __name__ == "__main__":
    main()
