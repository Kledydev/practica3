# GlobeGuide AI — FASE 1: Análisis de requisitos y arquitectura

> Documento de diseño. No contiene código de aplicación: define las decisiones
> técnicas que se implementarán en las fases 2–12.
> Fecha: 2026-12-08 · Versiones verificadas contra PyPI y el registro de npm el 2026-12-08.

---

## 1. Requisitos que debe cumplir el proyecto

| # | Requisito | Cómo se cumple |
|---|-----------|----------------|
| 1 | Registro / login / logout / rutas protegidas | JWT (python-jose) + hash bcrypt (passlib), middleware FastAPI `Depends` |
| 2 | Aislamiento por usuario | Toda consulta filtra por `user_id`; `thread_id` derivado del usuario |
| 3 | Selección País → Región → Ciudad | Catálogo propio en Postgres + geocodificación con Nominatim |
| 4 | Contexto geográfico persistente | Guardado en `conversations` y reinyectado en el prompt del agente |
| 5 | Chat con historial | `messages` en Postgres + checkpoint LangGraph por `thread_id` |
| 6 | Fuentes visibles al usuario | Metadatos de cada chunk recuperados → `sources` del mensaje |
| 7 | Gestión de conversaciones | CRUD completo con `uuid` por conversación |
| 8 | Agente LangChain | `create_agent` (LangChain v1) sobre LangGraph, con herramientas |
| 9 | RAG real | pgvector + embeddings Gemini + filtros geográficos + fallback progresivo |
| 10 | Carga de documentos | PDF/TXT → extracción → limpieza → chunking → embedding → Postgres |
| 11 | Herramientas externas | Open-Meteo (clima), Nominatim (geocodificación), Wikimedia (POI) |
| 12 | Memoria persistente | `PostgresSaver` (LangGraph) en la misma BD real |
| 13 | Seguridad | Hash de contraseñas, validación Pydantic, CORS restrictivo, env vars |
| 14 | Despliegue público | Frontend Vercel + backend Render + BD Neon |

---

## 2. Verificación de stack (no asumido: comprobado)

El enunciado pide "tecnologías gratuitas y de código abierto" y verificar sus condiciones antes de recomendarlas. Todo lo que sigue está comprobado contra la fuente oficial (PyPI, registro de npm, páginas de precios y límites de cada proveedor), no de memoria.

### 2.1 Versiones reales publicadas en PyPI (consultadas el 2026-12-08)

| Paquete | Versión | Nota |
|---------|---------|------|
| `langchain` | 1.5.2 | API `create_agent` (sustituye a `langgraph.prebuilt.create_react_agent`) |
| `langchain-core` | 1.9.2 | Requiere Python ≥ 3.11 (3.10 quedó fuera) |
| `langchain-community` | 0.4.2 | Loaders genéricos, usados solo si hacen falta |
| `langgraph` | 1.2.25 | Motor de grafos y checkpointer |
| `langgraph-checkpoint-postgres` | 3.2.1 | `PostgresSaver` — persistencia real en Postgres |
| `langgraph-checkpoint-sqlite` | 3.1.3 | Solo para pruebas aisladas |
| `langchain-google-genai` | 4.5.4 | Desde 4.0.0 usa el SDK `google-genai` (no `google-ai-generativelanguage`) |
| `langchain-postgres` | 0.0.19 | `PGVector` con filtrado por metadata |
| `langchain-chroma` | 1.2.0 | Alternativa local si se necesita |
| `chromadb` | 1.5.9 | Alternativa local |
| `langchain-text-splitters` | 1.2.0 | `RecursiveCharacterTextSplitter` |
| `langchain-ollama` | 1.2.0 | Proveedor local alternativo |
| `fastapi` | 0.165.2 | Framework backend |
| `uvicorn` | 0.56.0 | Servidor ASGI |
| `sqlalchemy` | 2.1.10 | ORM |
| `psycopg` | 3.3.9 | Driver Postgres 3 (usado por el checkpointer y `pgvector`) |
| `pgvector` | 0.5.1 | Adaptador de `pgvector` para SQLAlchemy |
| `pydantic` / `pydantic-settings` | 2.14.4 / 2.16.4 | Validación y configuración por env |
| `python-jose` / `passlib` / `bcrypt` | 3.5.0 / 1.9.6 / 5.1.0 | JWT y hash de contraseñas |
| `pypdf` | 7.3.0 | Extracción de texto de PDF |
| `python-multipart` | 0.0.34 | Upload de archivos en FastAPI |
| `pytest` | 9.2.0 | Pruebas |

**Compatibilidad Python:** el entorno local tiene Python 3.12.10 y Node 26.13 → cumple el mínimo 3.11 de `langchain` 1.5.

### 2.2 Frontend: TypeScript (decisión del usuario)

Todo el frontend se escribe en **TypeScript**, no en JavaScript. Versiones reales publicadas en npm (consultadas el 2026-12-08):

| Paquete | Versión | Nota |
|---------|---------|------|
| `react` / `react-dom` | 19.3.1 | React 19 |
| `react-router-dom` | 7.18.7 | **Trae sus propios tipos** → no se instala `@types/react-router-dom` |
| `vite` | 8.4.1 | `engines: node ^20.19.0 \|\| >=22.12.0` → Node 26.13 local cumple |
| `@vitejs/plugin-react` | 6.3.1 | Peers opcionales (`oxc-transform-react`, `@rolldown/plugin-babel`, `babel-plugin-react-compiler`) |
| `typescript` | **6.0.3** | Ver nota de versión abajo |
| `tailwindcss` + `@tailwindcss/vite` | 4.3.5 | Tailwind v4: **el plugin `@tailwindcss/vite` sustituye a `postcss.config.js` + `tailwind.config.js`**, la configuración vive en CSS con `@theme` |
| `axios` | 1.22.0 | Cliente HTTP con interceptores (token, errores) |
| `@tanstack/react-query` | 5.108.6 | Cache, reintentos, estados de carga y error del servidor |
| `zustand` | 5.1.0 | Estado global (auth + destino geográfico) |
| `zod` | 4.6.7 | Validación de formularios y de respuestas del backend |
| `lucide-react` | 1.88.0 | Iconografía |
| `react-markdown` + `remark-gfm` | 10.1.0 / 4.0.1 | Render de las respuestas del agente (markdown + tablas) |
| `clsx` / `date-fns` | 2.1.1 / 4.4.0 | Utilidades de clases y fechas |
| `typescript-eslint` | 8.75.0 | Lint con tipos |
| `eslint` | 10.16.0 | + `eslint-plugin-react-hooks` 7.1.1, `eslint-plugin-react-refresh` 0.5.8 |
| `prettier` | 3.10.2 | Formateo |
| `@types/react` / `@types/react-dom` / `@types/node` | 19.3.3 / 19.3.0 / 26.6.11 | Solo los necesarios |

