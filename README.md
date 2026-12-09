# 🌍 GlobeGuide AI

**Asistente turístico inteligente** con RAG, memoria persistente y herramientas externas.
Desarrollado con FastAPI, LangChain v1, LangGraph, PostgreSQL + pgvector, React y TypeScript.

> **Estado del proyecto:** Fase 6 de 12 completada. Autenticación JWT + bcrypt,
> modelos ORM persistentes, separación real entre usuarios y **RAG completo**
> (ingesta PDF/TXT, chunking, embeddings de Gemini, pgvector y recuperación
> con alcance progresivo), verificado contra Neon. Documentación por fase en
> [`docs/`](docs/).

---

## Qué hace

GlobeGuide AI es un guía turístico digital internacional. El usuario selecciona
**país → región → ciudad**, y luego conversa con un agente que:

- **Recupera información real** de una base de conocimientos vectorial (RAG con pgvector).
- **Consulta fuentes externas** en vivo (clima con Open-Meteo, geocodificación con Nominatim).
- **Mantiene el contexto** de cada conversación mediante checkpoints persistentes en Postgres.
- **Distingue el origen de la información**: documentos recuperados, herramientas externas
  o recomendaciones generales del propio agente.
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
| Herramientas | Open-Meteo (clima + geocodificación) | sin clave, 10.000 llamadas/día |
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
│       ├── components/       # chat, layout, destination, documents, ui
│       ├── pages/            # Home, Login, Register, Dashboard, Chat, ...
│       ├── services/         # cliente HTTP tipado
│       ├── stores/           # zustand (auth, destino)
│       ├── types/            # contrato con el backend
│       └── hooks/
├── database/schema.sql       # DDL completo
├── docs/                     # documentacion por fase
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
| `apply_schema.py` | Aplica `database/schema.sql` y lista las tablas resultantes |
| `ingest_sample_docs.py` | Indexa los documentos de ejemplo (`backend/sample_docs/`) |

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_stack.py
.\.venv\Scripts\python.exe scripts\verify_agent.py
.\.venv\Scripts\python.exe scripts\verify_rag.py
.\.venv\Scripts\python.exe scripts\ingest_sample_docs.py
```

### Pruebas

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest              # 61 pruebas (incluye red)
.\.venv\Scripts\python.exe -m pytest -m "not network"   # solo locales, sin red
cd ..\frontend
npm run build                                     # incluye tsc --noEmit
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

### Probar el agente

`http://localhost:5173/agent` abre una conversacion con el guia turistico.
Requiere `ENABLE_AGENT_PREVIEW=true` en `backend/.env` (desactivado por
defecto, porque es un endpoint sin autenticacion).

El agente decide por su cuenta cuando usar una herramienta externa, y
distingue en su respuesta el origen de cada dato: documento de la base de
conocimientos, herramienta externa o recomendacion general.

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

### Sesion de usuario

`http://localhost:5173/register` crea una cuenta y `http://localhost:5173/login`
inicia sesion. El token se guarda en `localStorage` y se revalida contra
`/api/auth/me` al cargar la aplicacion. Las rutas `/dashboard`, `/destinos` y
`/chat` exigen una sesion valida.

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
| Frontend | Vercel Hobby | Hobby es **solo uso personal no comercial**; alternativa sin restricción: Cloudflare Pages |
| Backend | Render Free | Se duerme tras 15 min sin tráfico; el primer request tarda ~1 min. Sin disco persistente |
| Base de datos | Neon Free | 1 GB, compute a 0 tras 5 min, sin caducidad |

**Toda la persistencia vive en Neon**, nunca en el sistema de archivos del contenedor:
Render no tiene disco persistente, así que SQLite o ChromaDB local perderían los datos
en cada redeploy.

Variables que hay que definir en Render: `DATABASE_URL`, `GOOGLE_API_KEY`, `SECRET_KEY`,
`LLM_PROVIDER`, `LLM_MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `CORS_ORIGINS`
(con la URL real de Vercel).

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
| `docs/06-*.md` … | Documentación de cada fase conforme se complete |

---

## Licencia

Proyecto académico. Los datos de Open-Meteo y Wikimedia requieren atribución
(CC BY 4.0); OpenStreetMap/Nominatim exige un `User-Agent` identificable.
