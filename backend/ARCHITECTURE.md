# Backend Architecture Documentation

## System Design Overview

The Price Tracker & Predictor backend follows a layered architecture pattern optimized for ML inference workloads.

---

## Architecture Layers

```
┌─────────────────────────────────────────────────────┐
│                   API Layer                          │
│              (FastAPI Endpoints)                     │
│  /api/health  /api/assets  /api/history  /api/predict │
└────────────────────┬────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────┐
│               Validation Layer                       │
│              (Pydantic Schemas)                      │
│  Type checking, data validation, serialization       │
└────────────────────┬────────────────────────────────┘
                     │
           ┌─────────┴─────────┐
           │                   │
┌──────────▼───────┐  ┌───────▼──────────┐
│  Cache Manager   │  │  Model Manager   │
│  (Redis/Memory)  │  │  (ML Inference)  │
└──────────┬───────┘  └───────┬──────────┘
           │                   │
           │          ┌────────▼──────────┐
           │          │ Data Fetcher      │
           │          │ (yfinance)        │
           │          └───────────────────┘
           │
┌──────────▼─────────────────────────────────────────┐
│              External Dependencies                  │
│  Redis Cache | Yahoo Finance API | TensorFlow      │
└─────────────────────────────────────────────────────┘
```

---

## Component Details

### 1. API Layer (`main.py`)

**Responsibilities:**
- Route handling and endpoint definitions
- CORS middleware configuration
- Request/response lifecycle management
- Global exception handling
- Application lifecycle (startup/shutdown)

**Key Features:**
- Async endpoint handlers
- Automatic OpenAPI documentation
- Graceful error responses
- Model loading at startup (not per-request)

**Endpoints:**
```python
GET  /api/health           # Health check
GET  /api/assets           # Asset catalog
GET  /api/history/{symbol} # Historical data
GET  /api/predict/{symbol} # ML predictions
```

---

### 2. Validation Layer (`schemas.py`)

**Responsibilities:**
- Input validation using Pydantic
- Output serialization
- Type enforcement
- API contract definition

**Schemas:**
```python
HealthResponse          # Status + model state
Asset                   # Symbol, name, category
AssetsResponse          # List of assets
HistoricalDataPoint     # Date + close price
HistoryResponse         # Symbol + data points
ConfidenceInterval      # Lower + upper bounds
PredictionResponse      # Full prediction result
```

**Benefits:**
- Automatic validation
- Clear API contracts
- Auto-generated documentation
- Type safety

---

### 3. Model Manager (`models.py`)

**Responsibilities:**
- ML model lifecycle management
- Feature engineering
- Inference execution
- Data preprocessing

**Critical Design Rules:**

1. **Global Instantiation**
   ```python
   # ✅ CORRECT - Load once at startup
   @app.on_event("startup")
   async def startup():
       global model_manager
       model_manager = ModelManager()  # Loads all models
   
   # ❌ WRONG - Never do this in endpoint
   @app.get("/predict/{symbol}")
   async def predict(symbol: str):
       model = joblib.load("model.pkl")  # NEVER!
   ```

2. **Stateless Inference**
   - No user data saved in model weights
   - Each prediction is independent
   - Thread-safe operations

3. **Memory Management**
   - Models loaded once (100MB+ each)
   - Reused across all requests
   - Prevents OOM crashes

**Feature Engineering Pipeline:**
```
Raw Data (Close prices)
    ↓
Calculate SMA_7, SMA_15
    ↓
Calculate Daily_Return_Pct
    ↓
Normalize with MinMaxScaler
    ↓
Create LSTM sequence (60 timesteps)
    ↓
Reshape for model input (1, 60, 1)
    ↓
Run inference
    ↓
Inverse transform result
```

---

### 4. Cache Manager (`cache.py`)

**Responsibilities:**
- Prediction result caching
- TTL management
- Redis connection handling
- Fallback to in-memory cache

**Caching Strategy:**

```python
# Cache key format
key = f"predict:{symbol}:{current_date}"
# Example: "predict:GC=F:2026-06-20"

# Cache workflow
1. Check cache (GET)
2. If hit → return immediately
3. If miss → run ML inference
4. Store result with 12h TTL (SETEX)
```

