# GlobeGuide AI — FASE 3: Backend FastAPI

> Estado: **completada y verificada** contra la base de datos y la API reales.
> Fecha: 2026-12-08

---

## 1. Objetivo de la fase

Montar el esqueleto del backend FastAPI: aplicación, configuración, logging,
CORS, manejo de errores, estructura de routers y un endpoint de salud que
comprueba **realmente** cada dependencia del sistema.

---

## 2. Archivos creados

| Archivo | Responsabilidad |
|---------|-----------------|
| `backend/app/main.py` | Aplicación FastAPI, lifespan, CORS, middlewares, routers |
| `backend/app/core/config.py` | `Settings` con pydantic-settings (leído de `.env`) |
| `backend/app/core/logging.py` | Logging estructurado en stdout |
| `backend/app/core/exceptions.py` | Excepciones de dominio + manejadores HTTP |
| `backend/app/core/security.py` | Validación de archivos (extensión, tamaño, firma) |
| `backend/app/api/router.py` | Router raíz que agrupa los módulos de rutas |
| `backend/app/api/deps.py` | Dependencias compartidas (paginación) |
| `backend/app/api/routes/health.py` | `GET /api/health` con comprobaciones reales |
| `backend/app/database/session.py` | Engine SQLAlchemy con pool para Neon |
| `backend/app/database/init_db.py` | Activación de pgvector + creación de tablas |
| `backend/tests/test_health.py` | 7 pruebas del endpoint de salud |
| `backend/tests/conftest.py` | Fixtures de pytest |
| `backend/pytest.ini` | Configuración de pytest |
| `backend/scripts/apply_schema.py` | Aplica `database/schema.sql` (no hay `psql` en Windows) |

Frontend actualizado para consumir el health check:
`frontend/src/services/healthService.ts`, `frontend/src/hooks/useHealth.ts`,
`frontend/src/pages/Health.tsx`, `frontend/src/router/AppRouter.tsx`.

---

## 3. Decisiones de diseño

### 3.1 `lifespan` en lugar de `@app.on_event`

`@app.on_event("startup")` está deprecado en FastAPI. El `lifespan` es el
mismo mecanismo pero con contexto asíncrono, lo que permite cerrar recursos
al apagar. Además hace que **el esquema de la base se cree solo**: un
despliegue en frío en Render no necesita pasos manuales.

Si la base de datos falla, el servidor **arranca igual** y `/api/health`
lo reporta como `degraded`. Un backend caído del todo no puede avisar de
que está caído.

### 3.2 CORS con lista explícita, nunca comodín

El backend envía credenciales (`Authorization: Bearer`). Con
`allow_origins=["*"]` y `allow_credentials=True` el navegador **rechaza**
la combinación, y con un origen comodín cualquier sitio podría leer las
respuestas de la API con el token del usuario. La lista de orígenes sale de
`CORS_ORIGINS` y se ajusta al desplegar.

### 3.3 `/api/health` con comprobaciones reales, no simuladas

Cada campo refleja una comprobación efectiva:

| Campo | Qué comprueba |
|-------|---------------|
| `database` | `SELECT 1` real contra Neon |
| `pgvector` | La extensión está instalada (`pg_extension`) |
| `vector_store` | Requiere `database` **y** `pgvector` |
| `llm` | Llamada real al modelo configurado |
| `llm_detail` | Detalle del resultado: `"ok"`, `"falta GOOGLE_API_KEY"` o el error |

La comprobación del LLM se **cachea 5 minutos** (`_LLM_CACHE_TTL_SECONDS`):
sin cache, cada sonda de plataforma gastaría cuota de la API gratuita.

`status` es `"ok"` solo si la base de datos y el vector store funcionan. La
caída del proveedor de IA no degrada el estado global porque no impide
servir el resto de la API.

### 3.4 Alias `/health` en la raíz

Render y otras plataformas de PaaS sondean rutas concretas para decidir si
el servicio está vivo. `/health` devuelve **503** cuando el estado es
`degraded` y **200** cuando es `ok`, de modo que una plataforma no dé por
sano un servicio con la base de datos caída.

### 3.5 Validación de archivos en dos capas

`core/security.py` comprueba extensión, tamaño y **firma binaria**. Un PDF
debe empezar por `%PDF`; un TXT debe decodificar en UTF-8 y no contener
bytes nulos (que delatan un binario renombrado). El `sha256` del contenido
sirve además para detectar documentos duplicados.

---

## 4. Endpoints implementados

Todos verificados con peticiones reales:

