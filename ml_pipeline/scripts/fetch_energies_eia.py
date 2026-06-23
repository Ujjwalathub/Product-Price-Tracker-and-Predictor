"""
Energy Commodities Data Fetcher using EIA (U.S. Energy Information Administration) API
Fetches Natural Gas and Oil prices and appends to isolated CSV files
"""
import os
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Load environment variables
load_dotenv()

# Configuration
EIA_API_KEY = os.getenv("ENERGY_API_KEY")
EIA_API_BASE_URL = "https://api.eia.gov/v2"
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Energy commodities configuration using EIA API routes
# These are common series for spot prices
ENERGIES = {
    'natgas': {
        'route': 'natural-gas/pri/fut',  # Natural Gas Futures Prices
        'facets': {
            'series': 'RNGC1'  # Henry Hub Natural Gas Futures Contract 1
        },
        'frequency': 'daily',
        'name': 'Natural Gas',
        'file': 'natgas_raw.csv'
    },
    'oil': {
        'route': 'petroleum/pri/spt',  # Petroleum Spot Prices
        'facets': {
            'product': 'EPCBRENT'  # Brent Crude Oil Europe Spot Price
        },
        'frequency': 'daily',
        'name': 'Brent Crude Oil',
        'file': 'oil_raw.csv'
    },
    'petrol': {
        'route': 'petroleum/pri/spt',  # Petroleum Spot Prices (same as oil)
        'facets': {
            'product': 'EPCBRENT'  # Brent Crude Oil Europe Spot Price
        },
        'frequency': 'daily',
        'name': 'Petrol (Brent)',
        'file': 'petrol_raw.csv'
    }
}


def fetch_eia_data(route: str, facets: dict, frequency: str = 'daily'):
    """
    Fetch energy data from EIA API
    
    Args:
        route: EIA API route (e.g., 'natural-gas/pri/sum')
        facets: Dictionary of facet filters
        frequency: Data frequency (daily, weekly, monthly, annual)
        
    Returns:
        Dictionary with price data or None on error
    """
    if not EIA_API_KEY:
        raise ValueError("ENERGY_API_KEY not found in environment variables")
    
    # Build facets query string
    facets_params = '&'.join([f'facets[{k}][]={v}' for k, v in facets.items()])
    
    # Build full URL
    url = f"{EIA_API_BASE_URL}/{route}/data/?api_key={EIA_API_KEY}&{facets_params}&frequency={frequency}&data[]=value&sort[0][column]=period&sort[0][direction]=desc&length=100"
    
    try:
        print(f"Fetching data from EIA API...")
        print(f"Route: {route}")
        response = requests.get(url, timeout=30)
        
        # Check for rate limiting
        if response.status_code == 429:
            print(f"ERROR: Rate limit exceeded (HTTP 429)")
            print("Halting to prevent writing empty data to CSV")
            return None
        
        # Check for authentication errors
        if response.status_code == 401:
            print(f"ERROR: Authentication failed (HTTP 401)")
            print("Please check your EIA API key")
            return None
        
        response.raise_for_status()
        data = response.json()
        
        # Check if response has data
        if 'response' not in data or 'data' not in data['response']:
            print(f"ERROR: No data in response")
            print(f"Response: {data}")
            return None
        
        print(f"Successfully fetched {len(data['response']['data'])} records")
        return data['response']
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response text: {e.response.text[:500]}")
        return None


def normalize_to_dataframe(raw_data: dict, commodity_key: str) -> pd.DataFrame:
    """
    Normalize EIA API response to standard DataFrame format
    
    Args:
        raw_data: Raw JSON response from EIA API
        commodity_key: Commodity identifier (natgas, oil, petrol)
        
    Returns:
        Pandas DataFrame with standard columns
    """
    try:
        if not raw_data or 'data' not in raw_data:
            print(f"No data to normalize for {commodity_key}")
            return pd.DataFrame()
        
        records = raw_data['data']
        
        # Extract and convert to DataFrame
        df_records = []
        for record in records:
            # EIA API returns 'period' as date and 'value' as price
            date_str = record.get('period', '')
            price = record.get('value', 0)
            
            # Try to parse the date
            try:
                if len(date_str) == 10:  # Daily format: YYYY-MM-DD
                    date = pd.to_datetime(date_str)
                elif len(date_str) == 7:  # Monthly format: YYYY-MM
                    date = pd.to_datetime(date_str + '-01')
                elif len(date_str) == 4:  # Annual format: YYYY
                    date = pd.to_datetime(date_str + '-01-01')
                else:
                    date = pd.to_datetime(date_str)
            except:
                print(f"Warning: Could not parse date: {date_str}")
                continue
            
            # Convert price to float
            try:
                price = float(price)
            except (ValueError, TypeError):
                print(f"Warning: Invalid price value: {price}")
                price = 0.0
            
            # Create OHLCV format (using same value for OHLC since we have spot prices)
            df_records.append({
                'Date': date.strftime('%Y-%m-%d %H:%M:%S'),
                'Open': price,
                'High': price,
                'Low': price,
                'Close': price,
                'Volume': 0  # Spot prices don't have volume
            })
        
        if not df_records:
            print(f"No valid records to create DataFrame for {commodity_key}")
            return pd.DataFrame()
        
        df = pd.DataFrame(df_records)
        return df
        
    except Exception as e:
        print(f"Error normalizing data for {commodity_key}: {str(e)}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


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
            combined_df['Date'] = pd.to_datetime(combined_df['Date'], format='mixed')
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
    Main function to fetch and save energy commodities data from EIA
    """
    print("=" * 60)
    print("Energy Commodities Data Fetch Script (EIA API)")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    if not EIA_API_KEY:
        print("ERROR: ENERGY_API_KEY not found in environment variables")
        print("Please create a .env file with ENERGY_API_KEY=your_eia_key")
        print("Get your free API key at: https://www.eia.gov/opendata/")
        return
    
    success_count = 0
    
    for commodity_key, commodity_config in ENERGIES.items():
        print(f"\nProcessing {commodity_config['name']}...")
        
        # Fetch data
        raw_data = fetch_eia_data(
            route=commodity_config['route'],
            facets=commodity_config['facets'],
            frequency=commodity_config.get('frequency', 'daily')
        )
        
        if raw_data is None:
            print(f"Skipping {commodity_key} due to fetch error")
            continue
        
        # Normalize to DataFrame
        df = normalize_to_dataframe(raw_data, commodity_key)
        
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
