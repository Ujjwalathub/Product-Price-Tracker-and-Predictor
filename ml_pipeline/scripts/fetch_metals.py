"""
Precious Metals Data Fetcher using Yahoo Finance (yfinance)
Fetches historical Gold and Silver prices and saves to CSV files
"""
import os
import sys
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Load environment variables
load_dotenv()

# Configuration
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Metals configuration with Yahoo Finance tickers (using ETFs for reliability)
METALS = {
    'gold': {
        'ticker': 'GLD',  # SPDR Gold Shares ETF (tracks gold price)
        'name': 'Gold',
        'file': 'gold_raw.csv'
    },
    'silver': {
        'ticker': 'SLV',  # iShares Silver Trust ETF (tracks silver price)
        'name': 'Silver',
        'file': 'silver_raw.csv'
    }
}


def fetch_historical_data(ticker: str, period: str = '1y', interval: str = '1d'):
    """
    Fetch historical data for a metal from Yahoo Finance
    
    Args:
        ticker: Yahoo Finance ticker symbol
        period: Historical period to fetch (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)
        interval: Data interval (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo)
        
    Returns:
        DataFrame with fetched data or None on error
    """
    try:
        print(f"Fetching historical data for {ticker}...")
        print(f"Period: {period}, Interval: {interval}")
        
        # Download data from Yahoo Finance
        data = yf.download(tickers=ticker, period=period, interval=interval, progress=False)
        
        if data.empty:
            print(f"Warning: No data returned for {ticker}")
            return None
        
        # Reset index to make Date a column
        data = data.reset_index()
        
        # Rename columns if needed
        if 'Datetime' in data.columns:
            data = data.rename(columns={'Datetime': 'Date'})
        
        # Handle missing data with forward fill
        data = data.ffill()
        
        # Ensure we have the required columns
        required_columns = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
        for col in required_columns:
            if col not in data.columns and col != 'Volume':
                print(f"Warning: Missing column {col}")
                return None
        
        # Add Volume if missing
        if 'Volume' not in data.columns:
            data['Volume'] = 0
        
        # Select only required columns
        data = data[required_columns]
        
        print(f"Successfully fetched {len(data)} records for {ticker}")
        return data
        
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def save_to_csv(df: pd.DataFrame, filename: str):
    """
    Save DataFrame to CSV file, replacing existing file
    
    Args:
        df: DataFrame to save
        filename: Name of the CSV file
        
    Returns:
        True if successful, False otherwise
    """
    if df is None or df.empty:
        print(f"No data to save to {filename}")
        return False
    
    filepath = os.path.join(DATA_DIR, filename)
    
    try:
        # Sort by date
        df = df.sort_values('Date')
        
        # Remove duplicates
        df = df.drop_duplicates(subset=['Date'], keep='last')
        
        # Save to CSV
        df.to_csv(filepath, index=False)
        print(f"Saved {filename} with {len(df)} records")
        
        return True
        
    except Exception as e:
        print(f"Error saving to {filename}: {str(e)}")
        return False


def main():
    """
    Main function to fetch and save precious metals historical data
    """
    print("=" * 60)
    print("Precious Metals Historical Data Fetch Script")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("\nUsing Yahoo Finance for historical data")
    print("Fetching 1 year of daily data for each metal")
    print()
    
    success_count = 0
    
    for metal_key, metal_config in METALS.items():
        print(f"\nProcessing {metal_config['name']}...")
        
        # Fetch historical data (1 year of daily data)
        df = fetch_historical_data(
            ticker=metal_config['ticker'],
            period='1y',
            interval='1d'
        )
        
        if df is None or df.empty:
            print(f"Skipping {metal_key} due to fetch error")
            continue
        
        # Save to CSV
        if save_to_csv(df, metal_config['file']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Fetch Complete! Successfully processed {success_count}/{len(METALS)} metals")
    print("=" * 60)


if __name__ == "__main__":
    main()
