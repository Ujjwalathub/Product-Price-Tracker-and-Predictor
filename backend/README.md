# Price Tracker & Predictor - Backend API

Phase 3 - RESTful API Development

## Overview

FastAPI-based backend service that provides:
- Historical commodity price data
- ML-powered T+1 price predictions
- Redis caching for performance optimization
- Auto-generated API documentation

## Architecture

```
backend/
├── main.py           # FastAPI application & endpoints
├── models.py         # ML model management & inference
├── schemas.py        # Pydantic request/response schemas
├── cache.py          # Redis caching layer
├── config.py         # Configuration management
├── run.py            # Uvicorn server startup
└── requirements.txt  # Python dependencies
```

## Installation

### 1. Create Virtual Environment

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
copy .env.example .env
# Edit .env with your settings
```

### 4. (Optional) Install Redis

Redis is optional but recommended for production. The system falls back to in-memory caching.

**Windows:**
- Download from: https://github.com/microsoftarchive/redis/releases
- Or use WSL: `sudo apt-get install redis-server`

**Start Redis:**
```bash
redis-server
```

## Running the Server

### Development Mode (with auto-reload)

```bash
python run.py
```

Or using uvicorn directly:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Production Mode

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Endpoints

### Health Check
```
GET /api/health
```

### Get Supported Assets
```
GET /api/assets
```

### Get Historical Data
```
GET /api/history/{symbol}?days=15
```

Parameters:
- `symbol`: Asset symbol (e.g., "GC=F" for Gold)
- `days`: Number of days (1-90, default 15)

### Get Price Prediction
```
GET /api/predict/{symbol}
```

Parameters:
- `symbol`: Asset symbol (e.g., "GC=F" for Gold)

## Interactive API Documentation

Once the server is running, visit:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## Supported Assets

| Symbol | Name | Category |
|--------|------|----------|
| GC=F | Gold | Metals |
| SI=F | Silver | Metals |
| CL=F | Crude Oil | Energy |
| NG=F | Natural Gas | Energy |
| RB=F | Gasoline | Energy |

## Performance Features

### Redis Caching
- Cache TTL: 12 hours
- Prevents redundant ML computations
- Falls back to in-memory cache if Redis unavailable

### Model Loading
- Models loaded once at startup
- Global memory management
- Stateless inference operations

### Response Times
- Target: <500ms for predictions (with cache miss)
- Typical: <50ms for predictions (with cache hit)

## Error Handling

The API implements graceful degradation:
- `503 Service Unavailable` for ML failures
- `404 Not Found` for unsupported symbols
- `422 Validation Error` for invalid parameters

## CORS Configuration

Default allowed origins:
- http://localhost:3000 (React)
- http://localhost:5173 (Vite)

Configure via `CORS_ORIGINS` in `.env`

## Security Notes

⚠️ **Phase 3 does not include authentication**

For production deployment:
1. Add API key authentication
2. Implement rate limiting
3. Enable HTTPS
4. Restrict CORS origins
5. Add request validation middleware

## Troubleshooting

### Models Not Loading
- Check `MODEL_PATH` in `.env`
- Verify `.h5` files exist in `ml_pipeline/models/`
- Check TensorFlow installation

### Redis Connection Failed
- Set `REDIS_ENABLED=False` in `.env` to use in-memory cache
- Verify Redis is running: `redis-cli ping`

### CORS Errors
- Add your frontend URL to `CORS_ORIGINS`
- Clear browser cache

## Development

### Running Tests
```bash
pytest tests/
```

### Code Formatting
```bash
black .
isort .
```

### Type Checking
```bash
mypy .
```

## Next Steps (Phase 4)

- Frontend integration
- WebSocket support for real-time updates
- Historical data caching
- Model retraining pipeline
- User authentication