**Decisión de versión de TypeScript — `6.0.3`, no `7.0.2`.**

TypeScript 7.0 (publicado el 20 de octubre de 2026) es el port nativo en Go: 8–12× más rápido en compilaciones completas y con `strict: true` por defecto. Es la etiqueta `latest` en npm. **Pero no es la opción correcta aquí**, por una razón verificable:

- `typescript-eslint` 8.75.0 declara `peerDependencies: { typescript: ">=4.8.4 <6.1.0" }`. TypeScript 7.0 **no expone una API programática estable**, y el propio equipo de Microsoft documenta que las herramientas que importan `typescript` (como `typescript-eslint`) **no pueden usar TS 7 todavía**; la vía prevista es el alias `typescript@npm:@typescript/typescript6`.
- Consecuencia: instalar TS 7 obligaría a renunciar al lint con tipos (`no-floating-promises`, `no-misused-promises`) o a instalar dos compiladores en paralelo — complejidad evitable en un proyecto académico.

**TypeScript 6.0.3** cumple el rango de `typescript-eslint` (`<6.1.0`), viene con `strict: true`, `moduleResolution: bundler` y `module: esnext` por defecto, y es compatible con React 19 + Vite 8. Se fija `typescript@6.0.3` en `package.json` para que nadie actualice sin querer. TS 7 se puede adoptar más adelante con el alias oficial, sin tocar el código.

**Configuración de TypeScript (decisiones, no valores por defecto):**

| Opción | Valor | Motivo |
|--------|-------|--------|
| `strict` | `true` | Es el valor por defecto de TS 6, pero se fija explícitamente: `null` y `undefined` se tratan distinto y obliga a validar los datos del backend en la frontera |
| `moduleResolution` | `bundler` | Requisito de Vite; permite imports sin extensión y `import type` |
| `noUncheckedIndexedAccess` | `true` | `arr[0]` devuelve `T \| undefined` → obliga a comprobar antes de usar; evita errores en listas y en fuentes RAG |
| `exactOptionalPropertyTypes` | `true` | Un campo opcional no puede recibir `undefined` explícito; simplifica la construcción de objetos parciales |
| `verbatimModuleSyntax` | `true` | Los imports de tipo se marcan y se eliminan en la compilación → bundles más pequeños |
| `isolatedModules` | `true` | Cada archivo se transpila por separado (igual que hace Vite) |
| `noUnusedLocals` / `noUnusedParameters` | `true` | Detecta imports y parámetros muertos en la revisión |
| `paths` | `@/*` → `./src/*` | Imports absolutos en lugar de cadenas `../../` |

**Por qué TypeScript aporta en este proyecto concreto:**

1. **Contrato con el backend.** Los tipos de las respuestas de FastAPI se replican en `src/types/api.ts` (`User`, `Conversation`, `Message`, `Source`, `Document`, `Destination`). Un cambio en el backend que rompa el contrato aparece como error de compilación, no como `undefined` en pantalla.
2. **Uniones discriminadas para las fuentes RAG.** El agente devuelve fuentes de tres tipos (documento RAG, herramienta externa, recomendación general). Con un `type Source = RagSource | ToolSource | GeneralSource` y `switch` sobre `source.kind`, la UI no puede mostrar un campo inexistente.
3. **Estado de carga y error.** Con `strict`, `response.data` es `T` y no `any`: el componente de chat obliga a tratar `isLoading` y `error` del `react-query`.
4. **Formularios validados** con `zod` (mismo esquema conceptual que el backend: email, contraseña de 8+ caracteres, etc.).

El **backend sigue en Python**: el enunciado exige FastAPI, LangChain, LangChain Community y LangGraph, que son bibliotecas Python. TypeScript se aplica al 100 % del frontend.

**Tailwind v4 — cambio respecto al plan original:** en la versión 4 no se usan `tailwind.config.js` ni `postcss.config.js`. Se instala `tailwindcss` y `@tailwindcss/vite`, y el plugin se registra en `vite.config.ts`. El tema (colores, tipografías, breakpoints) se define en `src/index.css` con `@theme`. Esto elimina dos archivos de configuración y una dependencia (`postcss`, `autoprefixer` los gestiona el plugin).

### 2.3 Proveedor de IA: Gemini API (free tier verificado)

Verificado en la página oficial de precios del Gemini Developer API (Standard tier) y **contrastado con llamadas reales usando la clave del proyecto**:

| Modelo | Free tier (entrada/salida) | Precio de pago (referencia) | Verificado con la clave del proyecto |
|--------|---------------------------|------------------------------|-------------------------------------|
| `gemini-3.5-flash-lite` | **Free of charge** / **Free of charge** | $0.30 / $2.50 por 1M tokens | ✅ responde correctamente |
| `gemini-3.8-flash` | **Free of charge** / **Free of charge** | $0.75 / $3.75 (hasta 31-dic-2026) | ✅ visible en la lista de modelos |
| `gemini-4-hydrogen` | **Free of charge** / **Free of charge** | $1.50 / $7.50 por 1M tokens | ✅ visible |
| `gemini-3.1-flash-lite` | **Free of charge** / **Free of charge** | $0.25 / $1.50 por 1M tokens | ✅ visible |
| `gemini-embedding-001` | **Free of charge** | $0.15 por 1M tokens | ✅ genera vectores reales |
| `gemini-embedding-2` | **Free of charge** | $0.20 por 1M tokens | ✅ genera vectores reales |
| `gemini-2.5-flash-lite` | Free of charge | $0.10 / $0.40 | ❌ **no disponible para cuentas nuevas** |

