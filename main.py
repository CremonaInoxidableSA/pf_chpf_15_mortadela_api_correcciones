import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

import os

from dotenv import load_dotenv

from routes.configuracionesHTTP import RouterConfiguraciones
from services.opcClient import opc_listener
from services.correccionesWS import monitor_correcciones, ws_correcciones_endpoint

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    opc_task = asyncio.create_task(opc_listener())
    monitor_task = asyncio.create_task(monitor_correcciones())
    try:
        yield
    finally:
        for task in (opc_task, monitor_task):
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="API Mortadela CORRECCIONES",
    version="1.0.0",
    description="API para gestión de recetas, torres y configuraciones.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://{os.getenv('FRONTEND_IP')}:3000",
        "http://localhost:3000",
        "http://192.168.20.150:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(RouterConfiguraciones)


@app.websocket("/ws/correcciones")
async def websocket_correcciones(ws: WebSocket):
    await ws_correcciones_endpoint(ws)


@app.get("/", tags=["Root"])
def read_root():
    return {
        "api": "API Mortadela CORRECCIONES",
        "version": "1.0.0",
        "docs": "/docs",
    }