"""
LSTM Architecture & Hyperparameter Tuning Script
Automated hyperparameter search using Keras Tuner for commodity price prediction

Based on PRD requirements:
- 15-day lookback window
- MinMaxScaler normalization with persistence
- Dynamic LSTM architecture exploration
- Chronological train/test split (80/20)
- RMSE and MAPE evaluation metrics
"""

import os
import sys
import numpy as np
import pandas as pd
import joblib
import warnings
from pathlib import Path
from datetime import datetime
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_squared_error, mean_absolute_percentage_error

# TensorFlow and Keras imports
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Suppress TensorFlow warnings
import tensorflow as tf
from tensorflow import keras
from keras import layers, models, callbacks
import keras_tuner as kt

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# ============================================================================
# CONFIGURATION
# ============================================================================

# Directories
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR.parent / 'data'
PROCESSED_DATA_DIR = DATA_DIR / 'processed'
SCALER_DIR = DATA_DIR / 'scalers'
MODEL_DIR = SCRIPT_DIR.parent / 'models'
TUNER_DIR = SCRIPT_DIR.parent / 'tuner_logs'

# Ensure directories exist
SCALER_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)
TUNER_DIR.mkdir(parents=True, exist_ok=True)

# Assets to train
ASSETS = ['gold', 'silver', 'natgas', 'oil', 'petrol']

# LSTM Configuration (from PRD)
TIME_STEPS = 15  # 15-day lookback window
FEATURES = 1     # Single feature: Close price
TRAIN_SPLIT = 0.8  # 80% training, 20% testing

# Hyperparameter Search Space (from PRD)
HP_UNITS = [32, 64, 128, 256]
HP_NUM_LAYERS = [1, 2, 3]
HP_DROPOUT = [0.1, 0.2, 0.3, 0.4]
HP_LEARNING_RATE = [0.01, 0.001, 0.0001]

# Tuner Configuration
MAX_TRIALS = 50  # Number of hyperparameter combinations to try
EXECUTIONS_PER_TRIAL = 1  # Number of times to train each configuration
EPOCHS = 100
BATCH_SIZE = 32
EARLY_STOPPING_PATIENCE = 10


# ============================================================================
# DATA PREPROCESSING FUNCTIONS
# ============================================================================

def load_cleaned_data(asset_name: str) -> pd.DataFrame:
    """
    Load cleaned CSV file for an asset.
    
    Args:
        asset_name: Name of the asset (e.g., 'gold', 'silver')
        
    Returns:
        DataFrame with cleaned data
    """
    filename = f"{asset_name}_cleaned.csv"
    filepath = PROCESSED_DATA_DIR / filename
    
    if not filepath.exists():
        raise FileNotFoundError(f"Cleaned data file not found: {filepath}")
    
    df = pd.read_csv(filepath)
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date').reset_index(drop=True)
    
    print(f"✓ Loaded {len(df)} records from {filename}")
    print(f"  Date range: {df['Date'].min().date()} to {df['Date'].max().date()}")
    print(f"  Columns: {list(df.columns)}")
    
    return df


def normalize_data(data: np.ndarray, asset_name: str, scaler: MinMaxScaler = None) -> tuple:
    """
    Normalize data using MinMaxScaler with feature_range=(0, 1).
    Saves scaler to disk for later inverse transformation.
    
    Args:
        data: numpy array of Close prices
        asset_name: Name of the asset
        scaler: Existing scaler (if None, creates new one)
        
    Returns:
        Tuple of (scaled_data, scaler)
    """
    scaler_filename = f"{asset_name}_scaler.pkl"
    scaler_path = SCALER_DIR / scaler_filename
    
    if scaler is None:
        # Create and fit new scaler
        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled_data = scaler.fit_transform(data.reshape(-1, 1))
        
        # Save scaler to disk (CRITICAL for API predictions)
        joblib.dump(scaler, scaler_path)
        print(f"✓ MinMaxScaler fitted and saved to {scaler_filename}")
    else:
        # Use existing scaler
        scaled_data = scaler.transform(data.reshape(-1, 1))
        print(f"✓ Data normalized using existing scaler")
    
    return scaled_data, scaler


def create_sequences(data: np.ndarray, time_steps: int = TIME_STEPS) -> tuple:
    """
    Create 3D tensor sequences for LSTM training.
    Shape: [samples, time_steps, features]
    
    Args:
        data: Scaled price data (1D array)
        time_steps: Number of time steps for lookback window
        
    Returns:
        Tuple of (X, y) where:
        - X: 3D array of shape [samples, time_steps, features]
        - y: 1D array of target values (next day's price)
    """
    X, y = [], []
    
    for i in range(time_steps, len(data)):
        # X: Previous 'time_steps' days
        X.append(data[i - time_steps:i, 0])
        # y: Target (next day's price)
        y.append(data[i, 0])
    
    X = np.array(X)
    y = np.array(y)
    
    # Reshape X to 3D tensor: [samples, time_steps, features]
    X = X.reshape((X.shape[0], X.shape[1], FEATURES))
    
    print(f"✓ Created sequences:")
    print(f"  X shape: {X.shape} [samples, time_steps, features]")
    print(f"  y shape: {y.shape}")
    
    return X, y


