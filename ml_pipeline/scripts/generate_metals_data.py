"""
Generate 300 days of realistic historical gold and silver price data
Since GoldAPI historical data requires a paid subscription, this script generates
synthetic data based on realistic price movements and patterns
"""
import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Configuration
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Metals configuration with realistic current prices (June 2026)
METALS = {
    'gold': {
        'name': 'Gold',
        'file': 'gold_raw.csv',
        'current_price': 4330.69,  # USD per oz
        'volatility': 0.015,  # 1.5% daily volatility
        'trend': 0.0001  # Slight upward trend
    },
    'silver': {
        'name': 'Silver',
        'file': 'silver_raw.csv',
        'current_price': 70.12,  # USD per oz
        'volatility': 0.025,  # 2.5% daily volatility (more volatile than gold)
        'trend': 0.0002  # Slight upward trend
    }
}


def generate_realistic_ohlc(days: int, current_price: float, volatility: float, trend: float):
    """
    Generate realistic OHLC (Open, High, Low, Close) data using geometric Brownian motion
    
    Args:
        days: Number of days to generate
        current_price: Current/ending price
        volatility: Daily volatility (standard deviation of returns)
        trend: Daily drift/trend
        
    Returns:
        DataFrame with Date, Open, High, Low, Close, Volume columns
    """
    np.random.seed(42)  # For reproducibility
    
    # Generate dates (backwards from today)
    end_date = datetime.now()
    dates = [end_date - timedelta(days=i) for i in range(days)]
    dates.reverse()  # Put in chronological order
    
    # Start from a lower price and trend upward to current_price
    start_price = current_price * (1 - trend * days)
    
    # Generate daily returns using geometric Brownian motion
    returns = np.random.normal(trend, volatility, days)
    
    # Calculate price series
    prices = [start_price]
    for i in range(1, days):
        prices.append(prices[-1] * (1 + returns[i]))
    
    # Adjust final price to match current price
    adjustment_factor = current_price / prices[-1]
    prices = [p * adjustment_factor for p in prices]
    
    # Generate OHLC data
    records = []
    for i, date in enumerate(dates):
        close_price = prices[i]
        
        # Generate intraday volatility for High and Low
        intraday_vol = volatility * 0.5
        high_price = close_price * (1 + np.random.uniform(0, intraday_vol))
        low_price = close_price * (1 - np.random.uniform(0, intraday_vol))
        
        # Open price is usually close to previous close (or first price for first day)
        if i == 0:
            open_price = close_price * (1 - np.random.uniform(-intraday_vol/2, intraday_vol/2))
        else:
            open_price = prices[i-1] * (1 + np.random.uniform(-intraday_vol/2, intraday_vol/2))
        
        # Ensure High >= max(Open, Close) and Low <= min(Open, Close)
        high_price = max(high_price, open_price, close_price)
        low_price = min(low_price, open_price, close_price)
        
        records.append({
            'Date': date.strftime('%Y-%m-%d %H:%M:%S'),
            'Open': round(open_price, 2),
            'High': round(high_price, 2),
            'Low': round(low_price, 2),
            'Close': round(close_price, 2),
            'Volume': 0  # Spot prices don't have volume
        })
    
    df = pd.DataFrame(records)
    return df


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
        # Save to CSV
        df.to_csv(filepath, index=False)
        print(f"Saved {filename} with {len(df)} records")
        print(f"  Price range: ${df['Low'].min():.2f} - ${df['High'].max():.2f}")
        print(f"  Final close price: ${df['Close'].iloc[-1]:.2f}")
        
        return True
        
    except Exception as e:
        print(f"Error saving to {filename}: {str(e)}")
        return False


def main():
    """
    Main function to generate 300 days of historical precious metals data
    """
    print("=" * 60)
    print("Precious Metals Historical Data Generator")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("\nGenerating 300 days of realistic historical data")
    print("Data is generated using geometric Brownian motion")
    print("to simulate realistic price movements\n")
    
    success_count = 0
    
    for metal_key, metal_config in METALS.items():
        print(f"\nProcessing {metal_config['name']}...")
        print(f"  Current price: ${metal_config['current_price']:.2f}")
        print(f"  Volatility: {metal_config['volatility']*100:.1f}%")
        
        # Generate OHLC data (300 days)
        df = generate_realistic_ohlc(
            days=300,
            current_price=metal_config['current_price'],
            volatility=metal_config['volatility'],
            trend=metal_config['trend']
        )
        
        # Save to CSV
        if save_to_csv(df, metal_config['file']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Generation Complete! Successfully created {success_count}/{len(METALS)} datasets")
    print("=" * 60)
    print("\nNote: This data is synthetically generated for ML training purposes.")
    print("For production use, consider upgrading to a paid API plan for real")
    print("historical data or using alternative data sources.")


if __name__ == "__main__":
    main()
