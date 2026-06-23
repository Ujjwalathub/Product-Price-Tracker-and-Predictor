"""
Pydantic schemas for request/response validation
"""

from pydantic import BaseModel, Field
from typing import List, Dict
from datetime import date


class HealthResponse(BaseModel):
    """Health check response schema"""
    status: str = Field(..., description="Service status")
    ml_model_loaded: bool = Field(..., description="Whether ML models are loaded")


class Asset(BaseModel):
    """Asset information schema"""
    symbol: str = Field(..., description="Asset symbol (e.g., 'GC=F')")
    name: str = Field(..., description="Human-readable asset name")
    category: str = Field(..., description="Asset category (Metals, Energy, Crypto)")


class AssetsResponse(BaseModel):
    """Response schema for /api/assets endpoint"""
    assets: List[Asset]


class HistoricalDataPoint(BaseModel):
    """Single historical data point"""
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    close: float = Field(..., description="Closing price")


class HistoryResponse(BaseModel):
    """Response schema for /api/history/{symbol} endpoint"""
    symbol: str
    data: List[HistoricalDataPoint]


class ConfidenceInterval(BaseModel):
    """Confidence interval for predictions"""
    lower: float = Field(..., description="Lower bound of confidence interval")
    upper: float = Field(..., description="Upper bound of confidence interval")


class PredictionResponse(BaseModel):
    """Response schema for /api/predict/{symbol} endpoint"""
    symbol: str
    target_date: str = Field(..., description="Prediction date (T+1)")
    predicted_close: float = Field(..., description="Predicted closing price")
    confidence_interval: ConfidenceInterval