def chronological_split(X: np.ndarray, y: np.ndarray, train_ratio: float = TRAIN_SPLIT) -> tuple:
    """
    Split data chronologically into training and testing sets.
    CRITICAL: Never use random shuffling on time-series data.
    
    Args:
        X: Feature sequences
        y: Target values
        train_ratio: Ratio of training data (default: 0.8)
        
    Returns:
        Tuple of (X_train, X_test, y_train, y_test)
    """
    split_idx = int(len(X) * train_ratio)
    
    X_train = X[:split_idx]
    X_test = X[split_idx:]
    y_train = y[:split_idx]
    y_test = y[split_idx:]
    
    print(f"✓ Chronological split (train/test: {int(train_ratio*100)}/{int((1-train_ratio)*100)}):")
    print(f"  Training samples: {len(X_train)}")
    print(f"  Testing samples: {len(X_test)}")
    
    return X_train, X_test, y_train, y_test


# ============================================================================
# LSTM MODEL BUILDER
# ============================================================================

def build_model(hp: kt.HyperParameters, input_shape: tuple) -> keras.Model:
    """
    Dynamic LSTM model builder with hyperparameter tuning.
    Explores different architectures based on the search space defined in PRD.
    
    Args:
        hp: Keras Tuner HyperParameters object
        input_shape: Shape of input data (time_steps, features)
        
    Returns:
        Compiled Keras Sequential model
    """
    model = models.Sequential()
    
    # Hyperparameters to tune
    num_layers = hp.Choice('num_layers', values=HP_NUM_LAYERS)
    units = hp.Choice('units', values=HP_UNITS)
    dropout_rate = hp.Choice('dropout', values=HP_DROPOUT)
    learning_rate = hp.Choice('learning_rate', values=HP_LEARNING_RATE)
    
    # Build LSTM layers dynamically
    for i in range(num_layers):
        # return_sequences=True for all layers except the last
        return_sequences = (i < num_layers - 1)
        
        if i == 0:
            # First layer needs input_shape
            model.add(layers.LSTM(
                units=units,
                return_sequences=return_sequences,
                input_shape=input_shape
            ))
        else:
            # Subsequent layers
            model.add(layers.LSTM(
                units=units,
                return_sequences=return_sequences
            ))
        
        # Add Dropout after each LSTM layer
        model.add(layers.Dropout(dropout_rate))
    
    # Output layer (single neuron for price prediction)
    model.add(layers.Dense(1))
    
    # Compile model with Adam optimizer and MSE loss
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=learning_rate),
        loss='mean_squared_error',
        metrics=['mae']
    )
    
    return model


# ============================================================================
# HYPERPARAMETER TUNING
# ============================================================================

def tune_hyperparameters(asset_name: str, X_train: np.ndarray, y_train: np.ndarray,
                         X_test: np.ndarray, y_test: np.ndarray) -> kt.Tuner:
    """
    Execute Keras Tuner hyperparameter search.
    Uses RandomSearch to explore the hyperparameter space.
    
    Args:
        asset_name: Name of the asset
        X_train: Training features
        y_train: Training targets
        X_test: Validation features
        y_test: Validation targets
        
    Returns:
        Trained Keras Tuner object
    """
    print(f"\n{'='*70}")
    print(f"HYPERPARAMETER TUNING: {asset_name.upper()}")
    print(f"{'='*70}")
    
    # Create tuner directory for this asset
    tuner_project_dir = TUNER_DIR / asset_name
    tuner_project_dir.mkdir(parents=True, exist_ok=True)
    
    # Initialize RandomSearch tuner
    tuner = kt.RandomSearch(
        hypermodel=lambda hp: build_model(hp, input_shape=(TIME_STEPS, FEATURES)),
        objective='val_loss',
        max_trials=MAX_TRIALS,
        executions_per_trial=EXECUTIONS_PER_TRIAL,
        directory=tuner_project_dir,
        project_name=f'{asset_name}_lstm_tuning',
        overwrite=True
    )
    
    print(f"\n🔍 Search Space:")
    print(f"   Units: {HP_UNITS}")
    print(f"   Layers: {HP_NUM_LAYERS}")
    print(f"   Dropout: {HP_DROPOUT}")
    print(f"   Learning Rate: {HP_LEARNING_RATE}")
    print(f"   Max Trials: {MAX_TRIALS}")
    
    # Early stopping callback
    early_stop = callbacks.EarlyStopping(
        monitor='val_loss',
        patience=EARLY_STOPPING_PATIENCE,
        restore_best_weights=True,
        verbose=0
    )
    
    # Start hyperparameter search
    print(f"\n🚀 Starting hyperparameter search...")
    print(f"   This may take several minutes...\n")
    
    tuner.search(
        X_train, y_train,
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        validation_data=(X_test, y_test),
        callbacks=[early_stop],
        verbose=0
    )
    
    # Get best hyperparameters
    best_hps = tuner.get_best_hyperparameters(num_trials=1)[0]
    
    print(f"\n✅ Hyperparameter search complete!")
    print(f"\n🏆 Best Hyperparameters:")
    print(f"   Units: {best_hps.get('units')}")
    print(f"   Layers: {best_hps.get('num_layers')}")
    print(f"   Dropout: {best_hps.get('dropout')}")
    print(f"   Learning Rate: {best_hps.get('learning_rate')}")
    
    return tuner


