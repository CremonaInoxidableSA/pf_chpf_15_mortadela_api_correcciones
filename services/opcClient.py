import asyncio
import json
import logging
import os

import websockets
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("opc_client")

OPC_WS_URL1 = os.getenv("OPC_WS_URL1")

# Cache en memoria con los últimos valores recibidos del WS, indexados por tag
_datos_opc: dict[str, dict] = {}
_lock = asyncio.Lock()

# Estado del ciclo actual (torre y receta)
_torre_actual: int | None = None
_receta_actual: int | None = None
_ciclo_change_event = asyncio.Event()


# ─────────────────────────────────────────────────────────────
#  API pública para consultar datos desde otros módulos
# ─────────────────────────────────────────────────────────────

async def obtener_datos_correcciones() -> dict[str, dict]:
    """Retorna solo los datos cuyo tag contiene 'correcciones' (case-insensitive)."""
    async with _lock:
        return {
            tag: payload
            for tag, payload in _datos_opc.items()
            if "correcciones" in tag.lower()
        }


async def obtener_todos_los_datos() -> dict[str, dict]:
    """Retorna todos los datos OPC recibidos."""
    async with _lock:
        return dict(_datos_opc)


def get_ciclo_actual() -> tuple[int | None, int | None]:
    """Retorna (torre_actual, receta_actual)."""
    return _torre_actual, _receta_actual


def get_ciclo_change_event() -> asyncio.Event:
    """Retorna el evento que se dispara al cambiar torre o receta."""
    return _ciclo_change_event


# ─────────────────────────────────────────────────────────────
#  Procesamiento interno
# ─────────────────────────────────────────────────────────────

async def _procesar_mensaje(data: dict):
    """
    Almacena el último valor recibido para cada tag.
    Detecta cambios en torreActual / recetaActual y dispara el evento.
    """
    global _torre_actual, _receta_actual

    tag = data.get("tag")
    if not tag:
        return

    value = data.get("value")

    async with _lock:
        _datos_opc[tag] = data

    # Detectar cambios en ciclo actual
    changed = False
    if tag == "torreActual" and value != _torre_actual:
        _torre_actual = value
        changed = True
        logger.info("Torre actual cambió: %s", value)
    elif tag == "recetaActual" and value != _receta_actual:
        _receta_actual = value
        changed = True
        logger.info("Receta actual cambió: %s", value)

    if changed:
        _ciclo_change_event.set()

    # Loguear tags de correcciones
    if "correcciones" in tag.lower():
        logger.info("OPC corrección | %s = %s", tag, value)


# ─────────────────────────────────────────────────────────────
#  WebSocket listener con reconexión automática
# ─────────────────────────────────────────────────────────────

async def opc_listener():
    """Cliente WebSocket que escucha la API OPC y almacena datos en memoria."""
    while True:
        try:
            logger.info("Conectando a OPC WS: %s …", OPC_WS_URL1)
            async with websockets.connect(OPC_WS_URL1) as ws:
                logger.info("Conectado a API OPC en %s", OPC_WS_URL1)
                async for message in ws:
                    try:
                        data = json.loads(message)
                        await _procesar_mensaje(data)
                    except json.JSONDecodeError:
                        logger.warning("Mensaje no JSON recibido: %s", message[:120])
        except asyncio.CancelledError:
            logger.info("OPC listener cancelado")
            break
        except (websockets.ConnectionClosed, ConnectionRefusedError, OSError) as e:
            logger.warning("Desconectado de OPC: %s — reintentando en 3 s…", e)
            await asyncio.sleep(3)
        except Exception:
            logger.exception("Error inesperado en OPC listener")
            await asyncio.sleep(3)