**Why 12-hour TTL?**
- Commodity markets operate 24/5
- Prices change throughout day
- Balance freshness vs performance
- Reduces redundant computations

**Fallback Behavior:**
- Redis unavailable → in-memory dict
- No TTL enforcement in memory mode
- Graceful degradation
- No service interruption

---

### 5. Configuration Manager (`config.py`)

**Responsibilities:**
- Environment variable loading
- Default value management
- Model-to-symbol mapping
- Path resolution

**Configuration Sources:**
1. `.env` file (highest priority)
2. Environment variables
3. Default values (fallback)

**Key Settings:**
```python
API_HOST, API_PORT         # Server binding
CORS_ORIGINS               # Frontend URLs
REDIS_HOST, REDIS_PORT     # Cache config
MODEL_PATH, DATA_PATH      # File locations
MODEL_MAPPING              # Symbol → model file
```

---

## Data Flow

### Prediction Request Flow

```
1. Client Request
   GET /api/predict/GC=F
   
2. FastAPI Validation
   - Validate symbol parameter
   - Check request format
   
3. Cache Check
   - Generate cache key: "predict:GC=F:2026-06-20"
   - Query Redis/Memory
   
4a. Cache Hit Path (Fast: ~50ms)
    - Deserialize cached result
    - Return to client
    
4b. Cache Miss Path (Slow: ~5-10s)
    - Fetch 90 days historical data (yfinance)
    - Calculate features (SMA_7, SMA_15, returns)
    - Normalize data (MinMaxScaler)
    - Create LSTM sequence (60 timesteps)
    - Run model.predict()
    - Inverse transform prediction
    - Calculate confidence interval
    - Cache result (12h TTL)
    - Return to client
```

---

## Performance Optimizations

### 1. Model Loading Strategy

**Problem:** Loading 100MB+ models on every request → OOM crash

**Solution:** Load once at startup
```python
# Global scope
model_manager = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global model_manager
    model_manager = ModelManager()  # Loads all models
    yield
    # Cleanup on shutdown
```

### 2. Caching Strategy

**Problem:** ML inference takes 5-10 seconds per request

**Solution:** Redis cache with smart TTL
- First request: 5-10s (run model)
- Subsequent requests: <100ms (cache hit)
- 99% reduction in response time for popular assets

### 3. Async Handlers

**Problem:** Blocking I/O operations slow down server

**Solution:** Async/await for I/O-bound operations
```python
async def predict_price(symbol: str):
    # Async data fetching
    history = await model_manager.get_historical_data(symbol)
    prediction = await model_manager.predict(symbol)
```

### 4. Connection Pooling

**Benefit:** Reuse Redis connections across requests
- Reduces connection overhead
- Improves throughput
- Better resource utilization

---

## Error Handling Strategy

### Error Classification

1. **Client Errors (4xx)**
   - 404: Unsupported symbol
   - 422: Invalid parameters

2. **Server Errors (5xx)**
   - 503: ML model failure
   - 503: Data fetch failure

### Graceful Degradation

```python
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}")
    return HTTPException(503, "Service temporarily unavailable")
```

**Benefits:**
- Server never crashes
- Errors logged for debugging
- Client gets structured error response
- System remains available

---

## Security Considerations

### Current Phase 3 State

✅ **Implemented:**
- CORS protection
- Input validation (Pydantic)
- Error sanitization (no stack traces to client)
- SQL injection protection (no SQL)

❌ **Not Implemented (Phase 3 scope):**
- Authentication
- Rate limiting
- Request size limits
- API keys
- HTTPS

### Recommended for Production

1. **Authentication:**
   ```python
   from fastapi.security import APIKeyHeader
   
   api_key_header = APIKeyHeader(name="X-API-Key")
   
   @app.get("/api/predict/{symbol}")
   async def predict(
       symbol: str,
       api_key: str = Depends(api_key_header)
   ):
       verify_api_key(api_key)  # Implement this
       ...
   ```

2. **Rate Limiting:**
   ```python
   from slowapi import Limiter
   
   limiter = Limiter(key_func=get_remote_address)
   
   @app.get("/api/predict/{symbol}")
   @limiter.limit("10/minute")
   async def predict(symbol: str):
       ...
   ```