# ============================================================================
# MODEL EVALUATION
# ============================================================================

def evaluate_model(model: keras.Model, X_test: np.ndarray, y_test: np.ndarray,
                  scaler: MinMaxScaler, asset_name: str) -> dict:
    """
    Evaluate model on test data using RMSE and MAPE metrics.
    
    Args:
        model: Trained Keras model
        X_test: Test features
        y_test: Test targets (scaled)
        scaler: MinMaxScaler for inverse transformation
        asset_name: Name of the asset
        
    Returns:
        Dictionary with evaluation metrics
    """
    print(f"\n{'='*70}")
    print(f"MODEL EVALUATION: {asset_name.upper()}")
    print(f"{'='*70}")
    
    # Make predictions
    y_pred_scaled = model.predict(X_test, verbose=0)
    
    # Inverse transform to get real-world prices
    y_test_real = scaler.inverse_transform(y_test.reshape(-1, 1))
    y_pred_real = scaler.inverse_transform(y_pred_scaled)
    
    # Calculate RMSE (Root Mean Squared Error)
    rmse = np.sqrt(mean_squared_error(y_test_real, y_pred_real))
    
    # Calculate MAPE (Mean Absolute Percentage Error)
    mape = mean_absolute_percentage_error(y_test_real, y_pred_real) * 100
    
    # Additional metrics
    mae = np.mean(np.abs(y_test_real - y_pred_real))
    mean_price = np.mean(y_test_real)
    
    print(f"\n📊 Evaluation Metrics (on {len(y_test)} test samples):")
    print(f"   {'─'*60}")
    print(f"   Root Mean Squared Error (RMSE): ${rmse:.2f}")
    print(f"   Mean Absolute Percentage Error (MAPE): {mape:.2f}%")
    print(f"   {'─'*60}")
    print(f"   Mean Absolute Error (MAE): ${mae:.2f}")
    print(f"   Mean Test Price: ${mean_price:.2f}")
    print(f"   RMSE as % of Mean Price: {(rmse/mean_price)*100:.2f}%")
    
    # Show sample predictions
    print(f"\n📈 Sample Predictions (first 5 test samples):")
    print(f"   {'Actual':<12} {'Predicted':<12} {'Error':<12} {'Error %'}")
    print(f"   {'─'*60}")
    for i in range(min(5, len(y_test_real))):
        actual = y_test_real[i][0]
        predicted = y_pred_real[i][0]
        error = abs(actual - predicted)
        error_pct = (error / actual) * 100
        print(f"   ${actual:<11.2f} ${predicted:<11.2f} ${error:<11.2f} {error_pct:.2f}%")
    
    return {
        'rmse': rmse,
        'mape': mape,
        'mae': mae,
        'mean_price': mean_price,
        'num_test_samples': len(y_test)
    }


# ============================================================================
# MODEL EXPORT
# ============================================================================

def export_model(model: keras.Model, asset_name: str) -> Path:
    """
    Export the best model to disk in Keras format.
    
    Args:
        model: Trained Keras model
        asset_name: Name of the asset
        
    Returns:
        Path to saved model file
    """
    model_filename = f"{asset_name}_best_lstm.keras"
    model_path = MODEL_DIR / model_filename
    
    # Save model in Keras format
    model.save(model_path)
    
    print(f"\n✅ Model saved successfully!")
    print(f"   Path: {model_path.absolute()}")
    print(f"   Format: Keras (.keras)")
    
    return model_path


# ============================================================================
# MAIN TRAINING PIPELINE
# ============================================================================

