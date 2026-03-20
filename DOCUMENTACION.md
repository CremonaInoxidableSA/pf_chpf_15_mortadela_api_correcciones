# Documentación — API Mortadela CORRECCIONES

Documento de referencia que describe la estructura del proyecto, cada archivo y sus funcionalidades.

---

## Estructura del proyecto

```
main.py                              ← Punto de entrada de la aplicación
requirements.txt                     ← Dependencias del proyecto
readme.md                            ← Instrucciones de instalación y ejecución
DOCUMENTACION.md                     ← Este archivo

core/
  config.py                          ← Configuración centralizada (metadatos, CORS)
  lifespan.py                        ← Ciclo de vida de la app (tareas en segundo plano)

routes/
  rootRoutes.py                      ← Endpoint raíz (info general de la API)
  configuracionesHTTP.py             ← Endpoints HTTP de configuraciones
  websocketRoutes.py                 ← Endpoint WebSocket de correcciones en tiempo real

services/
  db.py                              ← Conexión a la base de datos MySQL
  configService.py                   ← Lógica de negocio (recetas, torres, niveles)
  opcClient.py                       ← Cliente WebSocket hacia la API OPC
  correccionesWS.py                  ← WebSocket server de correcciones hacia el frontend
```

---

## Archivos — Detalle

### `main.py`
Punto de entrada. Crea la instancia de FastAPI, registra el middleware CORS y monta los routers.

### `core/config.py`
Centraliza la configuración de la aplicación:
- **APP_TITLE / APP_VERSION / APP_DESCRIPTION** — Metadatos expuestos en Swagger.
- **CORS_ORIGINS** — Lista de orígenes permitidos para peticiones cross-origin.

### `core/lifespan.py`
Define el context manager `lifespan` que se ejecuta al iniciar/cerrar la app:
- Lanza `opc_listener()` — conexión persistente contra la API OPC.
- Lanza `monitor_correcciones()` — observa cambios de torre/receta y emite datos por WebSocket.
- Al cerrar la app, cancela ambas tareas de forma ordenada.

---

### `routes/rootRoutes.py`
| Método | Ruta | Descripción |
|--------|------|-------------|
| GET    | `/`  | Retorna nombre, versión y enlace a la documentación Swagger. |

### `routes/configuracionesHTTP.py`
Contiene los modelos Pydantic (`POSTDatosTorre`, `POSTDatosNiveles`) y los siguientes endpoints:

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET    | `/configuraciones/datos-opc-correcciones` | Datos de correcciones en tiempo real desde OPC. |
| GET    | `/configuraciones/lista-recetas`           | Listado de recetas registradas en la BD. |
| GET    | `/configuraciones/lista-torres`            | Torres asociadas a una receta (o todas si `id_receta=0`). |
| GET    | `/configuraciones/niveles-torre`           | Detalle de torre con sus configuraciones de niveles. |
| POST   | `/configuraciones/tomar-datos-torre`       | Actualiza campos de una torre (correcciones, nombre). |
| POST   | `/configuraciones/tomar-datos-niveles`     | Actualiza valores de correcciones por nivel. |
| POST   | `/configuraciones/reset-datos-niveles`     | Resetea a 0 las correcciones indicadas. |

### `routes/websocketRoutes.py`
| Protocolo | Ruta | Descripción |
|-----------|------|-------------|
| WS        | `/ws/correcciones` | WebSocket que emite correcciones en tiempo real al frontend. |

---

### `services/db.py`
Provee la función `get_connection()` que crea una conexión a MySQL usando variables de entorno (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`).

### `services/configService.py`
Lógica de acceso a datos. Funciones expuestas:

| Función | Descripción |
|---------|-------------|
| `listarRecetas()` | Retorna todas las recetas de la tabla `recetas`. |
| `listarTorres(id_receta)` | Retorna torres filtradas por receta (o todas si `id_receta=0`). |
| `obtenerTorre(id_torre)` | Retorna datos de una torre y sus configuraciones de niveles. |
| `tomarDatosTorre(datos)` | Actualiza campos de una torre en la BD. |
| `tomarDatosNiveles(datos)` | Actualiza valores de correcciones por nivel. |
| `resetDatosNiveles(datos)` | Resetea a 0 las correcciones cuyo valor enviado sea 0. |

### `services/opcClient.py`
Cliente WebSocket que se conecta a la API OPC y almacena datos en memoria.

| Función / Componente | Descripción |
|----------------------|-------------|
| `opc_listener()` | Loop de conexión con reconexión automática. Escucha mensajes y los procesa. |
| `obtener_datos_correcciones()` | Retorna datos OPC cuyo tag contiene "correcciones". |
| `obtener_todos_los_datos()` | Retorna todos los datos OPC almacenados. |
| `get_ciclo_actual()` | Retorna `(torre_actual, receta_actual)`. |
| `get_ciclo_change_event()` | Retorna el `asyncio.Event` que se dispara al cambiar torre/receta. |

### `services/correccionesWS.py`
WebSocket server que emite correcciones al frontend cuando detecta cambios.

| Función / Componente | Descripción |
|----------------------|-------------|
| `ConnectionManager` | Clase que gestiona conexiones WebSocket activas y broadcast. |
| `monitor_correcciones()` | Escucha cambios de ciclo, consulta la BD y emite el payload por WS. |
| `ws_correcciones_endpoint(ws)` | Handler del endpoint; envía el último estado al conectarse. |

---

## Variables de entorno requeridas

| Variable | Ejemplo | Uso |
|----------|---------|-----|
| `FRONTEND_IP` | `192.168.20.150` | IP del frontend (para CORS). |
| `DB_HOST` | `localhost` | Host de la base de datos MySQL. |
| `DB_PORT` | `3306` | Puerto de la base de datos. |
| `DB_USER` | `root` | Usuario de la base de datos. |
| `DB_PASSWORD` | `****` | Contraseña de la base de datos. |
| `DB_NAME` | `mortadela` | Nombre de la base de datos. |
| `OPC_WS_URL1` | `ws://192.168.1.10:8080` | URL del WebSocket de la API OPC. |