**Corrección importante detectada en la verificación con la clave real.** El plan inicial arrancaba con `gemini-2.5-flash-lite` porque la tabla de precios lo marca como gratuito. Al probar con la clave del proyecto, la API respondió:
> `404 — This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite.`

Es decir: la tabla de precios del modelo sigue mostrándose, pero **Google ya no sirve ese modelo a cuentas nuevas**. Por eso el plan cambia a:

- **LLM del agente:** `gemini-3.5-flash-lite` (gratuito confirmado y probado). Es el modelo de menor coste pensado para tareas agénticas de alto volumen, que es exactamente nuestro caso.
- **Alternativa de mayor calidad:** `gemini-3.8-flash` (también gratuito), por si el agente necesita más criterio para organizar respuestas largas.
- **Embeddings:** `gemini-embedding-2` con `output_dimensionality=768`. Probado: devuelve exactamente 768 dimensiones con norma 1.0 (ya normalizado). `gemini-embedding-001` a 768 dimensiones devuelve norma 0.5723, es decir **no normalizado**, lo que obliga a normalizar a mano antes de guardarlo en pgvector (Google lo advierte en su documentación). Usar `gemini-embedding-2` evita ese paso.

**Medición real del comportamiento de los embeddings (ejecutada con la clave del proyecto):**

| Modelo | Dimensiones | Norma del vector |
|--------|-------------|------------------|
| `gemini-embedding-001` | 3072 (por defecto) | 1.0000 |
| `gemini-embedding-001` | 768 | **0.5723** → requiere normalización manual |
| `gemini-embedding-2` | 3072 (por defecto) | 1.0000 |
| `gemini-embedding-2` | **768** | **1.0000** → ya normalizado ✅ |
| `gemini-embedding-2-preview` | 3072 | 1.0000 |

Como el vector store de pgvector usa distancia coseno sobre el índice HNSW, trabajar con vectores ya normalizados da resultados consistentes sin transformaciones intermedias.

**Otros datos verificados con la clave:**

- La lista de modelos visibles para esta clave es de **67 modelos**, e incluye la familia Gemini 4 completa (`gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-neon`), la familia Gemini 3.8 y `gemma-4-26b-a4b-it` / `gemma-4-31b-it` (gratuitos, para el proveedor local de respaldo vía Ollama).
- `gemini-4-carbon` y `gemini-4-neon` **no están disponibles en el free tier** (la tabla lo indica como "Not available"). `gemini-4-hydrogen` sí lo está. Se evita por tanto usar los dos primeros.
- Límite de tokens de entrada de `gemini-embedding-001`: 2 048 tokens. Los fragmentos de ~1 000 caracteres (~300 tokens) entran de sobra.
- Contenido del free tier: Google declara que el contenido enviado **se usa para mejorar sus productos** en el tier gratuito (no en el de pago). Es aceptable para un proyecto académico, pero se documenta en el README.

**Fallback local:** `langchain-ollama` 1.2.0 con modelos `qwen3`/`llama3.2` (Apache-2.0/MIT) para que el proyecto siga siendo ejecutable sin internet o sin cuota de API. Se activa con `LLM_PROVIDER=ollama`.

**Base de datos Neon — verificado con la clave del proyecto:**

| Comprobación | Resultado |
|--------------|-----------|
| Conexión | ✅ `postgresql://neondb_owner@ep-noisy-dust-b6s6oxfq.c-2.sa-east-1.aws.neon.tech/neondb` |
| Versión | PostgreSQL 18.7 (aarch64) |
| `pgvector` disponible | ✅ Sí, se activa con `CREATE EXTENSION vector` |
| Tablas existentes | Ninguna (base de datos limpia) |
| Tablas de checkpoints LangGraph | Todavía no creadas (las crea `PostgresSaver.setup()`) |

El proyecto usa la región **`sa-east-1`** (São Paulo). Consideración para el despliegue: Render tiene regiones en EE. UU. y Europa, así que la latencia entre el backend y Neon rondará los 150–200 ms por consulta. Se compensa con el pool de conexiones y `pool_pre_ping`; si en la práctica molesta, Neon permite crear un proyecto en `us-east-1` sin coste adicional.

### 2.4 Base de datos: Postgres + pgvector (una sola BD para todo)

Comparativa de las alternativas exigidas, con los límites gratuitos verificados:

| Opción | Free tier verificado | Problema para este proyecto |
|--------|----------------------|------------------------------|
| **ChromaDB local** | Open source, persistente en disco | En Render/Vercel el sistema de archivos es **efímero**: los vectores se pierden en cada redeploy → incumple "base de datos persistente" |
| **Supabase Postgres** | 500 MB, 2 proyectos, pgvector incluido | **Pausa el proyecto tras 1 semana de inactividad**; sin backups automáticos |
| **Postgres de Render (gratis)** | 1 GB | **Expira a los 30 días** (14 días de gracia) y luego se borra → inaceptable |
| **Neon Postgres** | 1 GB por proyecto, 100 proyectos, sin tarjeta, **pgvector soportado**, **no borra datos**, compute a 0 tras 5 min (reawake ~cientos de ms) | Eligen — sin caducidad ni borrado de datos |

**Decisión: Neon Postgres (free tier) + pgvector como base de datos única** para:

1. Tablas relacionales (usuarios, conversaciones, mensajes, documentos).
2. Vector store de tourism (`pgvector`, índice HNSW).
3. Checkpoints de LangGraph (`PostgresSaver` crea sus propias tablas).

Una sola `DATABASE_URL` para los tres roles: menos piezas, menos fallos de configuración y coherencia transaccional. En local se usa **el mismo Postgres de Neon** (en esta máquina no hay Docker instalado, así que un Postgres local en contenedor no es una opción viable).

