"""
Unified Data Ingestion Script
Orchestrates fetching data from both GoldAPI and Energy API
Implements ETL (Extract, Transform, Load) pipeline with isolated storage
"""
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Load environment variables
load_dotenv()

# Asset configuration mapping
ASSET_CONFIG = {
    "gold": {
        "api": "goldapi",
        "category": "metal",
        "symbol": "XAU/USD",
        "file": "data/raw/gold_raw.csv"
    },
    "silver": {
        "api": "goldapi",
        "category": "metal",
        "symbol": "XAG/USD",
        "file": "data/raw/silver_raw.csv"
    },
    "natgas": {
        "api": "energyapi",
        "category": "energy",
        "symbol": "NG",
        "file": "data/raw/natgas_raw.csv"
    },
    "oil": {
        "api": "energyapi",
        "category": "energy",
        "symbol": "BRENT",
        "file": "data/raw/oil_raw.csv"
    },
    "petrol": {
        "api": "energyapi",
        "category": "energy",
        "symbol": "BRENT",
        "file": "data/raw/petrol_raw.csv"
    }
}


def fetch_all_data():
    """
    Fetch data for all configured assets
    Following the ETL pattern with isolated storage
    """
    print("=" * 70)
    print("UNIFIED DATA INGESTION PIPELINE")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Import fetcher scripts
    try:
        from fetch_metals import main as fetch_metals_main
        from fetch_energies import main as fetch_energies_main
    except ImportError as e:
        print(f"Error importing fetcher scripts: {e}")
        return
    
    # Step 1: Extract - Fetch Precious Metals
    print("\n[STEP 1/3] EXTRACTING PRECIOUS METALS DATA")
    print("-" * 70)
    try:
        fetch_metals_main()
    except Exception as e:
        print(f"Error fetching metals: {e}")
    
    # Step 2: Extract - Fetch Energy Commodities
    print("\n[STEP 2/3] EXTRACTING ENERGY COMMODITIES DATA")
    print("-" * 70)
    try:
        fetch_energies_main()
    except Exception as e:
        print(f"Error fetching energies: {e}")
    
    # Step 3: Summary
    print("\n[STEP 3/3] INGESTION SUMMARY")
    print("-" * 70)
    
    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')
    
    for asset_name, asset_info in ASSET_CONFIG.items():
        filename = os.path.basename(asset_info['file'])
        filepath = os.path.join(data_dir, filename)
        
        if os.path.exists(filepath):
            import pandas as pd
            try:
                df = pd.read_csv(filepath)
                print(f"✓ {asset_name:10s} | {len(df):6d} records | {asset_info['symbol']:10s} | {filename}")
            except Exception as e:
                print(f"✗ {asset_name:10s} | Error reading file: {e}")
        else:
            print(f"✗ {asset_name:10s} | File not found: {filename}")
    
    print("\n" + "=" * 70)
    print("DATA INGESTION COMPLETE")
    print("=" * 70)
    
    print("\nNEXT STEPS:")
    print("1. Run 'python process_data.py' to create processed features")
    print("2. Run 'python train_lstm.py' to train models")


def main():
    """Main entry point"""
    fetch_all_data()


if __name__ == "__main__":
    main()
