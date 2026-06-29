"""Punto de entrada de la API FastAPI."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import (
    auth,
    console,
    health,
    me,
    networks,
    organizations,
    projects,
    providers,
    roles,
    sshkeys,
    users,
    vms,
)
from app.core.config import settings
from app.initialization import init_db
from app.services.inventory import poller_loop

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Reintentos: la DB puede tardar en aceptar conexiones tras el healthcheck.
    for attempt in range(1, 11):
        try:
            await init_db()
            break
        except Exception as e:  # noqa: BLE001
            logger.warning("init_db intento %s falló: %s", attempt, e)
            await asyncio.sleep(2)
    else:
        logger.error("No se pudo inicializar la DB tras varios intentos.")

    poller_task = asyncio.create_task(poller_loop())
    logger.info("Aplicación lista.")
    try:
        yield
    finally:
        poller_task.cancel()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(me.router, prefix=settings.API_V1_PREFIX)
app.include_router(organizations.router, prefix=settings.API_V1_PREFIX)
app.include_router(projects.router, prefix=settings.API_V1_PREFIX)
app.include_router(users.router, prefix=settings.API_V1_PREFIX)
app.include_router(roles.roles_router, prefix=settings.API_V1_PREFIX)
app.include_router(roles.assignments_router, prefix=settings.API_V1_PREFIX)
app.include_router(networks.router, prefix=settings.API_V1_PREFIX)
app.include_router(sshkeys.router, prefix=settings.API_V1_PREFIX)
app.include_router(vms.router, prefix=settings.API_V1_PREFIX)
app.include_router(console.router, prefix=settings.API_V1_PREFIX)
app.include_router(providers.router, prefix=settings.API_V1_PREFIX)


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": settings.APP_NAME, "docs": "/docs"}
