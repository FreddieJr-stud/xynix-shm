"""API Routers"""

from .sensors import router as sensors_router
from .zones import router as zones_router
from .alerts import router as alerts_router
from .dashboard import router as dashboard_router

__all__ = [
    "sensors_router",
    "zones_router",
    "alerts_router",
    "dashboard_router",
]
