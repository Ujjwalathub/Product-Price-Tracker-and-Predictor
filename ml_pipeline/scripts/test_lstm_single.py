"""
Single Asset LSTM Training Test
Quick test of the training pipeline on one commodity (gold)
"""

import os
import sys

# Add the scripts directory to the path
sys.path.insert(0, os.path.dirname(__file__))

# Import the training functions from lstm_tuner
from lstm_tuner import train_asset, ASSETS

def main():
    """Test training on a single asset (gold)"""
    print("=" * 70)
    print("SINGLE ASSET TRAINING TEST - GOLD")
    print("=" * 70)
    print("\nThis is a test run to verify the training pipeline works correctly.")
    print("Training on gold dataset only...\n")
    
    # Train gold only
    result = train_asset('gold')
    
    if result['success']:
        print("\n" + "=" * 70)
        print("✅ TEST SUCCESSFUL!")
        print("=" * 70)
        print("\nThe training pipeline is working correctly.")
        print("You can now run lstm_tuner.py to train all assets.")
        print("=" * 70)
    else:
        print("\n" + "=" * 70)
        print("❌ TEST FAILED!")
        print("=" * 70)
        print(f"\nError: {result.get('error', 'Unknown error')}")
        print("=" * 70)
        sys.exit(1)

if __name__ == "__main__":
    main()
