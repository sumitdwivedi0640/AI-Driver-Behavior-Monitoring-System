from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import websocket as api_websocket
from app.api import routes as api_routes
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.db.database import init_db
    init_db()
    yield


# ✅ CREATE APP FIRST
app = FastAPI(
    title="Driver Behavior Monitoring System",
    version="0.1.0",
    lifespan=lifespan
)

# ✅ Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.WEBSOCKET_ACCEPT_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ Include routers ONLY HERE
app.include_router(api_routes.router)
app.include_router(api_websocket.router)


@app.get("/")
def root():
    return {"message": "Backend Running 🚀"}
