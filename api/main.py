"""
FastAPI Main Application

Smart City Structural Health Monitoring Platform REST API.
"""

import os
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .dependencies import init_db_pool, close_db_pool, check_database_health
from .routers import sensors_router, zones_router, alerts_router, dashboard_router
from .schemas.responses import HealthCheck

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting API server...")
    await init_db_pool()
    yield
    # Shutdown
    logger.info("Shutting down API server...")
    await close_db_pool()


# Create FastAPI application
app = FastAPI(
    title="Smart City SHM Platform API",
    description="""
    REST API for the Smart City Structural Health Monitoring Platform.

    This API provides access to:
    - **Sensors**: IoT devices monitoring structural health
    - **Readings**: Time-series sensor data with health metrics
    - **Zones**: Geographic zones with aggregated health data
    - **Alerts**: System-generated alerts for threshold breaches
    - **Dashboard**: Summary statistics and visualizations

    ## Data Sources
    - Sensor readings are ingested from MQTT via Kafka
    - Data is stored in TimescaleDB for efficient time-series queries
    - Continuous aggregates provide fast access to hourly/daily summaries
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include routers
app.include_router(sensors_router, prefix="/api/v1")
app.include_router(zones_router, prefix="/api/v1")
app.include_router(alerts_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")


@app.get("/health", response_model=HealthCheck, tags=["health"])
async def health_check():
    """
    Health check endpoint.

    Returns the status of the API and its dependencies.
    """
    db_healthy = await check_database_health()

    return HealthCheck(
        status="healthy" if db_healthy else "degraded",
        version="1.0.0",
        database="connected" if db_healthy else "disconnected",
        timestamp=datetime.utcnow(),
    )


@app.get("/", tags=["root"])
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "name": "Smart City SHM Platform API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


def main():
    """Run the API server."""
    import uvicorn

    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    debug = os.getenv("API_DEBUG", "false").lower() == "true"

    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=debug,
        log_level="info",
    )


if __name__ == "__main__":
    main()
