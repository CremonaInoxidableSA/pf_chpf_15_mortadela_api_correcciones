from __future__ import annotations

from contextlib import contextmanager
from fastapi import HTTPException

from services.db import get_connection


# ─────────────────────────────────────────────────────────────
#  Helper de conexión
# ─────────────────────────────────────────────────────────────

@contextmanager
def _get_cursor():
    """Context manager que abre conexión, crea cursor y los cierra al salir."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        yield conn, cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def _row_or_404(row, detail: str):
    if row is None:
        raise HTTPException(status_code=404, detail=detail)
    return row


# ─────────────────────────────────────────────────────────────
#  Lista de recetas
# ─────────────────────────────────────────────────────────────

def listarRecetas() -> dict:
    """
    Retorna el listado completo de recetas.

    Respuesta::
        { "ListadoRecetas": [ { "id": 1, "codigoProducto": "..." } ] }
    """
    with _get_cursor() as (_, cursor):
        cursor.execute(
            "SELECT id_receta, codigo_producto, peso_producto, tipo_corte, alto_producto, largo_producto, ancho_producto, productos_fila, productos_columna FROM recetas ORDER BY id_receta"
        )
        rows = cursor.fetchall()
    return {"ListadoRecetas": rows}


# ─────────────────────────────────────────────────────────────
#  Lista de torres
# ─────────────────────────────────────────────────────────────

def listarTorres(id_receta: int) -> dict:
    """
    Retorna las torres asociadas a la receta indicada.
    Si id_receta == 0 retorna todas las torres.
    """
    with _get_cursor() as (_, cursor):
        if id_receta == 0:
            cursor.execute(
                "SELECT id_torre, nombre_torre FROM torres ORDER BY id_torre"
            )
        else:
                cursor.execute(
                    "SELECT id_torre, nombre_torre FROM torres WHERE id_receta = %s ORDER BY id_torre",
                    (id_receta,)
                )
        rows = cursor.fetchall()

    if id_receta != 0 and not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No se encontraron torres para la receta {id_receta}.",
        )
    return {"ListadoTorres": rows}

# ─────────────────────────────────────────────────────────────
#  Detalle de una torre (niveles / configuraciones)
# ─────────────────────────────────────────────────────────────

def obtenerTorre(id_torre: int) -> dict:
    """
    Retorna los datos de la torre y sus configuraciones de niveles.
    """
    with _get_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id_torre, nombre_torre, ajuste_altura, delta_niveles, altura_n1, bastidor_altura, ajuste_altura_n1 FROM torres WHERE id_torre = %s
            """,
            (id_torre,),
        )
        torre = cursor.fetchone()
        _row_or_404(torre, f"Torre {id_torre} no encontrada.")

        cursor.execute(
            """
            SELECT id_correccion, tipo, valor, nivel FROM correccionesniveles WHERE id_torre = %s ORDER BY id_correccion
            """,
            (id_torre,),
        )
        configuraciones = cursor.fetchall()

    return {"torre": torre, "configuraciones": configuraciones}

# ─────────────────────────────────────────────────────────────
#  POST: actualizar datos de una torre
# ─────────────────────────────────────────────────────────────

def tomarDatosTorre(datos: dict) -> dict:
    """
    Actualiza los campos de una torre.
    """
    id_torre = datos["id"]

    with _get_cursor() as (_, cursor):
        cursor.execute(
            "SELECT id_torre, nombre_torre FROM torres WHERE id_torre = %s",
            (id_torre,),
        )
        torre = cursor.fetchone()
        _row_or_404(torre, f"Torre {id_torre} no encontrada.")

        # CAMBIAR ACA: mapear los campos del payload a las columnas reales de `torres`.
        # Actualmente torres tiene: h_busqueda, h_guardado, niveles_torre, moldes_nivel.
        # Ajustar el dict `campos` con los nombres de columna correctos.
        campos = {
            "h_busqueda":    datos.get("hBastidor"),   # CAMBIAR ACA si no corresponde
            "h_guardado":    datos.get("hAjuste"),     # CAMBIAR ACA si no corresponde
            "niveles_torre": datos.get("hAjusteN1"),  # CAMBIAR ACA si no corresponde
            "moldes_nivel":  datos.get("DisteNivel"),  # CAMBIAR ACA si no corresponde
        }
        actualizables = {k: v for k, v in campos.items() if v not in [None, ""]}

        if actualizables:
            set_clause = ", ".join(f"{col} = %s" for col in actualizables)
            valores    = list(actualizables.values()) + [id_torre]
            cursor.execute(
                f"UPDATE torres SET {set_clause} WHERE id_torre = %s",
                valores,
            )

        # Nombre de torre (ActualizarTAG → nombre_torre)
        nuevo_nombre = datos.get("ActualizarTAG")
        if nuevo_nombre not in [None, ""]:
            cursor.execute(
                "UPDATE torres SET nombre_torre = %s WHERE id_torre = %s",
                (nuevo_nombre, id_torre),
            )

        # Leer el registro actualizado
        cursor.execute(
            """
            SELECT id_torre    AS id,
                   nombre_torre AS nombre,
                   h_busqueda,
                   h_guardado,
                   niveles_torre,
                   moldes_nivel
            FROM torres WHERE id_torre = %s
            """,
            (id_torre,),
        )
        return cursor.fetchone()


