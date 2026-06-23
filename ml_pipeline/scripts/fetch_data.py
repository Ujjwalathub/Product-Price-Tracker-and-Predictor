"""
Data fetching script for commodity prices using yfinance
This script downloads historical data for Gold and Oil and saves to isolated CSV files
"""
import yfinance as yf
import pandas as pd
import os
from datetime import datetime

# Configuration for commodities
COMMODITIES = {
    'gold': {
        'ticker': 'GC=F',
        'name': 'Gold',
        'file': 'gold_history.csv'
    },
    'oil': {
        'ticker': 'CL=F',
        'name': 'Crude Oil',
        'file': 'oil_history.csv'
    }
}

# Data directory path
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')
os.makedirs(DATA_DIR, exist_ok=True)


def fetch_commodity_data(ticker, interval='1h', period='730d'):
    """
    Fetch commodity data from yfinance
    
    Args:
        ticker: Yahoo Finance ticker symbol
        interval: Data interval (1h, 1d, etc.)
        period: Historical period to fetch
        
    Returns:
        DataFrame with fetched data
    """
    try:
        print(f"Fetching data for {ticker}...")
        data = yf.download(tickers=ticker, interval=interval, period=period, progress=False)
        
        if data.empty:
            print(f"Warning: No data returned for {ticker}")
            return None
        
        # Handle missing weekend data with forward fill
        data = data.ffill()
        
        # Reset index to make Date a column
        data = data.reset_index()
        
        print(f"Successfully fetched {len(data)} records for {ticker}")
        return data
        
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        return None


def save_to_csv(data, filename):
    """
    Save DataFrame to CSV file
    
    Args:
        data: DataFrame to save
        filename: Name of the CSV file
    """
    if data is None or data.empty:
        print(f"No data to save to {filename}")
        return False
    
    filepath = os.path.join(DATA_DIR, filename)
    
    try:
        # Check if file exists
        if os.path.exists(filepath):
            # Load existing data
            existing_data = pd.read_csv(filepath)
            
            # Append new data (avoid duplicates)
            combined_data = pd.concat([existing_data, data])
            combined_data = combined_data.drop_duplicates(subset=['Date'], keep='last')
            combined_data = combined_data.sort_values('Date')
            
            combined_data.to_csv(filepath, index=False)
            print(f"Updated {filename} with new data")
        else:
            # Save new file
            data.to_csv(filepath, index=False)
            print(f"Created new file: {filename}")
        
        return True
        
    except Exception as e:
        print(f"Error saving data to {filename}: {str(e)}")
        return False


def main():
    """
    Main function to fetch and save data for all commodities
    """
    print("=" * 60)
    print("Commodity Data Fetch Script")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    for commodity_key, commodity_info in COMMODITIES.items():
        print(f"\nProcessing {commodity_info['name']}...")
        
        # Fetch data
        data = fetch_commodity_data(
            ticker=commodity_info['ticker'],
            interval='1h',
            period='730d'
        )
        
        # Save to CSV
        if data is not None:
            save_to_csv(data, commodity_info['file'])
    
    print("\n" + "=" * 60)
    print("Data fetch complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
