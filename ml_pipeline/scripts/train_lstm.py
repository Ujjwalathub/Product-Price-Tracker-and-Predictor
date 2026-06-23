"""
LSTM Model Training Script for Commodity Price Prediction
This script trains separate LSTM models for each commodity
"""
import numpy as np
import pandas as pd
import pickle
import os
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping
import matplotlib.pyplot as plt

# Configuration
LOOKBACK_DAYS = 15
COMMODITIES = ['gold', 'silver', 'oil', 'natgas', 'petrol']
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')
SCALER_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'scalers')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', 'models')

# Create directories if they don't exist
os.makedirs(SCALER_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)


def load_data(commodity):
    """
    Load commodity data from CSV file
    
    Args:
        commodity: Name of the commodity (gold, oil, etc.)
        
    Returns:
        DataFrame with commodity data
    """
    filename = f"{commodity}_raw.csv"
    filepath = os.path.join(DATA_DIR, filename)
    
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Data file not found: {filepath}")
    
    df = pd.read_csv(filepath)
    print(f"Loaded {len(df)} records for {commodity}")
    
    return df


def prepare_sequences(data, lookback=15):
    """
    Create sequences for LSTM training
    
    Args:
        data: Scaled price data
        lookback: Number of previous days to use
        
    Returns:
        X (features) and y (targets) arrays
    """
    X, y = [], []
    
    for i in range(lookback, len(data)):
        X.append(data[i-lookback:i, 0])
        y.append(data[i, 0])
    
    return np.array(X), np.array(y)


def build_lstm_model(input_shape):
    """
    Build LSTM model architecture
    
    Args:
        input_shape: Shape of input data (lookback_days, features)
        
    Returns:
        Compiled Keras model
    """
    model = Sequential([
        # First LSTM layer
        LSTM(units=50, return_sequences=True, input_shape=input_shape),
        Dropout(0.2),
        
        # Second LSTM layer
        LSTM(units=50, return_sequences=False),
        Dropout(0.2),
        
        # Dense output layer
        Dense(units=1)
    ])
    
    model.compile(optimizer='adam', loss='mean_squared_error', metrics=['mae'])
    
    return model


def train_commodity_model(commodity):
    """
    Train LSTM model for a specific commodity
    
    Args:
        commodity: Name of the commodity
    """
    print("\n" + "=" * 60)
    print(f"Training LSTM Model for {commodity.upper()}")
    print("=" * 60)
    
    # Load data
    df = load_data(commodity)
    
    # Extract Close prices
    prices = df['Close'].values.reshape(-1, 1)
    
    # Initialize and fit scaler
    scaler = MinMaxScaler(feature_range=(0, 1))
    scaled_data = scaler.fit_transform(prices)
    
    print(f"Data shape: {scaled_data.shape}")
    print(f"Price range: ${prices.min():.2f} - ${prices.max():.2f}")
    
    # Create sequences
    X, y = prepare_sequences(scaled_data, lookback=LOOKBACK_DAYS)
    
    # Reshape X for LSTM [samples, time steps, features]
    X = X.reshape(X.shape[0], X.shape[1], 1)
    
    print(f"Sequences created: X shape = {X.shape}, y shape = {y.shape}")
    
    # Split into train and test sets
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, shuffle=False
    )
    
    print(f"Train size: {len(X_train)}, Test size: {len(X_test)}")
    
    # Build model
    model = build_lstm_model(input_shape=(LOOKBACK_DAYS, 1))
    
    print("\nModel Architecture:")
    model.summary()
    
    # Early stopping callback
    early_stop = EarlyStopping(
        monitor='val_loss',
        patience=10,
        restore_best_weights=True
    )
    
    # Train model
    print("\nTraining model...")
    history = model.fit(
        X_train, y_train,
        epochs=50,
        batch_size=32,
        validation_data=(X_test, y_test),
        callbacks=[early_stop],
        verbose=1
    )
    
    # Evaluate model
    train_loss, train_mae = model.evaluate(X_train, y_train, verbose=0)
    test_loss, test_mae = model.evaluate(X_test, y_test, verbose=0)
    
    print(f"\nTraining Loss: {train_loss:.6f}, MAE: {train_mae:.6f}")
    print(f"Test Loss: {test_loss:.6f}, MAE: {test_mae:.6f}")
    
    # Save model
    model_path = os.path.join(MODEL_DIR, f"{commodity}_lstm.h5")
    model.save(model_path)
    print(f"Model saved to: {model_path}")
    
    # Save scaler
    scaler_path = os.path.join(SCALER_DIR, f"{commodity}_scaler.pkl")
    with open(scaler_path, 'wb') as f:
        pickle.dump(scaler, f)
    print(f"Scaler saved to: {scaler_path}")
    
    # Plot training history
    plt.figure(figsize=(12, 4))
    
    plt.subplot(1, 2, 1)
    plt.plot(history.history['loss'], label='Train Loss')
    plt.plot(history.history['val_loss'], label='Val Loss')
    plt.title(f'{commodity.upper()} - Training Loss')
    plt.xlabel('Epoch')
    plt.ylabel('Loss')
    plt.legend()
    
    plt.subplot(1, 2, 2)
    plt.plot(history.history['mae'], label='Train MAE')
    plt.plot(history.history['val_mae'], label='Val MAE')
    plt.title(f'{commodity.upper()} - Mean Absolute Error')
    plt.xlabel('Epoch')
    plt.ylabel('MAE')
    plt.legend()
    
    plt.tight_layout()
    plot_path = os.path.join(MODEL_DIR, f"{commodity}_training_history.png")
    plt.savefig(plot_path)
    print(f"Training plot saved to: {plot_path}")
    plt.close()


def main():
    """
    Main function to train models for all commodities
    """
    print("=" * 60)
    print("LSTM Model Training Pipeline")
    print("=" * 60)
    
    for commodity in COMMODITIES:
        try:
            train_commodity_model(commodity)
        except Exception as e:
            print(f"\nError training model for {commodity}: {str(e)}")
            continue
    
    print("\n" + "=" * 60)
    print("Training Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
