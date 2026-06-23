"""
FastAPI Backend for Price Tracker & Predictor
Phase 3 - RESTful API Development
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional
import logging
from datetime import datetime, timedelta

from models import ModelManager
from schemas import (
    HealthResponse,
    AssetsResponse,
    HistoryResponse,
    PredictionResponse,
    Asset
)
from cache import CacheManager
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global instances
model_manager: Optional[ModelManager] = None
cache_manager: Optional[CacheManager] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifecycle manager for FastAPI application.
    Loads ML models during startup and cleans up on shutdown.
    """
    global model_manager, cache_manager
    
    logger.info("Starting application initialization...")
    
    try:
        # Initialize cache manager
        cache_manager = CacheManager()
        logger.info("Cache manager initialized")
        
        # Initialize model manager (loads all ML models)
        model_manager = ModelManager()
        logger.info("Model manager initialized successfully")
        
        yield
        
    except Exception as e:
        logger.error(f"Failed to initialize application: {str(e)}")
        raise
    finally:
        # Cleanup
        logger.info("Shutting down application...")
        if cache_manager:
            cache_manager.close()
        logger.info("Application shutdown complete")


# Initialize FastAPI app
app = FastAPI(
    title="Price Tracker & Predictor API",
    description="RESTful API for commodity price prediction using ML models",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint for load balancers.
    Returns status and model loading state.
    """
    models_loaded = model_manager is not None and model_manager.models_loaded
    
    return HealthResponse(
        status="online",
        ml_model_loaded=models_loaded
    )


@app.get("/api/products", response_model=AssetsResponse)
async def get_products():
    """
    Returns the catalog of supported products/assets for the frontend search bar.
    Alias for /api/assets for integration compatibility.
    """
    assets = [
        Asset(symbol="GC=F", name="Gold", category="Metals"),
        Asset(symbol="SI=F", name="Silver", category="Metals"),
        Asset(symbol="CL=F", name="Crude Oil", category="Energy"),
        Asset(symbol="NG=F", name="Natural Gas", category="Energy"),
        Asset(symbol="RB=F", name="Gasoline", category="Energy"),
    ]
    
    return AssetsResponse(assets=assets)


@app.get("/api/assets", response_model=AssetsResponse)
async def get_assets():
    """
    Returns the catalog of supported assets for the frontend.
    Legacy endpoint - use /api/products for new integrations.
    """
    return await get_products()


@app.get("/api/prices/{symbol}", response_model=HistoryResponse)
async def get_prices(
    symbol: str,
    days: int = Query(default=15, ge=1, le=90, description="Number of days of historical data")
):
    """
    Fetches historical price data for a given symbol.
    Alias for /api/history/{symbol} for integration compatibility.
    
    Args:
        symbol: Asset symbol (e.g., 'GC=F' for Gold)
        days: Number of days to retrieve (1-90, default 15)
    
    Returns:
        Historical price data
    """
    return await get_history(symbol, days)


@app.get("/api/history/{symbol}", response_model=HistoryResponse)
async def get_history(
    symbol: str,
    days: int = Query(default=15, ge=1, le=90, description="Number of days of historical data")
):
    """
    Fetches historical price data for a given symbol.
    Legacy endpoint - use /api/prices/{symbol} for new integrations.
    
    Args:
        symbol: Asset symbol (e.g., 'GC=F' for Gold)
        days: Number of days to retrieve (1-90, default 15)
    
    Returns:
        Historical price data
    """
    if not model_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    try:
        # Get historical data
        history_data = await model_manager.get_historical_data(symbol, days)
        
        return HistoryResponse(
            symbol=symbol,
            data=history_data
        )
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching history for {symbol}: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Failed to fetch historical data"
        )


@app.get("/api/predict/{symbol}", response_model=PredictionResponse)
async def predict_price(symbol: str):
    """
    Generates price prediction for the next trading day (T+1).
    
    Implements Redis caching with 12-hour TTL to prevent redundant computations.
    
    Args:
        symbol: Asset symbol (e.g., 'GC=F' for Gold)
    
    Returns:
        Predicted price with confidence interval
    """
    if not model_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    if not cache_manager:
        raise HTTPException(status_code=503, detail="Cache not available")
    
    # Generate cache key
    current_date = datetime.now().strftime("%Y-%m-%d")
    cache_key = f"predict:{symbol}:{current_date}"
    
    # Check cache
    cached_result = cache_manager.get(cache_key)
    if cached_result:
        logger.info(f"Cache hit for {symbol}")
        return PredictionResponse(**cached_result)
    
    logger.info(f"Cache miss for {symbol}, running ML inference")
    
    try:
        # Run ML prediction
        prediction_result = await model_manager.predict(symbol)
        
        # Calculate target date (T+1)
        target_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        
        # Build response
        response_data = {
            "symbol": symbol,
            "target_date": target_date,
            "predicted_close": prediction_result["predicted_close"],
            "confidence_interval": prediction_result["confidence_interval"]
        }
        
        # Cache the result (12 hours TTL)
        cache_manager.set(cache_key, response_data, ttl=43200)
        
        return PredictionResponse(**response_data)
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error predicting for {symbol}: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="ML model execution failed"
        )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    Global exception handler for graceful degradation.
    Prevents the FastAPI process from terminating on errors.
    """
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return HTTPException(
        status_code=503,
        detail="Service temporarily unavailable"
    )
