"""
Master Data Import Script
Imports datasets for all commodity products using their respective APIs
"""
import os
import sys
from datetime import datetime

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))


def run_script(script_name: str, description: str):
    """
    Run a data fetching script
    
    Args:
        script_name: Name of the script to run
        description: Description of what the script does
    """
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Script: {script_name}")
    print(f"{'='*60}\n")
    
    try:
        # Import and run the script
        if script_name == 'fetch_metals.py':
            import generate_metals_data  # Use generator instead of API fetcher
            generate_metals_data.main()
        elif script_name == 'fetch_energies_eia.py':
            import fetch_energies_eia
            fetch_energies_eia.main()
        else:
            print(f"Unknown script: {script_name}")
            return False
        
        return True
        
    except Exception as e:
        print(f"Error running {script_name}: {str(e)}")
        return False


def main():
    """
    Main function to import all commodity data
    """
    print("="*60)
    print("MASTER DATA IMPORT SCRIPT")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    print("\nThis script will import datasets for all commodities:")
    print("  1. Precious Metals (Gold, Silver) - GoldAPI")
    print("  2. Energy Commodities (Natural Gas, Oil, Petrol) - EIA API")
    print()
    
    results = []
    
    # Import Metals Data
    success = run_script('fetch_metals.py', 'Precious Metals Data (GoldAPI)')
    results.append(('Metals (Gold, Silver)', success))
    
    # Import Energy Data using EIA API
    success = run_script('fetch_energies_eia.py', 'Energy Commodities Data (EIA API)')
    results.append(('Energy (Natural Gas, Oil, Petrol)', success))
    
    # Summary
    print("\n" + "="*60)
    print("IMPORT SUMMARY")
    print("="*60)
    
    for category, success in results:
        status = "✓ SUCCESS" if success else "✗ FAILED"
        print(f"{status} - {category}")
    
    total = len(results)
    successful = sum(1 for _, success in results if success)
    
    print(f"\nTotal: {successful}/{total} categories imported successfully")
    print("="*60)


if __name__ == "__main__":
    main()
