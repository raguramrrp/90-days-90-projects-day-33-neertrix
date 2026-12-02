from fastapi import APIRouter

from app.api.endpoints import (
    admin,
    analytics,
    assets,
    auth,
    commands,
    complaints,
    devices,
    geography,
    households,
    intelligence,
    rerouting,
    schedules,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(geography.router)
api_router.include_router(assets.router)
api_router.include_router(devices.router)
api_router.include_router(commands.router)
api_router.include_router(rerouting.router)
api_router.include_router(schedules.router)
api_router.include_router(households.router)
api_router.include_router(complaints.router)
api_router.include_router(intelligence.router)
api_router.include_router(analytics.router)
api_router.include_router(admin.router)