La conexión desde Render/Vercel es directa con `psycopg` (sin Supabase SDK), lo que además permite usar las credenciales del proyecto de forma uniforme.

**Capa de conexión:** el pool de SQLAlchemy va a `pool_pre_ping=True` (Neon escala a cero y puede cortar conexiones o sleepy) y `pool_recycle=300`.

### 2.5 Herramientas externas (todas gratuitas y reales)

| Herramienta | Servicio | Límite verificado | Uso |
|-------------|----------|-------------------|-----|
| Clima | **Open-Meteo** | Sin clave; 600/min, 5 000/h, **10 000/día**, 300 000/mes; uso no comercial | "¿Qué tiempo hace?" → pronóstico por coordenadas |
| Geocodificación | **Nominatim (OSM)** | 1 req/s **máximo absoluto**, User-Agent identificable, resultados cacheados | Resolver país/región/ciudad → lat/lon, y validar destinos |
| Puntos de interés | **Wikimedia / Wikipedia REST** | API pública, sin clave, uso razonable | Datos de monumentos y museos con atribución |
| También | Open-Meteo **Geocoding API** | Mismo tier free | Alternativa de geocodificación más estável que el 1 req/s de Nominatim |

En el agente se implementan **al menos dos** herramientas funcionales (clima + lugares), con manejo de timeout, error y respuesta vacía. El agente decide cuándo llamarlas; si una API falla, lo dice y no inventa el resultado.

### 2.6 Despliegue (planes gratuitos y sus límites reales)

| Componente | Plataforma | Límite verificado |
|-----------|-----------|-------------------|
| Frontend | **Vercel Hobby** | 100 GB/mes, 1 M invocaciones, 1 M edge requests, 4 CPU-h/mes; **solo uso personal no comercial**; SPA necesita `vercel.json` con rewrite a `index.html` |
| Backend | **Render Free** (web service) | 512 MB RAM, 0,1 CPU, **750 h/mes por workspace**; **se duerme tras 15 min sin tráfico** y tarda ~1 min en despertar; sistema de archivos efímero; una sola instancia |
| Base de datos | **Neon Free** | 1 GB/proyecto, compute a 0 tras 5 min, 5 GB de transferencia |

**Limitaciones que aceptamos y documentaremos:**
- La primera visita tras 15 min de inactividad tarda ~1 minuto (Render). Se mitiga con una pantalla de carga y una llamada "ping" desde el frontend al montar la app.
- Vercel Hobby es **no comercial**: válido para una entrega académica; se avisará en el README.
- Render no tiene disco persistente → **toda persistencia vive en Neon**, nunca en el sistema de archivos del contenedor (ni SQLite, ni Chroma local, ni `/tmp`).
- `DATABASE_URL`, `GOOGLE_API_KEY` y `SECRET_KEY` se configuran como variables de entorno en Render/Vercel; nunca en el repositorio.

---

## 3. Arquitectura del sistema

```
┌──────────────────────────────┐
│  Frontend (React + Vite)     │   Render SPA en Vercel
│  pages / components / hooks  │   Tailwind CSS + React Router
│  stores: Auth, Destino     │
└──────────────┬───────────────┘
               │  REST + Bearer JWT  (CORS restrictivo a los orígenes del front)
┌──────────────▼───────────────────────────────────────────────────────────┐
│  Backend FastAPI                                                   │
│  ┌──────────┐  ┌───────────┐  ┌────────────┐  ┌──────────────────┐   │
│  │ api/     │→ │ auth/     │→ │ agents/    │→ │ tools/           │   │
│  │ routers  │  │ JWT+bcrypt│  │ create_    │  │ Open-Meteo       │   │
│  │          │  │           │  │ agent      │  │ Nominatim/Wikimedia│ │
│  └──────────┘  └───────────┘  │ (LangChain │  └──────────────────┘   │
│                               │  v1)       │                           │
│  ┌──────────────┐             └─────┬─────┘                           │
│  │ services/    │  ← CRUD          │  herramientas + RAG            │
│  └──────────────┘             ┌─────▼─────────┐                     │
│                               │ rag/          │                     │
│                               │ ingest, chunk │                     │
│                               │ vectorstore,  │                     │
│                               │ retriever     │                     │
│                               └───────┬───────┘                     │
│                               ┌───────▼────────┐                    │
│                               │ memory/        │  PostgresSaver      │
│                               │ thread_id      │  (checkpointer)     │
│                               └───────┬────────┘                    │
└───────────────────────────────────────┼───────────────────────────────┘
                                        │  DATABASE_URL (psycopg)
                        ┌───────────────▼─────────────────┐
                        │  Neon Postgres (free)          │
                        │  users, conversations, messages, │
                        │  documents, tourism_chunks      │
                        │  (pgvector + HNSW),             │
                        │  checkpoints, checkpoint_writes │
                        │  (LangGraph)                    │
                        └─────────────────────────────────┘
```

### 3.1 Flujo de una pregunta (caso completo)

1. Frontend envía `POST /api/conversations/{id}/messages` con `{content}` y el `Authorization: Bearer <jwt>`.
2. Backend valida el token, resuelve `user_id`, carga la conversación y **verifica que le pertenezca** (si no, 404/403 → ningún usuario ve conversaciones ajenas).
3. Backend calcula el `thread_id` de la conversación (UUID estable guardado en la fila) y llama al agente con `config={"configurable": {"thread_id": ...}}`.
4. El agente:
   - decide si necesita RAG → llama a la herramienta `buscar_documentos` (retriever con filtro geográfico);
   - decide si necesita clima → llama a `consultar_clima`;
   - decide si necesita lugares → llama a `buscar_lugares`.
5. LangGraph persiste el checkpoint en Postgres **en cada superpaso** (memoria real, no RAM).
6. El agente responde con texto estructurado + las fuentes usadas (documento, chunk, categoría, ubicación).
7. Backend guarda el mensaje del usuario y el mensaje del asistente en `messages` (con `sources` en JSONB) y devuelve la respuesta al frontend.

### 3.2 Recuperación con alcance progresivo (requisito 6.3)