def train_asset(asset_name: str) -> dict:
    """
    Complete training pipeline for a single asset:
    1. Load cleaned data
    2. Normalize with MinMaxScaler
    3. Create sequences
    4. Chronological split
    5. Hyperparameter tuning
    6. Model evaluation
    7. Model export
    
    Args:
        asset_name: Name of the asset
        
    Returns:
        Dictionary with training results
    """
    print(f"\n{'#'*70}")
    print(f"# TRAINING PIPELINE: {asset_name.upper()}")
    print(f"{'#'*70}")
    
    try:
        # Step 1: Load cleaned data
        print(f"\n[1/7] Loading cleaned data...")
        df = load_cleaned_data(asset_name)
        close_prices = df['Close'].values
        
        # Step 2: Normalize data
        print(f"\n[2/7] Normalizing data with MinMaxScaler...")
        scaled_data, scaler = normalize_data(close_prices, asset_name)
        
        # Step 3: Create sequences
        print(f"\n[3/7] Creating {TIME_STEPS}-day sequences...")
        X, y = create_sequences(scaled_data, TIME_STEPS)
        
        # Step 4: Chronological split
        print(f"\n[4/7] Splitting data chronologically...")
        X_train, X_test, y_train, y_test = chronological_split(X, y, TRAIN_SPLIT)
        
        # Step 5: Hyperparameter tuning
        print(f"\n[5/7] Starting hyperparameter tuning...")
        tuner = tune_hyperparameters(asset_name, X_train, y_train, X_test, y_test)
        
        # Get best model
        best_model = tuner.get_best_models(num_models=1)[0]
        
        # Step 6: Evaluate model
        print(f"\n[6/7] Evaluating best model...")
        metrics = evaluate_model(best_model, X_test, y_test, scaler, asset_name)
        
        # Step 7: Export model
        print(f"\n[7/7] Exporting model...")
        model_path = export_model(best_model, asset_name)
        
        # Success summary
        print(f"\n{'='*70}")
        print(f"✅ SUCCESS: {asset_name.upper()} model training complete!")
        print(f"{'='*70}")
        print(f"   Model: {model_path.name}")
        print(f"   Scaler: {asset_name}_scaler.pkl")
        print(f"   RMSE: ${metrics['rmse']:.2f}")
        print(f"   MAPE: {metrics['mape']:.2f}%")
        print(f"{'='*70}")
        
        return {
            'asset': asset_name,
            'success': True,
            'model_path': str(model_path),
            'scaler_path': str(SCALER_DIR / f"{asset_name}_scaler.pkl"),
            'metrics': metrics
        }
        
    except Exception as e:
        print(f"\n❌ ERROR training {asset_name}: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return {
            'asset': asset_name,
            'success': False,
            'error': str(e)
        }


def main():
    """
    Main function to train LSTM models for all assets.
    """
    print("=" * 70)
    print("LSTM ARCHITECTURE & HYPERPARAMETER TUNING")
    print("=" * 70)
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"TensorFlow Version: {tf.__version__}")
    print(f"Keras Version: {keras.__version__}")
    print(f"\nConfiguration:")
    print(f"  Time Steps (Lookback): {TIME_STEPS} days")
    print(f"  Features: {FEATURES} (Close price)")
    print(f"  Train/Test Split: {int(TRAIN_SPLIT*100)}/{int((1-TRAIN_SPLIT)*100)}")
    print(f"  Max Trials: {MAX_TRIALS}")
    print(f"  Epochs: {EPOCHS}")
    print(f"  Batch Size: {BATCH_SIZE}")
    print(f"  Early Stopping Patience: {EARLY_STOPPING_PATIENCE}")
    print("=" * 70)
    
    results = []
    
    # Train each asset
    for asset_name in ASSETS:
        result = train_asset(asset_name)
        results.append(result)
    
    # Final summary
    print(f"\n\n{'#'*70}")
    print(f"# TRAINING COMPLETE - SUMMARY")
    print(f"{'#'*70}\n")
    
    successful = [r for r in results if r['success']]
    failed = [r for r in results if not r['success']]
    
    print(f"✅ Successfully trained: {len(successful)}/{len(ASSETS)} models\n")
    
    if successful:
        print(f"{'Asset':<15} {'RMSE':<15} {'MAPE':<15} {'Status'}")
        print(f"{'─'*70}")
        for r in successful:
            rmse = r['metrics']['rmse']
            mape = r['metrics']['mape']
            print(f"{r['asset']:<15} ${rmse:<14.2f} {mape:<14.2f}% ✓")
    
    if failed:
        print(f"\n❌ Failed models:")
        for r in failed:
            print(f"   - {r['asset']}: {r['error']}")
    
    print(f"\n{'='*70}")
    print(f"📂 Output Directories:")
    print(f"   Models: {MODEL_DIR.absolute()}")
    print(f"   Scalers: {SCALER_DIR.absolute()}")
    print(f"   Tuner Logs: {TUNER_DIR.absolute()}")
    print(f"{'='*70}")
    
    print(f"\n📊 Next Step: Use these models in the backend API for predictions!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