3. **HTTPS:**
   - Use reverse proxy (nginx)
   - SSL/TLS certificates
   - Redirect HTTP → HTTPS

---

## Deployment Strategies

### Development

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Features:**
- Auto-reload on code changes
- Debug mode enabled
- Detailed error messages

### Production

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

**Features:**
- Multiple worker processes
- No auto-reload
- Error logging only

### Docker

```bash
docker-compose up -d
```

**Benefits:**
- Isolated environment
- Redis included
- Easy scaling
- Consistent deployments

---

## Monitoring & Logging

### Logging Strategy

```python
logger.info("Model loaded successfully")      # Info
logger.warning("Redis unavailable")           # Warning
logger.error("Prediction failed", exc_info=True)  # Error
```

**Log Levels:**
- INFO: Normal operations
- WARNING: Degraded functionality
- ERROR: Operation failures

### Health Checks

```python
GET /api/health
{
  "status": "online",
  "ml_model_loaded": true
}
```

**Use Cases:**
- Load balancer health probes
- Monitoring systems
- Readiness checks

---

## Testing Strategy

### Unit Tests (Future)
```python
def test_feature_calculation():
    df = create_test_dataframe()
    result = calculate_features(df)
    assert 'SMA_7' in result.columns
```

### Integration Tests
```python
# test_api.py
def test_prediction_endpoint():
    response = requests.get("http://localhost:8000/api/predict/GC=F")
    assert response.status_code == 200
    assert 'predicted_close' in response.json()
```

### Load Tests (Future)
```bash
locust -f load_test.py --host=http://localhost:8000
```

---

## Scalability Considerations

### Horizontal Scaling

**Current:**
- Single instance
- Shared Redis cache

**Future:**
- Multiple backend instances
- Load balancer (nginx/HAProxy)
- Shared Redis cluster
- Session affinity not required (stateless)

### Vertical Scaling

**Memory:**
- Each model: ~100MB
- 5 models: ~500MB
- Python overhead: ~200MB
- Total: ~1GB RAM minimum

**CPU:**
- Inference: CPU-bound
- More cores = better throughput
- GPU acceleration possible (future)

---

## Future Enhancements

### Phase 4+

1. **WebSocket Support**
   - Real-time price updates
   - Live predictions
   - Streaming data

2. **Batch Predictions**
   - Predict multiple symbols at once
   - Async processing
   - Job queue (Celery/RQ)

3. **Model Versioning**
   - A/B testing
   - Gradual rollouts
   - Rollback capability

4. **Advanced Caching**
   - Historical data caching
   - Partial result caching
   - Cache warming

5. **Authentication & Authorization**
   - User accounts
   - API keys
   - Rate limits per user
   - Usage analytics

---

## Troubleshooting Guide

### Issue: High Memory Usage

**Cause:** Models loaded multiple times

**Solution:** Verify global instantiation
```python
# Check startup logs
INFO - Model manager initialized successfully
INFO - Loaded model for GC=F: gold_lstm.h5
```

### Issue: Slow Predictions

**Cause:** Cache miss or cold start

**Solutions:**
1. Verify Redis connection
2. Check cache hit rate in logs
3. Implement cache warming
4. Use model preloading

### Issue: Inconsistent Results

**Cause:** Non-deterministic model or data variation

**Solutions:**
1. Set random seeds
2. Verify data source
3. Check feature engineering
4. Review normalization

---

## Performance Benchmarks

| Operation | Target | Typical | Max Acceptable |
|-----------|--------|---------|----------------|
| Model Loading | N/A | 5s | 10s |
| Health Check | <50ms | 10ms | 100ms |
| Get Assets | <100ms | 20ms | 200ms |
| Get History | <500ms | 200ms | 1s |
| Prediction (miss) | <500ms | 8s | 15s |
| Prediction (hit) | <100ms | 50ms | 200ms |

---

## Conclusion

The backend architecture prioritizes:
1. **Performance:** Caching and async operations
2. **Reliability:** Graceful degradation and error handling
3. **Maintainability:** Clear separation of concerns
4. **Scalability:** Stateless design and horizontal scaling

The system is production-ready for Phase 3 scope, with clear paths for Phase 4 enhancements.
