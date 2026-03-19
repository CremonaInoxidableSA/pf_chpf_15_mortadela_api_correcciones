from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from services.configService import (
    listarRecetas,
    listarTorres,
    obtenerTorre,
    tomarDatosTorre,
    tomarDatosNiveles,
    resetDatosNiveles,
)
from services.opcClient import obtener_datos_correcciones

RouterConfiguraciones = APIRouter(
    prefix="/configuraciones",
    tags=["Configuraciones"],
)

class POSTDatosTorre(BaseModel):
    id_torre:            int
    correccion_busqueda:     Optional[int] = None
    correccion_guardado:     Optional[int] = None
    actualizar_tag: Optional[str] = None

class POSTDatosNiveles(BaseModel):
    id_torre:      int
    tipo:          str
    correccion1:   Optional[int] = None
    correccion2:   Optional[int] = None
    correccion3:   Optional[int] = None
    correccion4:   Optional[int] = None
    correccion5:   Optional[int] = None
    correccion6:   Optional[int] = None
    correccion7:   Optional[int] = None
    correccion8:   Optional[int] = None
    correccion9:   Optional[int] = None
    correccion10:  Optional[int] = None
    correccion11:  Optional[int] = None
    correccion12:  Optional[int] = None


# ─────────────────────────────────────────────────────────────
#  GET  /configuraciones/datos-opc-correcciones
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.get("/datos-opc-correcciones", summary="Datos de correcciones en tiempo real (OPC)")
async def get_datos_opc_correcciones():
    """
    Retorna los últimos valores de correcciones recibidos
    desde la API OPC vía WebSocket.
    """
    datos = await obtener_datos_correcciones()
    return {"correcciones": datos}


# ─────────────────────────────────────────────────────────────
#  GET  /configuraciones/lista-recetas
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.get("/lista-recetas", summary="Listado de recetas disponibles")
def get_lista_recetas():
    """
    Retorna todas las recetas registradas en la base de datos.

    **Respuesta:**
    ```json
    { "ListadoRecetas": [ { "id": 1, "codigoProducto": "RECETA_MORTADELA_001" } ] }
    ```
    """
    try:
        return listarRecetas()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────
#  GET  /configuraciones/lista-torres
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.get("/lista-torres", summary="Listado de torres por receta")
def get_lista_torres(
    id_receta: int = Query(0, description="ID de la receta (0 = todas)"),
):
    """
    Retorna las torres asociadas a la receta indicada.

    **Respuesta:**
    ```json
    { "ListadoTorres": [ { "id": "TORRE_001" } ] }
    ```
    """
    try:
        return listarTorres(id_receta)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────
#  GET  /configuraciones/niveles-torre
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.get("/niveles-torre", summary="Datos y niveles de una torre")
def get_niveles_torre(
    id_torre: int = Query(..., description="ID de la torre"),
):
    """
    Retorna los datos de la torre y todas sus configuraciones de niveles.

    **Respuesta:**
    ```json
    {
        "torre": { "id": "TORRE_001", "correccion_busqueda": 1800, "correccion_guardado": 350, ... },
      "configuraciones": [ { "id": 1, "tipo": "HN", "valor": 350 } ]
    }
    ```
    """
    try:
        return obtenerTorre(id_torre)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ─────────────────────────────────────────────────────────────
#  POST /configuraciones/tomar-datos-torre
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.post("/tomar-datos-torre", summary="Actualiza los datos de una torre")
async def post_tomar_datos_torre(payload: POSTDatosTorre):
    """
    Actualiza los campos de una torre en la base de datos.
    Si se envía `ActualizarTAG`, también renombra el id en tablas relacionadas.
    """
    try:
        resultado = tomarDatosTorre(payload.model_dump())
        return JSONResponse(
            status_code=200,
            content={"mensaje": "Torre actualizada correctamente.", "torre": resultado},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────
#  POST /configuraciones/tomar-datos-niveles
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.post("/tomar-datos-niveles", summary="Actualiza correcciones de niveles")
async def post_tomar_datos_niveles(payload: POSTDatosNiveles):
    """
    Actualiza el valor de las correcciones en `torreconfiguraciones`.
    Solo se persisten los campos con valor distinto de `null`.
    """
    try:
        resultado = tomarDatosNiveles(payload.model_dump())
        return JSONResponse(status_code=200, content=resultado)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────
#  POST /configuraciones/reset-datos-niveles
# ─────────────────────────────────────────────────────────────

@RouterConfiguraciones.post("/reset-datos-niveles", summary="Resetea correcciones de niveles a 0")
async def post_reset_datos_niveles(payload: POSTDatosNiveles):
    """
    Resetea a `0` las correcciones cuyo valor enviado sea exactamente `0`.
    """
    try:
        resultado = resetDatosNiveles(payload.model_dump())
        return JSONResponse(status_code=200, content=resultado)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