| Método | Ruta | Respuesta | Estado |
|--------|------|-----------|--------|
| GET | `/` | `{app, version, docs, api}` | 200 |
| GET | `/api/health` | Estado de base de datos, pgvector, vector store y LLM | 200 |
| GET | `/health` | Alias del health check (200 / 503) | 200 |
| GET | `/docs` | Swagger UI interactivo | 200 |
| GET | `/openapi.json` | Esquema OpenAPI | 200 |

Rutas registradas en OpenAPI: `/api/health`, `/`, `/health`.

---

## 5. Evidencias de verificación

### 5.1 Suite de pruebas — 7/7

```
tests/test_health.py::test_raiz_devuelve_informacion_del_servicio PASSED
tests/test_health.py::test_health_devuelve_200_y_campos_esperados PASSED
tests/test_health.py::test_health_consulta_la_base_de_datos_real PASSED
tests/test_health.py::test_pgvector_esta_instalado PASSED
tests/test_health.py::test_alias_health_en_la_raiz PASSED
tests/test_health.py::test_openapi_documenta_el_endpoint_de_salud PASSED
tests/test_health.py::test_ruta_inexistente_devuelve_404 PASSED

7 passed in 27.57s
```

### 5.2 Servidor real (uvicorn en :8000)

```
GET /            -> 200 {"app":"GlobeGuide AI","version":"0.1.0","docs":"/docs","api":"/api"}

GET /api/health  -> 200 {
  "status": "ok", "database": true, "vector_store": true, "llm": true,
  "llm_detail": "ok", "llm_model": "gemini-3.5-flash-lite",
  "embedding_model": "gemini-embedding-2", "pgvector": true,
  "version": "0.1.0", "app": "GlobeGuide AI"
}

GET /health      -> 200 (alias)
GET /api/ruta-que-no-existe -> 404
GET /docs        -> 200, 1012 bytes, Swagger UI
```

### 5.3 CORS

| Escenario | Resultado |
|-----------|-----------|
| Preflight con `Origin: http://localhost:5173` | 200, `allow-origin: http://localhost:5173`, `allow-credentials: true`, métodos `GET, POST, PUT, PATCH, DELETE, OPTIONS`, cabeceras `Accept, Accept-Language, Authorization, Content-Language, Content-Type, X-Requested-With` |
| Preflight con `Origin: https://atacante-malicioso.example` | **400**, sin `allow-origin` → origen ajeno rechazado |
| GET con `Origin: http://localhost:5173` | 200 con `allow-origin` y `allow-credentials: true` |

### 5.4 Integración real frontend ↔ backend

Frontend servido en `:5173` (200 en `/` y en `/health` por routing SPA).
La página `/health` del frontend consultó `/api/health` a través del cliente
axios tipado y renderizó las cuatro comprobaciones en **OK**, con **consola
del navegador sin errores ni warnings**.

El tipo `HealthStatus` de `frontend/src/types/api.ts` se ajustó a la
respuesta real del backend tras detectar el desajuste: el compilador
reportó `Property 'pgvector' does not exist on type 'HealthStatus'` y
`llm_detail`, `llm_model`, `embedding_model`, `app`. Es la validación que
justifica un contrato tipado de extremo a extremo.

### 5.5 Ciclo de vida del arranque

```
INFO | app.main            | CORS habilitado para: http://localhost:5173
INFO | app.main            | Iniciando GlobeGuide AI...
INFO | app.database.init_db | Activando la extension pgvector...
INFO | app.database.init_db | Creando tablas de la aplicacion...
INFO | app.database.init_db | Base de datos inicializada correctamente.
INFO | app.main            | Listo. Documentacion interactiva en /docs | Health en /api/health
```

---

## 6. Incidencia encontrada y corregida

**Deprecación de Starlette.** El log del primer arranque mostró:

```
StarletteDeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated.
Use 'HTTP_422_UNPROCESSABLE_CONTENT' instead.
```

Corregido en `app/core/exceptions.py` tras verificar que el constante
nuevo existe en FastAPI 0.165.2. El segundo arranque no muestra warnings.

---

## 7. Comandos para reproducir

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest                       # 7/7 pruebas
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# En otra terminal
cd frontend
npm run dev
```

Comprobación manual del health check:

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8000/api/health -UseBasicParsing | Select-Object -ExpandProperty Content
```

---

## 8. Qué queda para la FASE 4

- El agente LangChain ya funciona (verificado en la FASE 2 con
  `scripts/verify_agent.py`), pero aún no está integrado en la API.
- Faltan los routers de `auth`, `conversations`, `chat`, `documents` y
  `destinations`; el router raíz ya tiene el punto de extensión listo.
- El modelo ORM `User` todavía no existe: la dependencia `get_current_user`
  se implementará en la FASE 5 con JWT y bcrypt.
