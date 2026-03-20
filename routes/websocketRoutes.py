from fastapi import APIRouter, WebSocket

from services.correccionesWS import ws_correcciones_endpoint

RouterWebSocket = APIRouter(tags=["WebSocket"])


@RouterWebSocket.websocket("/ws/correcciones")
async def websocket_correcciones(ws: WebSocket):
    await ws_correcciones_endpoint(ws)
