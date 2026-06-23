"""
Precious Metals Historical Data Fetcher using GoldAPI
Fetches 300 days of historical Gold and Silver prices
"""
import os
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta
from dotenv import load_dotenv
import time

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Load environment variables
load_dotenv()

# Configuration
GOLD_API_KEY = os.getenv("GOLD_API_KEY")
GOLD_API_BASE_URL = "https://www.goldapi.io/api"
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Metals configuration
METALS = {
    'gold': {
        'symbol': 'XAU',
        'currency': 'USD',
        'file': 'gold_raw.csv'
    },
    'silver': {
        'symbol': 'XAG',
        'currency': 'USD',
        'file': 'silver_raw.csv'
    }
}


def fetch_historical_price(symbol: str, currency: str, date: str):
    """
    Fetch historical price for a precious metal from GoldAPI for a specific date
    
    Args:
        symbol: Metal symbol (XAU, XAG)
        currency: Currency code
        date: Date in YYYYMMDD format
        
    Returns:
        Dictionary with price data or None on error
    """
    if not GOLD_API_KEY:
        raise ValueError("GOLD_API_KEY not found in environment variables")
    
    # GoldAPI historical endpoint format: /{symbol}/{currency}/{date}
    url = f"{GOLD_API_BASE_URL}/{symbol}/{currency}/{date}"
    headers = {
        "x-access-token": GOLD_API_KEY,
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        
        # Check for rate limiting
        if response.status_code == 429:
            print(f"  Rate limit exceeded, waiting 2 seconds...")
            time.sleep(2)
            return None
        
        # Check for errors
        if response.status_code == 404:
            # No data for this date (weekend or holiday)
            return None
        
        response.raise_for_status()
        data = response.json()
        
        return data
        
    except requests.exceptions.RequestException as e:
        print(f"  Error fetching {symbol} for {date}: {str(e)}")
        return None


def fetch_historical_data_range(symbol: str, currency: str, days: int = 300):
    """
    Fetch historical data for a range of days
    
    Args:
        symbol: Metal symbol (XAU, XAG)
        currency: Currency code
        days: Number of days to fetch (default 300)
        
    Returns:
        List of data dictionaries
    """
    print(f"Fetching {days} days of historical data for {symbol}/{currency}...")
    
    data_list = []
    today = datetime.now()
    successful_fetches = 0
    
    for i in range(days):
        # Calculate date (going backwards from today)
        target_date = today - timedelta(days=i)
        date_str = target_date.strftime('%Y%m%d')
        
        # Fetch data for this date
        data = fetch_historical_price(symbol, currency, date_str)
        
        if data:
            data_list.append(data)
            successful_fetches += 1
            
            # Progress indicator every 50 fetches
            if successful_fetches % 50 == 0:
                print(f"  Fetched {successful_fetches} records so far...")
            
            # Small delay to respect rate limits
            time.sleep(0.1)
    
    print(f"Successfully fetched {successful_fetches}/{days} records")
    return data_list


def normalize_to_dataframe(data_list: list, metal_name: str) -> pd.DataFrame:
    """
    Normalize API responses to standard DataFrame format
    
    Args:
        data_list: List of raw JSON responses
        metal_name: Name of the metal
        
    Returns:
        Pandas DataFrame with standard columns
    """
    try:
        records = []
        
        for raw_data in data_list:
            # Extract data from GoldAPI response
            timestamp = raw_data.get('timestamp', int(datetime.now().timestamp()))
            date = datetime.fromtimestamp(timestamp)
            
            price = raw_data.get('price', 0)
            open_price = raw_data.get('open_price', price)
            high_price = raw_data.get('high_price', price)
            low_price = raw_data.get('low_price', price)
            prev_close = raw_data.get('prev_close_price', price)
            
            # Create record with OHLCV format
            records.append({
                'Date': date.strftime('%Y-%m-%d %H:%M:%S'),
                'Open': open_price if open_price else prev_close,
                'High': high_price if high_price else price,
                'Low': low_price if low_price else price,
                'Close': price,
                'Volume': 0  # Spot prices don't have volume
            })
        
        if not records:
            print(f"No valid records for {metal_name}")
            return pd.DataFrame()
        
        df = pd.DataFrame(records)
        
        # Sort by date
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        df['Date'] = df['Date'].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        return df
        
    except Exception as e:
        print(f"Error normalizing data for {metal_name}: {str(e)}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def save_to_csv(df: pd.DataFrame, filename: str):
    """
    Save DataFrame to CSV file
    
    Args:
        df: DataFrame to save
        filename: Name of the CSV file
    """
    if df.empty:
        print(f"No data to save to {filename}")
        return False
    
    filepath = os.path.join(DATA_DIR, filename)
    
    try:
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
    Main function to fetch and save 300 days of precious metals historical data
    """
    print("=" * 60)
    print("Precious Metals Historical Data Fetch Script (GoldAPI)")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    if not GOLD_API_KEY:
        print("ERROR: GOLD_API_KEY not found in environment variables")
        print("Please create a .env file with GOLD_API_KEY=your_key")
        return
    
    print(f"\nUsing API Key: {GOLD_API_KEY[:20]}...")
    print("Fetching 300 days of historical data for each metal")
    print("This may take a few minutes due to API rate limits\n")
    
    success_count = 0
    
    for metal_name, metal_config in METALS.items():
        print(f"\nProcessing {metal_name.upper()}...")
        
        # Fetch historical data (300 days)
        data_list = fetch_historical_data_range(
            symbol=metal_config['symbol'],
            currency=metal_config['currency'],
            days=300
        )
        
        if not data_list:
            print(f"Skipping {metal_name} due to fetch error")
            continue
        
        # Normalize to DataFrame
        df = normalize_to_dataframe(data_list, metal_name)
        
        if df.empty:
            print(f"Skipping {metal_name} due to normalization error")
            continue
        
        # Save to CSV
        if save_to_csv(df, metal_config['file']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Fetch Complete! Successfully processed {success_count}/{len(METALS)} metals")
    print("=" * 60)


if __name__ == "__main__":
    main()
