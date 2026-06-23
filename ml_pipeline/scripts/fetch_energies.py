"""
Energy Commodities Data Fetcher using Commodities-API
Fetches Natural Gas and Petrol/Oil prices and appends to isolated CSV files
"""
import os
import sys
import requests
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Load environment variables
load_dotenv()

# Configuration
ENERGY_API_KEY = os.getenv("ENERGY_API_KEY")
ENERGY_API_BASE_URL = "https://commodities-api.com/api"
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Energy commodities configuration
ENERGIES = {
    'natgas': {
        'symbol': 'NG',
        'name': 'Natural Gas',
        'file': 'natgas_raw.csv'
    },
    'oil': {
        'symbol': 'BRENT',
        'name': 'Brent Crude Oil',
        'file': 'oil_raw.csv'
    },
    'petrol': {
        'symbol': 'BRENT',
        'name': 'Petrol (Brent)',
        'file': 'petrol_raw.csv'
    }
}


def fetch_energy_prices(symbols: list):
    """
    Fetch current prices for energy commodities
    
    Args:
        symbols: List of commodity symbols
        
    Returns:
        Dictionary with price data or None on error
    """
    if not ENERGY_API_KEY:
        raise ValueError("ENERGY_API_KEY not found in environment variables")
    
    symbols_str = ','.join(symbols)
    url = f"{ENERGY_API_BASE_URL}/latest?access_key={ENERGY_API_KEY}&symbols={symbols_str}"
    
    try:
        print(f"Fetching energy prices for: {symbols_str}")
        response = requests.get(url, timeout=10)
        
        # Check for rate limiting
        if response.status_code == 429:
            print(f"ERROR: Rate limit exceeded (HTTP 429)")
            print("Halting to prevent writing empty data to CSV")
            return None
        
        response.raise_for_status()
        data = response.json()
        
        if not data.get('success', False):
            print(f"API Error: {data.get('error', 'Unknown error')}")
            return None
        
        print(f"Successfully fetched energy data")
        return data
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching energy data: {str(e)}")
        return None


def normalize_to_dataframe(raw_data: dict, commodity_key: str, symbol: str) -> pd.DataFrame:
    """
    Normalize API response to standard DataFrame format
    
    Args:
        raw_data: Raw JSON response
        commodity_key: Commodity identifier (natgas, oil, petrol)
        symbol: API symbol for the commodity
        
    Returns:
        Pandas DataFrame with standard columns
    """
    try:
        # Extract data from Commodities-API response
        rates = raw_data.get('rates', {})
        
        if symbol not in rates:
            print(f"Symbol {symbol} not found in response")
            return pd.DataFrame()
        
        timestamp = raw_data.get('timestamp', int(datetime.now().timestamp()))
        date_str = raw_data.get('date', datetime.now().strftime('%Y-%m-%d'))
        price = rates[symbol]
        
        # Convert date string to datetime
        try:
            date = pd.to_datetime(date_str)
        except:
            date = datetime.now()
        
        # Create DataFrame with OHLCV format
        # Note: API provides spot prices, so we use the same value for OHLC
        df = pd.DataFrame([{
            'Date': date.strftime('%Y-%m-%d %H:%M:%S'),
            'Open': price,
            'High': price,
            'Low': price,
            'Close': price,
            'Volume': 0  # Spot prices don't have volume
        }])
        
        return df
        
    except Exception as e:
        print(f"Error normalizing data for {commodity_key}: {str(e)}")
        return pd.DataFrame()


def append_to_csv(df: pd.DataFrame, filename: str):
    """
    Append DataFrame to CSV file, avoiding duplicates
    
    Args:
        df: DataFrame to append
        filename: Name of the CSV file
    """
    if df.empty:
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
            print(f"Created new file: {filename}")
        
        return True
        
    except Exception as e:
        print(f"Error saving to {filename}: {str(e)}")
        return False


def main():
    """
    Main function to fetch and save energy commodities data
    """
    print("=" * 60)
    print("Energy Commodities Data Fetch Script")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    if not ENERGY_API_KEY:
        print("ERROR: ENERGY_API_KEY not found in environment variables")
        print("Please create a .env file with ENERGY_API_KEY=your_key")
        return
    
    # Collect all unique symbols
    symbols = list(set([config['symbol'] for config in ENERGIES.values()]))
    
    # Fetch all data in one request
    raw_data = fetch_energy_prices(symbols)
    
    if raw_data is None:
        print("Failed to fetch energy data. Exiting.")
        return
    
    success_count = 0
    
    for commodity_key, commodity_config in ENERGIES.items():
        print(f"\nProcessing {commodity_config['name']}...")
        
        # Normalize to DataFrame
        df = normalize_to_dataframe(
            raw_data,
            commodity_key,
            commodity_config['symbol']
        )
        
        if df.empty:
            print(f"Skipping {commodity_key} due to normalization error")
            continue
        
        # Append to CSV
        if append_to_csv(df, commodity_config['file']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Fetch Complete! Successfully processed {success_count}/{len(ENERGIES)} commodities")
    print("=" * 60)


if __name__ == "__main__":
    main()
