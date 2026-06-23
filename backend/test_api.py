"""
Simple API test script
Run after starting the server to verify endpoints
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"

def print_response(title: str, response):
    """Pretty print API response"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        try:
            print(json.dumps(response.json(), indent=2))
        except:
            print(response.text)
    else:
        print(f"Error: {response.text}")

def test_health():
    """Test health check endpoint"""
    response = requests.get(f"{BASE_URL}/api/health")
    print_response("Health Check", response)
    return response.status_code == 200

def test_assets():
    """Test assets catalog endpoint"""
    response = requests.get(f"{BASE_URL}/api/assets")
    print_response("Assets Catalog", response)
    return response.status_code == 200

def test_history(symbol: str = "GC=F", days: int = 5):
    """Test historical data endpoint"""
    response = requests.get(f"{BASE_URL}/api/history/{symbol}?days={days}")
    print_response(f"Historical Data - {symbol} ({days} days)", response)
    return response.status_code == 200

def test_predict(symbol: str = "GC=F"):
    """Test prediction endpoint"""
    print(f"\n⏳ Running ML prediction for {symbol}...")
    print(f"This may take 5-10 seconds on first call...")
    
    start_time = datetime.now()
    response = requests.get(f"{BASE_URL}/api/predict/{symbol}")
    end_time = datetime.now()
    
    elapsed = (end_time - start_time).total_seconds()
    
    print_response(f"Price Prediction - {symbol} (took {elapsed:.2f}s)", response)
    return response.status_code == 200

def main():
    """Run all tests"""
    print("="*60)
    print("  Price Tracker API Test Suite")
    print("="*60)
    print(f"Target: {BASE_URL}")
    
    tests = [
        ("Health Check", test_health),
        ("Assets Catalog", test_assets),
        ("Historical Data", lambda: test_history("GC=F", 10)),
        ("Prediction (Gold)", lambda: test_predict("GC=F")),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, "✓ PASSED" if success else "✗ FAILED"))
        except requests.exceptions.ConnectionError:
            print(f"\n❌ Connection Error: Cannot connect to {BASE_URL}")
            print("Make sure the backend server is running!")
            return
        except Exception as e:
            results.append((name, f"✗ ERROR: {str(e)}"))
    
    # Summary
    print(f"\n{'='*60}")
    print("  Test Summary")
    print(f"{'='*60}")
    for name, result in results:
        print(f"{name:.<40} {result}")
    
    passed = sum(1 for _, r in results if "PASSED" in r)
    total = len(results)
    print(f"\nTotal: {passed}/{total} tests passed")

if __name__ == "__main__":
    main()