El retriever intenta, en orden, y **declara el alcance usado en la respuesta**:

| Intento | Filtro | Condición |
|---------|--------|-----------|
| 1 | `country + region + city` | Hay chunks para la ciudad |
| 2 | `country + region` | No hay, pero sí a nivel región |
| 3 | `country` | No hay, pero sí a nivel país |
| 4 | Sin filtro, top-k global | No hay nada del país |

La respuesta incluye una línea de alcance, p. ej. *"La información recuperada corresponde a la región de Manabí (Ecuador); no hay documentos cargados para la ciudad de Portoviejo."* Esto evita que el modelo invente datos de la ciudad.

---

## 4. Modelo de datos

```sql
users            (id uuid PK, email UNIQUE, username UNIQUE, password_hash, full_name,
                   created_at, is_active)
destinations     (id, country_code, country, region, city, lat, lon, source)
                  UNIQUE(country_code, region, city)
conversations    (id uuid PK, user_id FK, thread_id UNIQUE, title, country_code,
                   country, region, city, created_at, updated_at, last_message_at)
messages         (id uuid PK, conversation_id FK, user_id FK, role, content,
                   sources JSONB, tool_trace JSONB, created_at, seq)
documents        (id uuid PK, filename, original_filename, title, country_code,
                   country, region, city, category, language, source,
                   sha256 UNIQUE, chunk_count, uploaded_by FK, created_at, status)
tourism_chunks   (id uuid PK, document_id FK, content, embedding vector(768),
                   country_code, country, region, city, category, language,
                   doc_name, source, chunk_index, created_at)
                   INDEX USING hnsw (embedding vector_cosine_ops)
                   INDEX ON (country_code, region, city)
                   INDEX ON (document_id)
checkpoints / checkpoint_writes  → las crea langgraph-checkpoint-postgres
```

### 4.1 Relaciones usuario ↔ conversación ↔ thread_id ↔ memoria

- `users.id` → `conversations.user_id` (1:N).
- `conversations.thread_id` (UUID) **es** la clave de hilo de LangGraph: es el `thread_id` que se pasa en `configurable`.
- Los checkpoints se almacenan en las tablas de LangGraph con ese `thread_id` como clave primaria lógica; el estado del agente (incluido `messages`) vive ahí.
- **Aislamiento:** el `thread_id` se genera a partir del usuario + uuid4, nunca es predecible ni compartido. Antes de invocar al agente el backend valida `conversations.user_id == usuario_autenticado`; sin esa comprobación, un `thread_id` adivinado daría acceso a la memoria de otro usuario.
- El historial visible en la UI se lee de la tabla `messages` (historial canónico y consultable por SQL); el checkpoint es la memoria de trabajo del agente. Ambos se respaldan en la misma BD, así que sobreviven a un reinicio del backend.

---

## 5. Chunking (justificado, no arbitrario)

| Parámetro | Valor | Justificación |
|-----------|-------|---------------|
| `chunk_size` | **1 000 caracteres** (~250–300 tokens) | Cabe de sobra en el límite de 2 048 tokens de `gemini-embedding-001`; un fragmento cabe en el prompt sin recortar. Los documentos Tourist PDF suelen tener párrafos de 400–900 caracteres |
| `chunk_overlap` | **200 caracteres** (20 %) | Un solapamiento del 20 % garantiza que una frase que cae justo en el corte siga presente en el fragmento siguiente, sin duplicar contexto masivamente |
| Separador | `\n\n` primero, luego párrafo, luego frase | `RecursiveCharacterTextSplitter` respeta los límites naturales del documento: la información turística suele estar en párrafos con título (p. ej. "Museo X", "Gastronomía") |
| Metadatos | país, región, ciudad, categoría, idioma, nombre del documento, fuente, fecha | Obligatorios para el filtrado geográfico y para mostrar las fuentes |

Los parámetros quedan en variables de entorno (`RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`) para poder ajustarlos sin tocar código, tal como pide el requisito 6.2.

---

## 6. Estructura de carpetas

