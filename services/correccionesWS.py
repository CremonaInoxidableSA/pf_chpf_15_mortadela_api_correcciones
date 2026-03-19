import asyncio
import logging

from fastapi import WebSocket, WebSocketDisconnect

from services.db import get_connection
from services.opcClient import get_ciclo_actual, get_ciclo_change_event

logger = logging.getLogger("correcciones_ws")


# ─────────────────────────────────────────────────────────────
#  WebSocket Connection Manager
# ─────────────────────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_json(self, message: dict):
        dead = []
        for conn in self.active_connections:
            try:
                await conn.send_json(message)
            except Exception:
                dead.append(conn)
        for conn in dead:
            self.disconnect(conn)


ws_correcciones = ConnectionManager()

# Último payload enviado (para enviar a nuevos suscriptores)
_ultimo_payload: dict | None = None


# ─────────────────────────────────────────────────────────────
#  Consulta a la base de datos
# ─────────────────────────────────────────────────────────────

def _consultar_correcciones(id_torre: int) -> dict | None:
    """
    Consulta la BD y arma el payload con las 26 claves:
      - hBusqueda, hGuardado       (de tabla torres)
      - hBusqueda1..12             (de correccionesniveles tipo='ChB')
      - hGuardado1..12             (de correccionesniveles tipo='ChG')
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT correccion_busqueda, correccion_guardado "
            "FROM torres WHERE id_torre = %s",
            (id_torre,),
        )
        torre = cursor.fetchone()
        if not torre:
            return None

        payload = {
            "hBusqueda": torre["correccion_busqueda"],
            "hGuardado": torre["correccion_guardado"],
        }

        # ChB → hBusqueda1..12
        cursor.execute(
            "SELECT valor FROM correccionesniveles "
            "WHERE id_torre = %s AND tipo = 'ChB' ORDER BY nivel",
            (id_torre,),
        )
        for i, row in enumerate(cursor.fetchall(), start=1):
            if i <= 12:
                payload[f"hBusqueda{i}"] = row["valor"]

        # ChG → hGuardado1..12
        cursor.execute(
            "SELECT valor FROM correccionesniveles "
            "WHERE id_torre = %s AND tipo = 'ChG' ORDER BY nivel",
            (id_torre,),
        )
        for i, row in enumerate(cursor.fetchall(), start=1):
            if i <= 12:
                payload[f"hGuardado{i}"] = row["valor"]

        # Completar claves faltantes con 0
        for i in range(1, 13):
            payload.setdefault(f"hBusqueda{i}", 0)
            payload.setdefault(f"hGuardado{i}", 0)

        return payload
    finally:
        cursor.close()
        conn.close()


# ─────────────────────────────────────────────────────────────
#  Monitor de cambios: escucha el evento y broadcast
# ─────────────────────────────────────────────────────────────

async def monitor_correcciones():
    """
    Espera a que cambie torreActual o recetaActual,
    consulta la BD y emite las correcciones por /ws/correcciones.
    """
    global _ultimo_payload
    event = get_ciclo_change_event()

    while True:
        try:
            await event.wait()
            event.clear()

            id_torre, id_receta = get_ciclo_actual()
            logger.info(
                "Cambio detectado — torre=%s, receta=%s", id_torre, id_receta
            )

            if id_torre is None:
                continue

            payload = await asyncio.to_thread(_consultar_correcciones, id_torre)

            if payload is None:
                logger.warning("Torre %s no encontrada en la BD", id_torre)
                continue

            payload["id_torre"] = id_torre
            payload["id_receta"] = id_receta

            _ultimo_payload = payload
            await ws_correcciones.broadcast_json(payload)
            logger.info("Correcciones enviadas por WS para torre %s", id_torre)

        except asyncio.CancelledError:
            logger.info("Monitor de correcciones cancelado")
            break
        except Exception:
            logger.exception("Error en monitor de correcciones")
            await asyncio.sleep(1)


# ─────────────────────────────────────────────────────────────
#  Handler del WebSocket endpoint
# ─────────────────────────────────────────────────────────────

async def ws_correcciones_endpoint(websocket: WebSocket):
    """Handler para /ws/correcciones. Envía el estado actual al conectarse."""
    global _ultimo_payload
    await ws_correcciones.connect(websocket)
    try:
        # Si no hay payload en caché, intentar armarlo con el ciclo actual
        if _ultimo_payload is None:
            id_torre, id_receta = get_ciclo_actual()
            if id_torre is not None:
                payload = await asyncio.to_thread(_consultar_correcciones, id_torre)
                if payload is not None:
                    payload["id_torre"] = id_torre
                    payload["id_receta"] = id_receta
                    _ultimo_payload = payload

        # Enviar último estado conocido al nuevo suscriptor
        if _ultimo_payload is not None:
            await websocket.send_json(_ultimo_payload)
        while True:
            await websocket.receive_text()
    except (WebSocketDisconnect, Exception):
        ws_correcciones.disconnect(websocket)