# ─────────────────────────────────────────────────────────────
#  POST: actualizar correcciones de niveles
# ─────────────────────────────────────────────────────────────

def tomarDatosNiveles(datos: dict) -> dict:
    """
    Actualiza el campo `valor` en correccionesniveles para
    cada corrección enviada (solo las no nulas/vacías).
    """
    id_torre = datos["id"]
    tipo     = datos["tipo"]

    with _get_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id_correccion AS id
            FROM correccionesniveles
            WHERE id_torre = %s AND tipo = %s
            ORDER BY id_correccion
            """,
            (id_torre, tipo),
        )
        configuraciones = cursor.fetchall()

        if not configuraciones:
            raise HTTPException(
                status_code=404,
                detail="No se encontraron configuraciones con esos datos.",
            )

        cursor.execute("SELECT id_torre FROM torres WHERE id_torre = %s", (id_torre,))
        _row_or_404(cursor.fetchone(), f"Torre {id_torre} no encontrada.")

        correcciones = {
            f"Correccion{i}": datos.get(f"Correccion{i}")
            for i in range(1, 12)
        }
        procesadas = {k: v for k, v in correcciones.items() if v not in [None, ""]}

        if not procesadas:
            return {"message": "No se procesaron correcciones válidas"}

        for i, config in enumerate(configuraciones, start=1):
            valor = correcciones.get(f"Correccion{i}")
            if valor not in [None, ""]:
                cursor.execute(
                    "UPDATE correccionesniveles SET valor = %s WHERE id_correccion = %s",
                    (valor, config["id"]),
                )

    result_ids = [c["id"] for c in configuraciones]
    return {"id": id_torre, "tipo": tipo, "ids": result_ids, **procesadas}


# ─────────────────────────────────────────────────────────────
#  POST: reset correcciones de niveles
# ─────────────────────────────────────────────────────────────

def resetDatosNiveles(datos: dict) -> dict:
    """
    Resetea a 0 las correcciones cuyo valor enviado sea exactamente 0.
    """
    id_torre = datos["id"]
    tipo     = datos["tipo"]

    with _get_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id_correccion AS id
            FROM correccionesniveles
            WHERE id_torre = %s AND tipo = %s
            ORDER BY id_correccion
            """,
            (id_torre, tipo),
        )
        configuraciones = cursor.fetchall()

        if not configuraciones:
            raise HTTPException(
                status_code=404,
                detail="No se encontraron configuraciones con esos datos.",
            )

        cursor.execute("SELECT id_torre FROM torres WHERE id_torre = %s", (id_torre,))
        _row_or_404(cursor.fetchone(), f"Torre {id_torre} no encontrada.")

        correcciones = {
            f"Correccion{i}": datos.get(f"Correccion{i}")
            for i in range(1, 12)
        }
        a_resetear = {k: v for k, v in correcciones.items() if v == 0}

        if not a_resetear:
            return {"message": "No se recibió ninguna corrección para resetear"}

        for i, config in enumerate(configuraciones, start=1):
            if f"Correccion{i}" in a_resetear:
                cursor.execute(
                    "UPDATE correccionesniveles SET valor = 0 WHERE id_correccion = %s",
                    (config["id"],),
                )

    result_ids = [c["id"] for c in configuraciones]
    return {"id": id_torre, "tipo": tipo, "ids": result_ids, **a_resetear}