```
GLOBEGUIDE-AI/
├── frontend/                          # SPA React + Vite + TypeScript + Tailwind v4
│   ├── src/
│   │   ├── components/
│   │   │   ├── chat/                  # MessageBubble.tsx, ChatInput.tsx, SourceList.tsx,
│   │   │   │                          # TypingIndicator.tsx, ScopeBadge.tsx
│   │   │   ├── layout/                # AppSidebar.tsx, TopBar.tsx, MobileNav.tsx, ProtectedRoute.tsx
│   │   │   ├── destination/           # CountrySelect.tsx, RegionSelect.tsx, CitySelect.tsx
│   │   │   ├── documents/             # UploadZone.tsx, DocumentTable.tsx, DocumentBadge.tsx
│   │   │   └── ui/                    # Button.tsx, Input.tsx, Select.tsx, Card.tsx,
│   │   │                              # Modal.tsx, Spinner.tsx, Toast.tsx, EmptyState.tsx
│   │   ├── pages/                     # Home.tsx, Login.tsx, Register.tsx, Dashboard.tsx,
│   │   │                              # Chat.tsx, Conversations.tsx, DestinationPicker.tsx,
│   │   │                              # Documents.tsx, Profile.tsx, NotFound.tsx
│   │   ├── layouts/                   # AuthLayout.tsx, DashboardLayout.tsx
│   │   ├── services/                  # apiClient.ts, authService.ts, conversationService.ts,
│   │   │                              # chatService.ts, documentService.ts, destinationService.ts
│   │   ├── stores/                    # authStore.ts (zustand), destinationStore.ts
│   │   ├── hooks/                     # useAuth.ts, useConversations.ts, useChat.ts,
│   │   │                              # useDestination.ts, useDocuments.ts, useDebounce.ts
│   │   ├── types/                     # api.ts (User, Conversation, Message, Source, Document),
│   │   │                              # enums.ts, env.d.ts (tipos de import.meta.env)
│   │   ├── utils/                     # storage.ts, formatters.ts, constants.ts, validators.ts
│   │   ├── router/                    # AppRouter.tsx (rutas + guardas de autenticación)
│   │   ├── assets/                    # logo.svg, ilustraciones, favicon
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css                  # @import "tailwindcss" + @theme (tokens del diseño)
│   ├── public/
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json                  # strict, bundler, noUncheckedIndexedAccess…
│   ├── tsconfig.node.json             # configuración para vite.config.ts
│   ├── vite.config.ts                 # plugin react + @tailwindcss/vite + alias @/*
│   ├── eslint.config.js               # ESLint 10 flat config
│   ├── .prettierrc
│   └── vercel.json                    # rewrite SPA → index.html
│
├── backend/                           # API FastAPI
│   ├── app/
│   │   ├── agents/
│   │   │   ├── tourist_agent.py       # create_agent + herramientas + system prompt
│   │   │   ├── prompts.py             # prompt de sistema del guía turístico
│   │   │   └── context.py             # inyección del contexto geográfico en el prompt
│   │   ├── api/
│   │   │   ├── deps.py                # get_db, get_current_user, require_admin
│   │   │   ├── router.py              # include_router de todos los routers
│   │   │   └── routes/
│   │   │       ├── auth.py            # register, login, logout, me
│   │   │       ├── conversations.py   # CRUD de conversaciones
│   │   │       ├── chat.py            # envío de mensajes al agente
│   │   │       ├── documents.py       # carga, listado, borrado
│   │   │       ├── destinations.py    # catálogo geográfico
│   │   │       └── health.py
│   │   ├── rag/
│   │   │   ├── embeddings.py          # instancia de embeddings + dimensionality
│   │   │   ├── vectorstore.py         # PGVector + colección tourism
│   │   │   ├── splitters.py           # RecursiveCharacterTextSplitter
│   │   │   ├── loaders.py             # extracción PDF/TXT + limpieza
│   │   │   ├── ingest.py              # pipeline de indexación
│   │   │   └── retriever.py           # retriever con filtro geográfico progresivo
│   │   ├── tools/
│   │   │   ├── weather.py             # Open-Meteo
│   │   │   ├── geo.py                 # Nominatim / Open-Meteo geocoding
│   │   │   ├── places.py              # Wikimedia
│   │   │   └── registry.py            # lista de herramientas del agente
│   │   ├── memory/
│   │   │   ├── checkpointer.py        # PostgresSaver + setup()
│   │   │   └── threads.py             # thread_id <-> conversation_id
│   │   ├── database/
│   │   │   ├── base.py                # Base declarative
│   │   │   ├── session.py             # engine + SessionLocal
│   │   │   └── init_db.py             # creación de tablas + pgvector + índices
│   │   ├── auth/
│   │   │   ├── password.py            # hash/verify bcrypt
│   │   │   ├── tokens.py              # create/decode JWT
│   │   │   └── dependencies.py        # get_current_user
│   │   ├── models/                    # ORM: user, conversation, message, document
│   │   ├── schemas/                   # Pydantic: request/response
│   │   ├── services/                  # lógica de negocio por entidad
│   │   ├── core/
│   │   │   ├── config.py              # Settings (env vars)
│   │   │   ├── logging.py
│   │   │   ├── exceptions.py
│   │   │   └── security.py            # CORS, límites, validación de archivos
│   │   └── main.py                    # FastAPI app, middlewares, router
│   ├── tests/                         # pytest (auth, rag, tools, memory, aislamiento)
│   ├── scripts/
│   │   ├── seed_destinations.py       # carga inicial del catálogo geográfico
│   │   └── ingest_sample_docs.py      # documentos turísticos de ejemplo
│   ├── .env.example
│   ├── Dockerfile
│   ├── requirements.txt
│   └── render.yaml
│
├── database/
│   └── schema.sql                     # DDL completo (1 archivo, no carpeta)
├── docs/                              # documentación por fase
├── scripts/                           # utilidades de despliegue
├── .gitignore
└── README.md
```

### 6.1 Modificaciones respecto a la estructura propuesta y sus motivos

1. **`database/schema.sql` como archivo único en vez de carpeta.** La estructura propuesta usaba `database/schema.sql/` (carpeta) para un solo DDL. Un archivo es más simple de aplicar (`psql -f schema.sql`) y de versionar.
2. **`app/schemas/` separado de `app/models/`.** `models/` = ORM SQLAlchemy (persistencia), `schemas/` = Pydantic (contrato HTTP). Mezclarlos genera acoplamiento entre la API y la tabla.
3. **`app/core/security.py` y `app/core/config.py` separados.** Permite que `config.py` sea importable sin dependencias pesadas (útil en tests y scripts).
4. **`app/services/`** para la lógica de negocio, dejando `api/routes/` solo con HTTP (validación, serialización, códigos de estado).
5. **`backend/tests/`** dentro del backend: los tests importan el paquete `app` con el mismo `PYTHONPATH` que el servidor.
6. **`backend/scripts/`** para la carga inicial de destinos y documentos de ejemplo: son tareas de mantenimiento, no parte de la API.
7. **`frontend/vercel.json`** añadido: sin el rewrite, las rutas de React Router dan 404 al recargar.
8. **`backend/render.yaml`** añadido: declarativo para el despliegue en Render (build, start, variables).
9. **Frontend en TypeScript** (decisión del usuario): se sustituyen los `.jsx` por `.tsx`/`.ts`, se añade `src/types/` con los tipos del contrato de la API, `tsconfig.json`, `tsconfig.node.json`, `eslint.config.js` y `.prettierrc`.
10. **`src/stores/` en lugar de `src/context/`.** Con `zustand` el estado global (sesión y destino geográfico) vive en stores tipados; `context/` queda reservado para contextos propios de React. Es menos código, menos Providers anidados y mejor tipado.
11. **Sin `tailwind.config.js` ni `postcss.config.js`.** Tailwind v4 se configura con el plugin `@tailwindcss/vite` y tokens `@theme` dentro de `src/index.css`.
12. **`src/hooks/` y `src/services/` separados.** Los hooks orquestan datos y estado de UI; los servicios son la única capa que conoce las rutas HTTP. Así, cambiar un endpoint obliga a tocar un solo archivo.

