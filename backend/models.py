"""
ML Model Management and Inference Engine
"""

import os
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import yfinance as yf

from config import settings
from schemas import HistoricalDataPoint

logger = logging.getLogger(__name__)


class ModelManager:
    """
    Manages ML model lifecycle and inference operations.
    
    Critical Rules:
    1. Models are loaded ONCE during startup
    2. Never call load inside endpoint routes
    3. All inference operations are stateless
    """
    
    def __init__(self):
        self.models: Dict[str, any] = {}
        self.scalers: Dict[str, any] = {}
        self.models_loaded = False
        
        # Load all models during initialization
        self._load_models()
    
    def _load_models(self):
        """
        Load all ML models from disk during application startup.
        This method is called ONCE in the @app.on_event("startup") lifecycle.
        """
        try:
            # Import TensorFlow/Keras here to avoid import errors if not installed
            from tensorflow import keras
            
            logger.info(f"Loading models from {settings.MODEL_PATH}")
            
            for symbol, model_file in settings.MODEL_MAPPING.items():
                model_path = os.path.join(settings.MODEL_PATH, model_file)
                
                if os.path.exists(model_path):
                    try:
                        self.models[symbol] = keras.models.load_model(model_path)
                        logger.info(f"Loaded model for {symbol}: {model_file}")
                    except Exception as e:
                        logger.error(f"Failed to load model for {symbol}: {str(e)}")
                else:
                    logger.warning(f"Model file not found: {model_path}")
            
            if self.models:
                self.models_loaded = True
                logger.info(f"Successfully loaded {len(self.models)} models")
            else:
                logger.error("No models were loaded!")
                
        except ImportError as e:
            logger.error(f"Failed to import required libraries: {str(e)}")
            logger.error("Please install: pip install tensorflow numpy pandas yfinance scikit-learn")
        except Exception as e:
            logger.error(f"Unexpected error loading models: {str(e)}")
    
    async def get_historical_data(self, symbol: str, days: int = 15) -> List[HistoricalDataPoint]:
        """
        Fetch historical price data for a symbol.
        
        Args:
            symbol: Asset symbol (e.g., 'GC=F')
            days: Number of days to retrieve
            
        Returns:
            List of historical data points
            
        Raises:
            ValueError: If symbol is not supported
        """
        if symbol not in settings.MODEL_MAPPING:
            raise ValueError(f"Unsupported symbol: {symbol}")
        
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days + 10)  # Extra buffer
            
            # Fetch data from Yahoo Finance
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, end=end_date)
            
            if df.empty:
                raise ValueError(f"No data available for {symbol}")
            
            # Convert to response format
            df = df.reset_index()
            df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
            
            # Take only the requested number of days
            df = df.tail(days)
            
            history = [
                HistoricalDataPoint(
                    date=row['Date'],
                    close=float(row['Close'])
                )
                for _, row in df.iterrows()
            ]
            
            return history
            
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {str(e)}")
            raise
    
    def _calculate_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate required features for ML model.
        
        Features:
        - SMA_7: 7-day Simple Moving Average
        - SMA_15: 15-day Simple Moving Average
        - Daily_Return_Pct: Daily return percentage
        
        Args:
            df: DataFrame with 'Close' column
            
        Returns:
            DataFrame with calculated features
        """
        df = df.copy()
        
        # Calculate moving averages
        df['SMA_7'] = df['Close'].rolling(window=7, min_periods=1).mean()
        df['SMA_15'] = df['Close'].rolling(window=15, min_periods=1).mean()
        
        # Calculate daily returns
        df['Daily_Return_Pct'] = df['Close'].pct_change() * 100
        df['Daily_Return_Pct'] = df['Daily_Return_Pct'].fillna(0)
        
        return df
    
    def _prepare_lstm_sequence(self, df: pd.DataFrame, sequence_length: int = 60) -> np.ndarray:
        """
        Prepare data sequence for LSTM model.
        
        Args:
            df: DataFrame with features
            sequence_length: Number of time steps for LSTM
            
        Returns:
            Numpy array shaped for LSTM input
        """
        # Use Close price for LSTM sequence
        values = df['Close'].values
        
        # Normalize the data
        from sklearn.preprocessing import MinMaxScaler
        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled_values = scaler.fit_transform(values.reshape(-1, 1))
        
        # Take the last sequence_length points
        if len(scaled_values) >= sequence_length:
            sequence = scaled_values[-sequence_length:]
        else:
            # Pad with zeros if not enough data
            padding = np.zeros((sequence_length - len(scaled_values), 1))
            sequence = np.vstack([padding, scaled_values])
        
        # Reshape for LSTM: (batch_size, time_steps, features)
        sequence = sequence.reshape(1, sequence_length, 1)
        
        return sequence, scaler
    
    async def predict(self, symbol: str) -> Dict[str, any]:
        """
        Generate price prediction for T+1.
        
        Args:
            symbol: Asset symbol
            
        Returns:
            Dictionary with predicted_close and confidence_interval
            
        Raises:
            ValueError: If symbol is not supported or model not loaded
        """
        if symbol not in self.models:
            raise ValueError(f"No model available for {symbol}")
        
        model = self.models[symbol]
        
        try:
            # Fetch recent historical data (need 60+ days for LSTM)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=90)
            
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, end=end_date)
            
            if df.empty or len(df) < 15:
                raise ValueError(f"Insufficient data for {symbol}")
            
            # Reset index to get Date as column
            df = df.reset_index()
            
            # Calculate features
            df = self._calculate_features(df)
            
            # Prepare sequence for LSTM
            sequence, scaler = self._prepare_lstm_sequence(df, sequence_length=60)
            
            # Run inference (stateless operation)
            prediction_scaled = model.predict(sequence, verbose=0)
            
            # Inverse transform to get actual price
            predicted_close = float(scaler.inverse_transform(prediction_scaled)[0, 0])
            
            # Calculate confidence interval (simple approach: ±2% of prediction)
            # In production, this should be based on model's prediction uncertainty
            confidence_margin = predicted_close * 0.02
            
            result = {
                "predicted_close": round(predicted_close, 2),
                "confidence_interval": {
                    "lower": round(predicted_close - confidence_margin, 2),
                    "upper": round(predicted_close + confidence_margin, 2)
                }
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Prediction error for {symbol}: {str(e)}")
            raise
