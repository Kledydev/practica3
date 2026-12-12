# 🌍 GlobeGuide AI

**Asistente turístico inteligente** con RAG, memoria persistente y herramientas externas.
Desarrollado con FastAPI, LangChain v1, LangGraph, PostgreSQL + pgvector, React y TypeScript.

> **Estado del proyecto:** las **12 fases completadas**. Autenticación JWT,
> RAG con pgvector, herramientas externas (clima, lugares y geocodificación),
> memoria persistente con `PostgresSaver`, chat con historial y fuentes, SPA en
> TypeScript con portada de globo terráqueo ASCII interactivo y configuración
> de despliegue. Todo verificado contra Neon,
> Gemini, Open-Meteo, Nominatim y Wikipedia. Documentación por fase en
> [`docs/`](docs/) e informe final en Word:
> [`docs/informe-final.docx`](docs/informe-final.docx).
>
> **Enlaces de entrega:** [repositorio](https://github.com/Kledydev/practica3) ·
> [aplicación](https://frontend-alpha-lac-70.vercel.app) ·
> [API](https://globeguide-api.onrender.com/docs) ·
> vídeo de demostración (pendiente de grabación).

---

## Qué hace

GlobeGuide AI es un guía turístico digital internacional. El usuario selecciona
**país → región → ciudad**, y luego conversa con un agente que:

- **Recupera información real** de una base de conocimientos vectorial (RAG con pgvector).
- **Consulta fuentes externas** en vivo: clima con Open-Meteo, geocodificación
  con Nominatim y lugares de interés con Wikipedia.
- **Mantiene el contexto** de cada conversación mediante checkpoints persistentes en Postgres.
- **Distingue el origen de la información**: documentos recuperados, herramientas externas
  o recomendaciones generales del propio agente.
- **Se presenta sola**: la portada dibuja un globo terráqueo en arte ASCII que
  gira y se puede arrastrar, sin canvas, WebGL ni imágenes externas.
- **Organiza el viaje**: el panel reúne el destino activo, métricas reales,
  conversaciones recientes, la base documental y un perfil con los ajustes de
  cuenta y seguridad.
- **Se niega a inventar**: cuando no hay documentos para la ciudad, lo dice y amplía
  el alcance a región o país, indicando siempre el nivel de la información.

---

## Stack

| Capa | Tecnología | Versión |
|------|-----------|---------|
| Frontend | React + Vite + **TypeScript** + Tailwind CSS v4 | React 19.3.1 · Vite 8.4.1 · TS 6.0.3 · Tailwind 4.3.5 |
| Routing | React Router | 7.18.7 |
| Estado | Zustand (global) + TanStack Query (server) | 5.1.0 · 5.108.6 |
| Backend | FastAPI + Uvicorn | 0.165.2 · 0.56.0 |
| IA | LangChain v1 + LangGraph | 1.5.2 · 1.2.25 |
| Modelo | Gemini `gemini-3.5-flash-lite` (free tier) | vía `langchain-google-genai` 4.5.4 |
| Embeddings | `gemini-embedding-2` a 768 dimensiones | normalizado, listo para coseno |
| Herramientas | Open-Meteo (clima + geocodificación), Nominatim/OSM (respaldo) y Wikipedia (POI) | sin clave; Nominatim 1 req/s |
| Base de datos | PostgreSQL 18 + pgvector 0.8.7 (Neon free tier) | una sola BD para datos, vectores y checkpoints |
| RAG | Ingesta PDF/TXT/MD → chunking → `gemini-embedding-2` → pgvector HNSW | recuperación con alcance ciudad → región → país → global |
| Memoria | `PostgresSaver` (LangGraph checkpointing) | `langgraph-checkpoint-postgres` 3.2.1 |
| Auth | JWT (`python-jose`) + bcrypt (`passlib`) | — |
| Catálogo | 89 destinos en 10 países, coordenadas reales de Open-Meteo | — |

El detalle completo de las decisiones y sus límites está en
[`docs/01-arquitectura.md`](docs/01-arquitectura.md).

---

## Estructura

```
GLOBEGUIDE-AI/
├── backend/                  # API FastAPI (Python)
│   ├── app/
│   │   ├── agents/           # agente turistico LangChain + prompt de sistema
│   │   ├── api/              # routers, dependencias, CORS
│   │   ├── rag/              # ingesta, chunking, embeddings, vectorstore, retriever
│   │   ├── tools/            # Open-Meteo, Nominatim, Wikimedia, busqueda RAG
│   │   ├── memory/           # PostgresSaver y thread_id
│   │   ├── database/         # engine, sesion, init_db
│   │   ├── auth/             # bcrypt y JWT
│   │   ├── models/           # ORM SQLAlchemy (incluye Document y TourismChunk)
│   │   ├── schemas/          # Pydantic (contrato HTTP)
│   │   ├── services/         # logica de negocio
│   │   └── core/             # configuracion, logging, seguridad
│   ├── sample_docs/          # documentos de ejemplo para la base de conocimientos
│   ├── scripts/              # utilidades de verificacion y carga
│   └── tests/                # pytest
├── frontend/                 # SPA React + Vite + TypeScript
│   └── src/
│       ├── components/       # AppShell, chat, layout, destination, documents, ui
│       ├── pages/            # Landing, Login, Register, Dashboard, Profile, Chat, ...
│       ├── services/         # cliente HTTP tipado
│       ├── stores/           # zustand (auth, destino)
│       ├── types/            # contrato con el backend
│       └── hooks/
├── database/schema.sql       # DDL completo
├── docs/                     # documentacion por fase + informe final
├── render.yaml               # blueprint del backend en Render
├── backend/Dockerfile        # imagen de produccion del backend
└── README.md
```

---

## Instalación local

### Requisitos

- Python 3.11 o superior (probado en 3.12.10)
- Node.js 22.12 o superior (probado en 26.13)
- Una base de datos PostgreSQL con la extensión `pgvector` (Neon free tier sirve)

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # y rellena DATABASE_URL, GOOGLE_API_KEY y SECRET_KEY
```

Genera un `SECRET_KEY` con:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Aplica el esquema y arranca:

```powershell
.\.venv\Scripts\python.exe scripts\apply_schema.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env   # VITE_API_URL=http://localhost:8000
npm run dev
```

La app queda en <http://localhost:5173> y la API en <http://localhost:8000>.

---

## Verificación

Los scripts de `backend/scripts/` comprueban la pila **contra los servicios reales**,
no contra simulaciones:

| Script | Qué comprueba |
|--------|---------------|
| `check_db.py` | Conexión, versión de Postgres, disponibilidad de pgvector |
| `check_gemini.py` | Que la clave funciona y qué modelos ve el proyecto |
| `check_embeddings.py` | Dimensiones y normalización de los embeddings |
| `verify_stack.py` | Configuración → conexión → pgvector → checkpoints → escritura/lectura |
| `verify_agent.py` | El agente responde y usa herramientas contra la API real |
| `verify_rag.py` | Ingesta real, embeddings, recuperación por ciudad/región/país y borrado en cascada |
| `verify_rag_agent.py` | El agente cita documentos reales y declara el alcance geográfico |
| `verify_upload.py` | Subida multipart real (PDF de ejemplo), estadísticas, detalle y borrado |
| `verify_tools.py` | Geocodificación, caché, lugares de Wikipedia y tool calling real |
| `verify_memory.py` | Memoria persistente entre conexiones, aislamiento y borrado del hilo |
| `verify_chat.py` | E2E del chat: registro, dos turnos, memoria, historial, aislamiento y borrado |
| `build_test_pdf.py` | Genera el PDF de ejemplo que usa `verify_upload.py` |
| `check_hnsw_usage.py` | Muestra el plan real de la consulta vectorial (índice HNSW) |
| `apply_schema.py` | Aplica `database/schema.sql` y lista las tablas resultantes |
| `ingest_sample_docs.py` | Indexa los documentos de ejemplo (`backend/sample_docs/`) |

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_stack.py
.\.venv\Scripts\python.exe scripts\verify_agent.py
.\.venv\Scripts\python.exe scripts\verify_rag.py
.\.venv\Scripts\python.exe scripts\verify_tools.py
.\.venv\Scripts\python.exe scripts\verify_memory.py
.\.venv\Scripts\python.exe scripts\verify_chat.py
.\.venv\Scripts\python.exe scripts\ingest_sample_docs.py
```

### Pruebas

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest                    # 91 pruebas (incluye 9 con red)
.\.venv\Scripts\python.exe -m pytest -m "not network"   # 82 pruebas locales
cd ..\frontend
npm run build                                           # incluye tsc --noEmit
npm run lint                                            # ESLint 10 (flat config)
```

### Estado del backend

Con el backend en marcha, `http://localhost:8000/api/health` devuelve el
estado real de cada dependencia:

```json
{
  "status": "ok",
  "database": true,
  "pgvector": true,
  "vector_store": true,
  "memory": true,
  "llm": true,
  "llm_detail": "ok",
  "llm_model": "gemini-3.5-flash-lite",
  "embedding_model": "gemini-embedding-2",
  "version": "0.1.0",
  "app": "GlobeGuide AI"
}
```

La página `http://localhost:5173/health` muestra esa misma respuesta en la
interfaz, y sirve como pantalla de verificacion durante el desarrollo.

### Chat persistente

`http://localhost:5173/chat` abre el chat real. Requiere sesión: cada
conversación guarda su `thread_id` y todo el historial en Neon.

| Método | Ruta | Uso |
|--------|------|-----|
| `GET` | `/api/conversations` | Listar las conversaciones del usuario |
| `POST` | `/api/conversations` | Crear una conversación con su destino |
| `GET` | `/api/conversations/{id}` | Historial completo con fuentes |
| `PATCH` | `/api/conversations/{id}` | Renombrar |
| `DELETE` | `/api/conversations/{id}` | Borrar la conversación y su memoria de LangGraph |
| `POST` | `/api/conversations/{id}/messages` | Enviar una pregunta y recibir la respuesta |

La respuesta incluye `user_message`, `message`, `sources`, `tool_calls`,
`scope`/`scope_label` y el `thread_id`. El agente recuerda el contexto entre
turnos y entre reinicios del backend porque el estado de LangGraph vive en
`checkpoints`, `checkpoint_blobs` y `checkpoint_writes`.

El frontend no guarda memoria: solo muestra el historial que devuelve el
backend. Cada respuesta despliega sus **fuentes** (documento RAG, herramienta
externa o recomendación general) y el alcance geográfico usado.

Documentación detallada:
[`docs/06-herramientas.md`](docs/06-herramientas.md),
[`docs/07-memoria.md`](docs/07-memoria.md) y
[`docs/08-frontend.md`](docs/08-frontend.md).

### Base de conocimientos (RAG)

La base documental se gestiona con estos endpoints (todos requieren JWT):

| Método | Ruta | Uso |
|--------|------|-----|
| `POST` | `/api/documents` | Subir e indexar un PDF, TXT o Markdown (multipart) |
| `GET` | `/api/documents` | Listar documentos, con filtros `country_code`, `category`, `status` |
| `GET` | `/api/documents/{id}` | Ver el documento y sus fragmentos (sin embeddings) |
| `GET` | `/api/documents/stats` | Totales por categoría y país |
| `DELETE` | `/api/documents/{id}` | Borrar el documento y sus vectores en cascada |

Para cargar los tres documentos de ejemplo (Portoviejo, Manabí y Ecuador):

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\ingest_sample_docs.py
```

El pipeline es **idempotente por SHA-256**: volver a subir el mismo archivo
devuelve `409` en lugar de duplicar fragmentos. Los documentos son
compartidos por todos los usuarios; el aislamiento por `user_id` se aplica a
las conversaciones, no al catálogo documental.

Cuando el agente necesita datos concretos llama a `buscar_documentos`. El
retriever intenta primero la ciudad, luego la región, luego el país y, por
último, toda la base; el resultado declara siempre el alcance usado. Si no
hay fragmentos por debajo del umbral de distancia coseno, devuelve una
respuesta vacía en lugar de rellenar con documentos de otro país.

Documentación detallada: [`docs/05-rag.md`](docs/05-rag.md).

### Decisiones de chunking

La fragmentación usa `RecursiveCharacterTextSplitter` con **1.000 caracteres de
tamaño y 200 de solapamiento** (20 %), configurables con `RAG_CHUNK_SIZE` y
`RAG_CHUNK_OVERLAP`:

- **1.000 caracteres ≈ 250-300 tokens** en español. Cabe de sobra en el límite
  de `gemini-embedding-2`, pero sigue siendo un pasaje con contexto suficiente
  (un párrafo o dos) para que el LLM cite sin perder el hilo.
- **200 caracteres de solapamiento** evitan que una frase partida en el borde
  quede sin contexto en ninguno de los dos fragmentos, sin disparar el número
  de vectores duplicados.
- Los separadores bajan en cascada: párrafo → línea → frase (`. `, `; `, `, `)
  → espacio → carácter. Así los cortes respetan la estructura natural del
  documento antes de partir por longitud.
- Se usa longitud en caracteres, no en tokens, para que el tamaño sea
  determinista e independiente del tokenizador del modelo.
- Cada fragmento hereda los metadatos del documento (`country_code`, `region`,
  `city`, `category`, `language`, `doc_name`, `source`), lo que permite el
  fallback ciudad → región → país → global.
- Los fragmentos se generan una sola vez por documento: el SHA-256 evita
  duplicados y el solapamiento solo actúa dentro de cada archivo.

Con los documentos de ejemplo, el resultado real es de **3 fragmentos por
documento** (593-989 caracteres en `ecuador.md`, 544-851 en `manabi.md` y
546-965 en `portoviejo.md`). La recuperación pide `RAG_TOP_K=6` fragmentos y
descarta los que superan una distancia coseno de `0.75`; el índice HNSW usa
`vector_cosine_ops` sobre 768 dimensiones.

### Sesion de usuario

`http://localhost:5173/register` crea una cuenta y `http://localhost:5173/login`
inicia sesion. El token se guarda en `localStorage` y se revalida contra
`/api/auth/me` al cargar la aplicacion. Las rutas `/dashboard`, `/perfil`,
`/destinos` y `/chat` exigen una sesion valida.

El perfil (`/perfil`) concentra los ajustes de la cuenta: nombre visible
(`PATCH /api/auth/me`), cambio de contrasena con verificacion de la actual
(`POST /api/auth/me/password`) y cierre de sesion. El correo y el nombre de
usuario no se editan desde la interfaz.

Cada usuario ve **solo** sus conversaciones: el backend filtra por `user_id`
en cada consulta y devuelve 404 (no 403) si el recurso es de otro, para no
confirmar que existe.

Documentacion interactiva de la API: <http://localhost:8000/docs>

---

## Variables de entorno

### Backend (`backend/.env` — nunca se versiona)

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | Conexión directa a Postgres (la usan la app y el checkpointer) |
| `DATABASE_URL_POOLED` | Conexión con pooler (útil en despliegues serverless) |
| `GOOGLE_API_KEY` | Clave de Google AI Studio. **Solo en el backend** |
| `LLM_PROVIDER` | `gemini` u `ollama` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL` | `gemini-embedding-2` |
| `EMBEDDING_DIMENSIONS` | `768` |
| `SECRET_KEY` | Firma de los JWT (≥ 32 caracteres) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Duración de la sesión |
| `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP` | Fragmentación (1000 / 200) |
| `RAG_TOP_K` | Fragmentos recuperados por consulta |
| `RAG_MAX_DISTANCE` | Distancia coseno máxima aceptada (0.75) |
| `RAG_EMBED_BATCH_SIZE` | Fragmentos por lote de embeddings (32) |
| `CORS_ORIGINS` | Orígenes permitidos, separados por coma |
| `MAX_UPLOAD_MB` | Tamaño máximo de documento |

### Frontend (`frontend/.env`)

| Variable | Descripción |
|----------|-------------|
| `VITE_API_URL` | URL del backend. **Nunca se expone ninguna clave de IA aquí** |

---

## Despliegue

| Componente | Plataforma | Nota |
|-----------|-----------|------|
| Frontend | Vercel Hobby | `frontend/vercel.json` (rewrite SPA y caché de assets) |
| Backend | Render Free | `render.yaml` + `backend/Dockerfile`; se duerme tras 15 min |
| Base de datos | Neon Free | 1 GB, compute a 0 tras 5 min, sin caducidad |

**Toda la persistencia vive en Neon**, nunca en el sistema de archivos del contenedor:
Render no tiene disco persistente, así que SQLite o ChromaDB local perderían los datos
en cada redeploy.

El despliegue está preparado como blueprint:

```text
render.yaml                  # servicio Docker, health check y variables no secretas
backend/Dockerfile           # python:3.12-slim, usuario no root, uvicorn con $PORT
backend/.dockerignore
frontend/vercel.json         # build de Vite, rewrites SPA y caché
```

### Despliegue actual

| Servicio | URL |
|----------|-----|
| Frontend (Vercel) | <https://frontend-alpha-lac-70.vercel.app> |
| Backend (Render) | <https://globeguide-api.onrender.com> |
| Documentación de la API | <https://globeguide-api.onrender.com/docs> |

### Despliegue desde cero

El orden importa: **primero el backend (Render), después el frontend (Vercel)**,
porque Vercel necesita la URL de Render en `VITE_API_URL`.

1. **Backend en Render** — abre el blueprint ya enlazado al repositorio:

   <https://render.com/deploy?repo=https://github.com/Kledydev/practica3>

   Render lee `render.yaml` y pide los secretos (`DATABASE_URL`,
   `DATABASE_URL_POOLED`, `GOOGLE_API_KEY`, `SECRET_KEY`, `CORS_ORIGINS`).
   Al terminar, comprueba `https://<servicio>.onrender.com/api/health`.

2. **Frontend en Vercel** — importa el repositorio y configura la raíz:

   <https://vercel.com/new>

   - **Root Directory:** `frontend`
   - **Framework:** Vite (lo detecta `vercel.json`)
   - **Variable:** `VITE_API_URL=https://<servicio>.onrender.com`

3. **Cerrar CORS** — vuelve a Render, pon en `CORS_ORIGINS` la URL de Vercel
   (sin barra final) y redespliega. Abre la URL pública y recorre el checklist
   de [`docs/09-despliegue.md`](docs/09-despliegue.md).

Pasos completos (secretos, orden y comprobaciones): [`docs/09-despliegue.md`](docs/09-despliegue.md).

> El health check de Render usa `/livez` (respuesta instantánea) y no
> `/api/health`, que consulta Neon y Gemini y puede superar los 5 segundos
> del límite en un arranque en frío.

---

## Seguridad

- Contraseñas con hash **bcrypt**; nunca en texto plano ni en los logs.
- JWT firmado con `SECRET_KEY`; los endpoints privados exigen `Authorization: Bearer`.
- Validación de entradas con Pydantic en el backend y Zod en el frontend.
- CORS con lista explícita de orígenes, no comodín.
- Validación de archivos por extensión, tamaño y firma SHA-256.
- `backend/.env` en `.gitignore` desde el primer commit; solo se versiona `.env.example`.
- El frontend **nunca** recibe claves de IA: toda llamada al modelo pasa por el backend.

> Las credenciales de desarrollo viajaron por chat durante la construcción del proyecto.
> Antes de entregarlo, rota la contraseña de Neon, la clave de Gemini y regenera
> `SECRET_KEY`.

---

## Documentación

| Documento | Contenido |
|-----------|-----------|
| [`docs/01-arquitectura.md`](docs/01-arquitectura.md) | Análisis, stack verificado contra fuentes oficiales, modelo de datos, API, plan de fases |
| [`docs/02-backend-fastapi.md`](docs/02-backend-fastapi.md) | FASE 3: aplicación FastAPI, CORS, manejo de errores, health check y evidencias |
| [`docs/03-agente-turistico.md`](docs/03-agente-turistico.md) | FASE 4: prompt de sistema, contexto geográfico, herramientas y agente verificado |
| [`docs/04-autenticacion-y-modelos.md`](docs/04-autenticacion-y-modelos.md) | FASE 5: modelos ORM, JWT/bcrypt, aislamiento entre usuarios y catálogo de destinos |
| [`docs/05-rag.md`](docs/05-rag.md) | FASE 6: ingesta documental, chunking, embeddings, pgvector y retriever progresivo |
| [`docs/06-herramientas.md`](docs/06-herramientas.md) | FASE 7: clima, geocodificación de doble proveedor, lugares de Wikipedia y tool calling |
| [`docs/07-memoria.md`](docs/07-memoria.md) | FASE 8: `PostgresSaver`, chat persistente, historial visible y borrado coherente |
| [`docs/08-frontend.md`](docs/08-frontend.md) | FASE 9: SPA en TypeScript, rutas, chat, fuentes y gestión documental |
| [`docs/09-despliegue.md`](docs/09-despliegue.md) | FASE 12: Docker, Render, Vercel, variables y comprobaciones |
| [`docs/10-pruebas.md`](docs/10-pruebas.md) | FASE 10–11: integración, suite completa y evidencias de los 16 requisitos |
| [`docs/informe-final.docx`](docs/informe-final.docx) | Informe final en Word: enlaces de entrega, alcance, decisiones, evidencias, límites y trabajo futuro |

---

## Licencia

Proyecto académico. Los datos de Open-Meteo y Wikimedia requieren atribución
(CC BY 4.0); OpenStreetMap/Nominatim exige un `User-Agent` identificable.