---

## 7. Contrato de la API REST (resumen)

Todas las rutas bajo `/api`. Autenticación: `Authorization: Bearer <jwt>`.
Respuesta de error estándar: `{"detail": "...", "code": "..."}`.

### Autenticación
| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| POST | `/api/auth/register` | `{email, username, password, full_name?}` | `201 {user, access_token, token_type}` |
| POST | `/api/auth/login` | `{email, password}` | `200 {user, access_token, token_type}` |
| POST | `/api/auth/logout` | — | `200 {ok:true}` (el cliente borra el token) |
| GET | `/api/auth/me` | — | `200 {user}` |

### Destinos
| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| GET | `/api/destinations/countries` | — | `200 [{code, name}]` |
| GET | `/api/destinations/regions` | `?country=EC` | `200 [{name}]` |
| GET | `/api/destinations/cities` | `?country=EC&region=Manabí` | `200 [{name, lat, lon}]` |
| GET | `/api/destinations/search` | `?q=Portoviejo` | `200 [{label, lat, lon, country_code}]` (Nominatim) |

### Conversaciones
| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| GET | `/api/conversations` | — | `200 [Conversation]` (solo del usuario) |
| POST | `/api/conversations` | `{title?, country_code?, country?, region?, city?}` | `201 {id, thread_id, ...}` |
| GET | `/api/conversations/{id}` | — | `200 {conversation, messages[]}` |
| PATCH | `/api/conversations/{id}` | `{title}` | `200 {conversation}` (renombrar) |
| DELETE | `/api/conversations/{id}` | — | `204` |
| GET | `/api/conversations/{id}/messages` | — | `200 [Message]` |

### Chat
| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| POST | `/api/conversations/{id}/messages` | `{content}` | `200 {message, sources[], scope, thread_id}` |

### Documentos
| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| POST | `/api/documents` | multipart: `file`, `country_code`, `country`, `region`, `city`, `category`, `language` | `201 {document, chunks_created}` |
| GET | `/api/documents` | `?country_code=&category=` | `200 [Document]` |
| GET | `/api/documents/{id}` | — | `200 {document, chunks[]}` (verifica metadatos y embeddings) |
| DELETE | `/api/documents/{id}` | — | `204` (borra documento y sus vectores) |

### Salud
| Método | Ruta | Salida |
|--------|------|--------|
| GET | `/api/health` | `{status, db, llm, vector_store}` |

Cada endpoint se implementará y se probará en las fases 3, 5, 6 y 11. No se documenta ningún endpoint que no exista en el código.

---

## 8. Variables de entorno

### Backend (`backend/.env`)
```
DATABASE_URL=postgresql://neondb_owner:<password>@ep-noisy-dust-b6s6oxfq.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require
DATABASE_URL_POOLED=postgresql://neondb_owner:<password>@ep-noisy-dust-b6s6oxfq-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require
GOOGLE_API_KEY=<clave de AI Studio>   # solo backend, nunca en el frontend
LLM_PROVIDER=gemini                   # gemini | ollama
LLM_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIMENSIONS=768
SECRET_KEY=<>=32 caracteres>           # firma JWT
ACCESS_TOKEN_EXPIRE_MINUTES=1440
RAG_CHUNK_SIZE=1000
RAG_CHUNK_OVERLAP=200
RAG_TOP_K=6
CORS_ORIGINS=http://localhost:5173,https://<tu-frontend>.vercel.app
MAX_UPLOAD_MB=10
```

**Dos URLs de Neon para dos propósitos distintos:**

| Variable | Host | Uso |
|----------|------|-----|
| `DATABASE_URL` | `ep-noisy-dust-b6s6oxfq...` (conexión directa) | **La que usa la aplicación.** El driver `psycopg` abre una sesión real y persistente; es lo que necesita el checkpointer de LangGraph, que usa transacciones y bloqueos consultivos. |
| `DATABASE_URL_POOLED` | `ep-noisy-dust-b6s6oxfq-pooler...` (pooler de Neon) | Para el **servidor de producción en Render**, donde las conexiones son efímeras y sin estado. El pooler mantiene un número fijo de conexiones reales tras el pooler de Neon, lo que reduce el número de conexiones al proyecto. |

La diferencia no es cosmética: el pooler de Neon no admite cursores del lado del servidor fuera de una transacción, algo que algunos ORM aprovechan. Por eso la app usa la URL directa y el pooler queda documentado como opción para el despliegue serverless.

> `.env` **nunca** se sube a Git. Está en `.gitignore` desde el primer commit y solo se versiona `.env.example` con valores de relleno.

### Frontend (`frontend/.env`)
```
VITE_API_URL=http://localhost:8000
```
El frontend **nunca** ve claves de IA: todas las llamadas al modelo pasan por el backend.

En TypeScript las variables de entorno se declaran en `src/types/env.d.ts` para que `import.meta.env.VITE_API_URL` sea `string` y no `string | undefined`:

```ts
interface ImportMetaEnv {
  readonly VITE_API_URL: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
```

Con `VITE_` como prefijo, Vite solo expone al bundle las variables marcadas; cualquier otra clave del `.env` queda fuera del JavaScript que descarga el navegador.

---

## 9. Endpoints REST de librerías vs. de la aplicación

Regla aplicada en todo el proyecto: **no se documenta ningún endpoint que no esté implementado y probado**. Los servicios externos (Open-Meteo, Nominatim, Wikimedia) se consumen desde el backend como *herramientas* del agente, envueltas en funciones Python propias con validación de entrada, timeout y manejo de error; no se exponen como endpoints públicos de nuestra API.

---

## 10. Plan de fases (12 pasos) con entregable y comprobación

