from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.automation.scheduler_jobs import start_scheduler, stop_scheduler
from app.core.config import ist_now, settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.base import Base
from app.database.seed import seed_initial_metadata
from app.database.session import SessionLocal, engine, ensure_postgis_if_postgres
from app.devices.mqtt_gateway import mqtt_gateway

configure_logging(settings.LOG_LEVEL)
logger = get_logger("main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_postgis_if_postgres(db)
        seed_initial_metadata(db)
    finally:
        db.close()

    mqtt_gateway.start()
    start_scheduler()
    logger.info("NEERTRIX backend started (timezone=%s).", settings.TIMEZONE)
    try:
        yield
    finally:
        stop_scheduler()
        mqtt_gateway.stop()
        logger.info("NEERTRIX backend stopped.")


app = FastAPI(
    title="NEERTRIX API",
    description="Intelligent Water Distribution, Automation & Network Control Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "neertrix-backend",
        "timezone": settings.TIMEZONE,
        "server_time_ist": ist_now().isoformat(),
        "mqtt_connected": mqtt_gateway.is_connected,
    }
