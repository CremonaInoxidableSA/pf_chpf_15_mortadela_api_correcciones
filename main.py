from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import os

from dotenv import load_dotenv

from routes.configuracionesHTTP import RouterConfiguraciones

load_dotenv()

app = FastAPI(
    title="API Mortadela CORRECCIONES",
    version="1.0.0",
    description="API para gestión de recetas, torres y configuraciones.",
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

# ─────────────────────────────────────────────────────────────
#  Routers
# ─────────────────────────────────────────────────────────────
app.include_router(RouterConfiguraciones)


# ─────────────────────────────────────────────────────────────
#  Health-check
# ─────────────────────────────────────────────────────────────
@app.get("/", tags=["Root"])
def read_root():
    return {
        "api": "API Mortadela CORRECCIONES",
        "version": "1.0.0",
        "docs": "/docs",
    }