| Fase | Objetivo | Entregable | Comprobación |
|------|----------|-----------|--------------|
| 1 | Arquitectura | Este documento | Aprobación del usuario |
| 2 | Entorno | venv, `.env`, requirements, estructura de carpetas, DB de Neon creada | `uvicorn` arranca, `/api/health` responde |
| 3 | Backend FastAPI | `main.py`, routers base, CORS, health, docker/requirements | `curl /api/health` |
| 4 | Agente LangChain | `create_agent`, prompt de sistema, herramientas registradas | Test que invoca al agente |
| 5 | DB + autenticación | Modelos ORM, migración, JWT, bcrypt, rutas de auth | `pytest tests/test_auth.py` |
| 6 | RAG | Ingesta PDF/TXT, chunking, pgvector, retriever con filtros | Test de ingesta + recuperación |
| 7 | Herramientas | Clima, lugares, geocodificación | Test con llamadas reales (con red) |
| 8 | Memoria | `PostgresSaver`, `thread_id`, mensajes | Test: reiniciar backend y recuperar contexto |
| 9 | Frontend | Vistas, componentes, router y stores en **TypeScript** | `npm run build` (incluye `tsc --noEmit`) sin errores |
| 10 | Integración | Cliente HTTP tipado, CORS, token, manejo de errores | E2E manual + `npm run dev` |
| 11 | Pruebas | Suite pytest + pruebas manuales de los 16 puntos | Informe de evidencias |
| 12 | Despliegue | Vercel + Render + variables + URL pública | URL abierta y probada |

---

## 11. Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|--------|---------|------------|
| Cuota diaria del free tier de Gemini (RPD por proyecto) | Errores 429 en demostraciones | Cachear embeddings, reintentos con backoff, mensajes claros al usuario y provider Ollama como respaldo |
| Neon compute a 0 → conexiones cortadas | Errores intermitentes | `pool_pre_ping=True`, `pool_recycle`, reintentos |
| Render duerme el backend | Primer request lento (~1 min) | Ping desde el frontend al montar + pantalla de carga |
| Vercel Hobby no comercial | No se puede usar comercialmente | Documentado en README; alternativa: Cloudflare Pages (sin restricción comercial) |
| PDF con tablas o dos columnas | Texto mal extraído | `pypdf` con extracción por layout + fallback; los documentos de ejemplo en Markdown/TXT son limpios |
| Filtrado geográfico demasiado estricto | "No hay información" cuando sí la hay | Fallback progresivo por región/país/global, con alcance declarado |
| Cambios de API de LangChain | Código obsoleto | Versiones fijadas en `requirements.txt` y verificadas contra la documentación oficial vigente (LangChain 1.5 / LangGraph 1.2) |

---

## 12. Decisiones pendientes y estado actual

**Verificado con credenciales y servicios reales (no asumido):**

| Comprobación | Resultado |
|--------------|-----------|
| Conexión a Neon | ✅ PostgreSQL 18.7, base `neondb`, región `sa-east-1` |
| `pgvector` | ✅ Activada, versión **0.8.7** en el servidor |
| Tablas de checkpoints LangGraph | ✅ Creadas: `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` |
| Escritura y lectura de checkpoint | ✅ Guardado y recuperado con `thread_id` propio |
| Clave de Gemini | ✅ Responde; 67 modelos visibles |
| Modelo `gemini-3.5-flash-lite` | ✅ Completa un turno invocando una herramienta |
| Embeddings `gemini-embedding-2` | ✅ 768 dimensiones, norma 1.0000 (ya normalizado) |
| Dependencias del backend | ✅ 30 paquetes resueltos sin conflictos |
| Dependencias del frontend | ✅ 303 paquetes, TypeScript compila en modo estricto |
| Build de producción frontend | ✅ 2694 módulos, bundle en `dist/` (~500 kB, 157 kB gzip) |

> **Estado final (10/12/2026):** las 12 fases están implementadas y
> verificadas. La suite completa tiene **84 pruebas** y el frontend compila sin
> errores de tipos. El informe final está en
> [`informe-final.md`](informe-final.md).

**Decisiones ya resueltas:**

1. **Lenguaje:** frontend en **TypeScript** (tu indicación), backend en **Python** (exigido por el enunciado: FastAPI, LangChain, LangChain Community, LangGraph). TypeScript fijado en **6.0.3** por compatibilidad con `typescript-eslint`; el código queda listo para migrar a TS 7 con el alias oficial.
2. **LLM:** `gemini-3.5-flash-lite` (gratuito y probado). `gemini-2.5-flash-lite` queda descartado: la API responde 404 para cuentas nuevas.
3. **Embeddings:** `gemini-embedding-2` a 768 dimensiones (gratuito, probado, ya normalizado).
4. **`pgvector` cliente fijado en `0.3.6`:** `langchain-postgres` 0.0.19 declara `pgvector<0.4,>=0.2.5`. La versión del *servidor* (0.8.7) es independiente de la del *cliente Python*: el adaptador solo serializa vectores y genera operadores que el servidor ya soporta.

**Dos detalles de la librería que conviene conocer (detectados al probar, no al leer):**

- `PostgresSaver.put()` hace `configurable.pop("checkpoint_ns")` **sin valor por defecto**, mientras que `get_tuple()` sí lo tolera con `.get("checkpoint_ns", "")`. Al usar el saver directamente hay que enviar siempre `checkpoint_ns`. LangGraph lo gestiona solo cuando el agente invoca al grafo, pero el módulo `memory/` lo normaliza explícitamente para no depender de ese detalle interno.
- `put()` exige `channel_values` en el diccionario del checkpoint; sin esa clave falla con `KeyError`.

**Pendiente de ti (bloquea solo la URL pública, no el desarrollo):**

5. **Cuentas de despliegue:** Vercel (frontend) y Render (backend). La
   configuración ya está en `vercel.json` y `render.yaml`; los pasos y las
   variables están en [`09-despliegue.md`](09-despliegue.md). Cloudflare Pages
   sigue siendo la alternativa sin la restricción de «solo uso personal» de
   Vercel Hobby.

> **Nota de seguridad:** las credenciales viajaron por el chat. Antes de entregar el proyecto, conviene rotar la contraseña de la base de datos y la clave de Gemini en los paneles de Neon y Google AI Studio, y regenerar `SECRET_KEY`. `backend/.env` está en `.gitignore` desde el primer commit (verificado: 39 archivos versionados, ningún secreto en el índice).
