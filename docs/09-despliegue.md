# GlobeGuide AI — FASE 12: despliegue

> Estado: **desplegado y verificado** el 11 de diciembre de 2026.
> El procedimiento se conserva para reproducir el despliegue con otras cuentas.

---

## 1. Arquitectura de despliegue

```
Navegador
   │  HTTPS
   ▼
Vercel (Hobby)                 Render Free                     Neon Free
SPA React + Vite      ──────►  FastAPI + Docker      ──────►  PostgreSQL 18
estaticos + rewrite            uvicorn, 512 MB, 1 instancia    + pgvector 0.8
                               se duerme a los 15 min          1 GB
```

Todo el estado vive en Neon: usuarios, conversaciones, mensajes, documentos,
vectores y checkpoints de LangGraph. Ni Vercel ni Render necesitan disco.

### 1.1 URLs públicas actuales

| Servicio | URL |
|----------|-----|
| Frontend (Vercel) | <https://frontend-alpha-lac-70.vercel.app> |
| Backend (Render) | <https://globeguide-api.onrender.com> |
| Documentación de la API | <https://globeguide-api.onrender.com/docs> |
| Salud completa | <https://globeguide-api.onrender.com/api/health> |
| Sonda de vida | <https://globeguide-api.onrender.com/livez> |

---

## 2. Archivos de despliegue incluidos

| Archivo | Función |
|---------|---------|
| `backend/Dockerfile` | Imagen `python:3.12-slim`, usuario no root, `uvicorn` con `$PORT` |
| `backend/.dockerignore` | Excluye `.venv`, cachés, `.env` y pruebas de la imagen |
| `render.yaml` | Blueprint de Render: servicio Docker, health check, plan Free y variables no secretas |
| `frontend/vercel.json` | Build de Vite, rewrite SPA a `index.html` y caché de assets |
| `backend/.env.example` | Todas las variables del backend documentadas |
| `frontend/.env.example` | `VITE_API_URL` |

---

## 3. Variables de entorno

### 3.1 Backend (Render)

| Variable | Secreto | Valor |
|----------|---------|-------|
| `DATABASE_URL` | sí | Cadena directa de Neon (`...neon.tech/neondb?sslmode=require`) |
| `DATABASE_URL_POOLED` | sí | Cadena con `-pooler` (opcional) |
| `GOOGLE_API_KEY` | sí | Clave de Google AI Studio |
| `SECRET_KEY` | sí | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CORS_ORIGINS` | sí | URL pública de Vercel, sin barra final |
| `LLM_PROVIDER` | no | `gemini` |
| `LLM_MODEL` | no | `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL` | no | `gemini-embedding-2` |
| `EMBEDDING_DIMENSIONS` | no | `768` |
| `RAG_*` | no | Valores del `.env.example` |
| `ENABLE_AGENT_PREVIEW` | no | `false` (nunca activar en producción) |

### 3.2 Frontend (Vercel)

| Variable | Valor |
|----------|-------|
| `VITE_API_URL` | `https://globeguide-api.onrender.com` (sin `/api`) |

`VITE_*` se incrusta en el bundle: no debe contener secretos.

---

## 4. Pasos de despliegue

### 4.1 Base de datos (Neon)

1. Crear el proyecto en Neon (plan Free).
2. Copiar la cadena de conexión directa.
3. No hace falta ejecutar el esquema a mano: el `lifespan` del backend llama
   a `init_db()`, que crea la extensión `pgvector`, las tablas, los índices
   HNSW/geográficos y las tablas del checkpointer de forma idempotente.
4. Cargar los documentos de ejemplo (opcional) desde local:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\ingest_sample_docs.py
```

### 4.2 Backend (Render)

1. **New → Blueprint** y seleccionar el repositorio: Render lee `render.yaml`.
2. Rellenar los secretos marcados con `sync: false`.
3. `CORS_ORIGINS` debe ser la URL de Vercel (se puede actualizar después).
4. Esperar el build y comprobar:

```powershell
curl https://globeguide-api.onrender.com/api/health
curl https://globeguide-api.onrender.com/livez
```

Debe devolver `status: "ok"`, `database`, `vector_store`, `memory` y `llm`
en `true`. La primera petición tras 15 minutos de inactividad tarda ~1 minuto.

> El health check del servicio apunta a `/livez`, no a `/api/health`: la
> comprobación completa consulta Neon y Gemini y puede superar el límite de
> 5 segundos de Render durante un arranque en frío. `/livez` responde al
> instante y evita reinicios en bucle.

### 4.3 Frontend (Vercel)

1. **Add New → Project** e importar el repositorio.
2. Root directory: `frontend`.
3. Framework: Vite (lo detecta `vercel.json`).
4. Variable `VITE_API_URL` con la URL de Render.
5. Deploy. El rewrite de `vercel.json` permite recargar `/chat` o
   `/documentos` sin 404.

### 4.4 Cierre del círculo

1. Copiar la URL de Vercel en `CORS_ORIGINS` del backend y redesplegar.
2. Registrarse, crear una conversación, enviar una pregunta y comprobar que
   aparecen fuentes.
3. Subir un PDF en **Documentos** y verificar que el agente lo cita.

---

## 5. Frío, cuotas y límites aceptados

| Riesgo | Mitigación implementada |
|--------|-------------------------|
| Render duerme a los 15 min | Ping a `/` al montar la SPA (`main.tsx`) y pantalla de carga |
| Neon suspende el compute | `pool_pre_ping`, `pool_recycle=300` y conexión por petición en el checkpointer |
| Cuota de Gemini | Embeddings por lotes, caché de salud del LLM (5 min), pruebas locales sin red |
| Nominatim 1 req/s | Rate limit con lock + caché de 1 h |
| Vercel Hobby no comercial | Proyecto académico; documentado en el README |

---

## 6. Comprobaciones posteriores al despliegue

- [x] `GET /api/health` → `200` y todos los servicios en `true`.
- [x] Registro e inicio de sesión desde la URL pública.
- [x] Crear conversación y enviar dos mensajes: el segundo conserva el contexto.
- [x] Recargar la página: el historial sigue ahí.
- [ ] Subir un PDF y verlo en el listado con sus fragmentos.
- [ ] Preguntar por un dato del PDF y comprobar la fuente `rag`.
- [x] Preguntar por un dato documental y comprobar la fuente `rag`.
- [ ] Preguntar por museos y comprobar la fuente `tool` de Wikipedia.
- [ ] Borrar la conversación y comprobar que desaparece.
- [ ] Comprobar que `ENABLE_AGENT_PREVIEW=false` (el endpoint devuelve 404).
