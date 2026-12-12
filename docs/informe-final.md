# GlobeGuide AI — Informe final

**Asistente turístico inteligente con RAG, memoria persistente y herramientas
externas.** Proyecto académico desarrollado en 12 fases, verificado contra
servicios reales.

**Fecha:** 10 de diciembre de 2026

**Repositorio:** <https://github.com/Kledydev/practica3>

**Stack:** FastAPI · LangChain v1 · LangGraph · PostgreSQL 18 + pgvector ·
Gemini · React 19 + TypeScript 6 + Vite 8 + Tailwind 4

---

## Enlaces de entrega

| Recurso | Enlace |
|---------|--------|
| **Repositorio** | <https://github.com/Kledydev/practica3> |
| **Aplicación** | <https://frontend-alpha-lac-70.vercel.app> |
| **API (documentación)** | <https://globeguide-api.onrender.com/docs> |
| **Vídeo de demostración** | Pendiente de grabar |

> Estos enlaces son los que debe revisar el docente. El código y este
> informe están en el repositorio; la aplicación se publica en Vercel
> (frontend) y Render (backend); el vídeo recorre el flujo completo en
> 4–6 minutos.

---

## 1. Resumen ejecutivo

GlobeGuide AI es un guía turístico digital que conversa con el usuario sobre un
destino concreto. El usuario elige **país → región → ciudad** (o busca
cualquier lugar del mundo) y el agente responde combinando tres orígenes de
información que nunca mezcla sin declararlo:

1. **Documentos** de una base de conocimientos vectorial (RAG con pgvector).
2. **Herramientas externas** en vivo: clima (Open-Meteo), lugares (Wikipedia) y
   geocodificación (Open-Meteo + Nominatim).
3. **Recomendaciones generales** del propio modelo, presentadas como tales.

Cada conversación conserva su historial visible y su memoria de trabajo en
Neon, de modo que el contexto sobrevive a recargas de la página y a reinicios
del backend. Las conversaciones están aisladas por `user_id`.

**Estado:** las 12 fases están implementadas. La suite tiene **90 pruebas**
(81 locales + 9 con red) y todas pasan. El frontend compila sin errores de
tipos. La configuración de despliegue está lista; la URL pública y el vídeo de
demostración son los entregables que dependen de las cuentas y la grabación
del autor.

---

## 2. Las 12 fases

| Fase | Entregable | Estado | Evidencia |
|------|------------|--------|-----------|
| 1 | Análisis, stack verificado y arquitectura | ✅ | [`01-arquitectura.md`](01-arquitectura.md) |
| 2 | Entorno, Neon, pgvector y estructura | ✅ | `scripts/verify_stack.py` |
| 3 | Backend FastAPI, CORS, errores y health | ✅ | [`02-backend-fastapi.md`](02-backend-fastapi.md) |
| 4 | Agente LangChain con prompt y herramientas | ✅ | [`03-agente-turistico.md`](03-agente-turistico.md) |
| 5 | Modelos ORM, JWT/bcrypt y catálogo | ✅ | [`04-autenticacion-y-modelos.md`](04-autenticacion-y-modelos.md) |
| 6 | RAG: ingesta, chunking, embeddings y pgvector | ✅ | [`05-rag.md`](05-rag.md) |
| 7 | Clima, lugares y geocodificación | ✅ | [`06-herramientas.md`](06-herramientas.md) |
| 8 | Memoria `PostgresSaver` y chat persistente | ✅ | [`07-memoria.md`](07-memoria.md) |
| 9 | Frontend TypeScript: portada ASCII, rutas, chat y documentos | ✅ | [`08-frontend.md`](08-frontend.md) |
| 10 | Integración tipada, errores y E2E | ✅ | [`10-pruebas.md`](10-pruebas.md) |
| 11 | Suite completa y matriz de evidencias | ✅ | [`10-pruebas.md`](10-pruebas.md) |
| 12 | Docker, Render, Vercel y documentación | ✅ configuración | [`09-despliegue.md`](09-despliegue.md) |

---

## 3. Arquitectura final

```text
┌──────────────────────────────┐
│ Navegador                    │
│ React 19 + TS 6 + Tailwind 4 │
│ TanStack Query · Zustand     │
└──────────────┬───────────────┘
               │ HTTPS + JWT
               ▼
┌──────────────────────────────┐        ┌──────────────────────────────┐
│ FastAPI (uvicorn)            │        │ Servicios externos           │
│ · auth JWT / bcrypt          │───────►│ · Gemini (LLM + embeddings)  │
│ · conversaciones y chat      │        │ · Open-Meteo (clima + geo)   │
│ · documentos y RAG           │        │ · Nominatim/OSM (geo)        │
│ · health real                │        │ · Wikipedia (lugares)        │
└──────────────┬───────────────┘        └──────────────────────────────┘
               │ SQLAlchemy + psycopg
               ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Neon PostgreSQL 18 + pgvector 0.8                                    │
│ users · conversations · messages · documents · tourism_chunks        │
│ checkpoints · checkpoint_blobs · checkpoint_writes                   │
└──────────────────────────────────────────────────────────────────────┘
```

**Toda la persistencia vive en Neon**: usuarios, documentos, vectores,
historial y memoria del agente. Render no necesita disco y puede reiniciarse
sin pérdida de datos.

### 3.1 Flujo de un turno

1. El frontend envía `POST /api/conversations/{id}/messages` con el texto.
2. El backend valida el JWT y que la conversación pertenezca al usuario.
3. Guarda el mensaje del usuario y abre una conexión al checkpointer.
4. El agente recupera el estado del `thread_id` y decide qué herramientas usar:
   `buscar_documentos`, `consultar_clima`, `buscar_lugares`, `buscar_destino`.
5. La respuesta se guarda con sus fuentes y el rastro de herramientas.
6. El frontend invalida la caché y muestra el mensaje, las fuentes y el alcance.

---

## 4. Requisitos y verificación

La matriz completa de los **16 puntos de verificación** está en
[`10-pruebas.md`](10-pruebas.md). Resumen:

| Bloque | Verificación |
|--------|--------------|
| Autenticación | Registro, login, logout, JWT, bcrypt y rutas protegidas |
| Aislamiento | Un usuario no puede leer, escribir ni borrar conversaciones de otro (404) |
| Destinos | Catálogo de 89 destinos + búsqueda externa por nombre |
| Contexto | Persistido en la conversación y reinyectado en el prompt |
| Chat | Historial en `messages` + memoria en checkpoints |
| Fuentes | Documento, herramienta o recomendación, visibles y desplegables |
| Conversaciones | Crear, listar, abrir, renombrar y borrar |
| Agente | LangChain v1 con cuatro herramientas y prompt con reglas anti-invención |
| RAG | Ingesta PDF/TXT/MD, chunking, embeddings, pgvector HNSW y alcance progresivo |
| Documentos | Subida multipart, deduplicación SHA-256, detalle y borrado en cascada |
| Herramientas | Clima, lugares y geocodificación reales, con caché y rate limit |
| Memoria | `PostgresSaver`; recuerda tras una conexión nueva y borra el hilo |
| Seguridad | Hash, validación Pydantic, CORS explícito, secretos fuera de Git |
| Despliegue | Dockerfile, `render.yaml`, `vercel.json` y guía de despliegue |

---

## 5. Verificación real (no simulada)

### 5.1 Servicios comprobados

| Servicio | Comprobación | Resultado |
|----------|--------------|-----------|
| Neon PostgreSQL 18.7 | Conexión, pgvector 0.8.7, tablas e índices | ✅ |
| Gemini | `gemini-3.5-flash-lite` responde y usa herramientas | ✅ |
| Embeddings | `gemini-embedding-2`, 768 dimensiones normalizadas | ✅ |
| Open-Meteo | Clima actual y pronóstico de 3 días | ✅ |
| Nominatim | Geocodificación con 1 req/s y caché | ✅ |
| Wikipedia | Artículos geolocalizados con resumen y URL | ✅ |

### 5.2 Resultados

```text
pytest                 90 passed (81 locales + 9 con red)
pytest -m "not network" 81 passed
pytest -m network        9 passed
npm run build           tsc OK + 3524 modulos, bundle en dist/
```

Scripts de verificación ejecutados con salida real:

- `verify_tools.py`: 13 comprobaciones OK (geocodificación, caché, Wikipedia y
  tool calling).
- `verify_memory.py`: 5 bloques OK (memoria entre conexiones, aislamiento y
  borrado).
- `verify_chat.py`: 22 comprobaciones OK (registro, dos turnos, memoria,
  historial, aislamiento y borrado).

### 5.3 Prueba en navegador

Flujo verificado en Chromium contra el backend y la base reales: portada con
globo ASCII (rotación automática y arrastre), registro, panel, selección de
destino, búsqueda de «Montañita, Ecuador», chat con dos turnos, panel de
fuentes, renombrado, recarga con historial y borrado. Sin errores en la
consola del navegador.

El panel privado se rediseñó y se verificó con datos reales: destino activo,
2 conversaciones, 6 mensajes, 3 documentos y 9 fragmentos; enlaces directos a
cada hilo (`/chat?conversacion=<id>`) y últimos documentos indexados. En
`/perfil` se cambió el nombre y la contraseña de una cuenta temporal, se
comprobó el inicio de sesión con la nueva clave y se eliminó la cuenta al
terminar. La configuración de la cuenta vive en el perfil, no en la
navegación principal.

### 5.4 Capturas de las pruebas

Las capturas se tomaron el **10 de diciembre de 2026** contra Neon, Gemini,
Open-Meteo, Wikipedia y el backend local (`http://localhost:8000`). La cuenta
`docente@globeguide.ai` conserva estas conversaciones en su historial.

**RAG con fuentes.** La pregunta pide un itinerario de tres días. El agente
declara el alcance (`ciudad: Portoviejo, Ecuador`), responde con el documento
«Portoviejo, capital de Manabi» y despliega las **tres fuentes** con su
similitud coseno (0,62 · 0,60 · 0,57).

![RAG: respuesta con alcance y tres fuentes documentales](capturas/01-rag.png)

**Herramienta externa.** La segunda pregunta pide el clima real. El agente
decide llamar a `consultar_clima`, devuelve el pronóstico de Open-Meteo y el
panel muestra una fuente de tipo **Herramienta** (`consultar_clima`), separada
de las fuentes documentales.

![Herramienta: pronóstico de Open-Meteo con su fuente](capturas/02-herramienta.png)

**Historial persistente.** Tras recargar la página, el historial se recupera
del backend y el destino se rehidrata desde la conversación. La barra lateral
muestra dos conversaciones (una nueva vacía y la anterior); al abrir la
anterior se recuperan todos sus mensajes.

![Historial: dos conversaciones y la anterior reabierta tras recargar](capturas/03-historial.png)

**Continuación con memoria.** En la conversación reabierta se pregunta por un
plan bajo techo si llueve. El agente recuerda el itinerario y el pronóstico
anteriores, y responde sin que se le repita el contexto: la memoria del
`thread_id` funciona.

![Continuación: el agente usa el contexto de los turnos anteriores](capturas/04-continuacion.png)

**Aislamiento entre dos usuarios.** El usuario `segundo@globeguide.ai` inicia
sesión y ve su historial vacío, aunque la cuenta docente tiene dos
conversaciones. La API confirma el aislamiento: al pedir la conversación de
otro usuario devuelve `404`, no `403`, para no revelar que existe.

![Segundo usuario: historial propio vacío](capturas/05-otro-usuario.png)

```json
{"detail":"La conversacion no existe.","code":"conversation_not_found"}
```

**Panel y perfil.** El panel reúne el destino activo, métricas reales,
conversaciones recientes con enlace directo a cada hilo y los últimos
documentos indexados. La configuración de la cuenta se concentra en el
perfil, accesible desde la tarjeta inferior de la barra lateral.

![Panel: destino, métricas, hilos recientes y base documental](capturas/06-panel.png)

![Perfil: datos de la cuenta, seguridad y sesión](capturas/07-perfil.png)

---

## 6. Incidencias encontradas y corregidas

La verificación contra servicios reales encontró dos fallos que las pruebas
con dobles no detectaban:

### 6.1 Geocodificación al país equivocado

Open-Meteo devolvía **La Montañita (Colombia)** al buscar «Montañita» con
`country_code=EC`. El agente detectó la incoherencia y no presentó el dato como
válido, pero la herramienta debía resolverlo.

**Corrección:** `geocode()` descarta resultados cuyo país no coincide con el
solicitado y cae al siguiente proveedor; el prompt exige pasar el código de
país en cada consulta de clima o lugares. Verificado: «Montañita» se resuelve
como Santa Elena, Ecuador, y el clima devuelve 26.3 °C.

### 6.2 Ruido de Wikipedia

`generator=geosearch` devolvía como primer resultado un artículo sobre un
asesinato, porque también tiene coordenadas. El agente lo ignoró, pero
aparecía en el panel de fuentes.

**Corrección:** `find_places` descarta títulos de sucesos, batallas, desastres
y anexos, y pide candidatos de más para no quedarse corto. Verificado: los
resultados de Montañita pasan a ser el propio lugar, el Santuario Blanca
Estrella de la Mar, Manglaralto, Olón, Cadeate, etc.

Ambas correcciones tienen prueba unitaria y se volvieron a probar contra la
red.

---

## 7. Decisiones técnicas y por qué

| Decisión | Motivo |
|----------|--------|
| Una sola base Neon para datos, vectores y checkpoints | Render no tiene disco; evita sincronizar tres almacenes |
| Tabla canónica `tourism_chunks` con pgvector | Mantiene la FK al documento y el borrado en cascada |
| Retriever con alcance ciudad → región → país → global | Evita responder «no hay información» cuando sí hay datos del país |
| `PostgresSaver` con conexión por petición | Neon suspende el compute; una conexión global acabaría rota |
| Historial visible separado de los checkpoints | Permite listar/paginar con SQL y cambiar de framework sin migrar la UI |
| Dos proveedores de geocodificación | Open-Meteo es estable; Nominatim entiende direcciones y lugares concretos |
| Rate limit y caché de Nominatim | Cumple la política de OpenStreetMap (1 req/s y UA identificable) |
| Agente obligado a declarar fuentes y alcance | Convierte «no lo sé» en una respuesta útil y verificable |
| Doble proveedor de modelo (Gemini/Ollama) | Permite seguir funcionando si se agota la cuota de Gemini |

---

## 8. Seguridad

- Contraseñas con **bcrypt**; nunca se guardan ni se registran en claro.
- **JWT** firmado con `SECRET_KEY`; los endpoints privados exigen
  `Authorization: Bearer`.
- Validación de entrada con **Pydantic** y tipos estrictos en el frontend.
- **CORS** con lista explícita de orígenes, nunca `*`.
- Validación de archivos por extensión, tamaño y firma SHA-256.
- `.env` en `.gitignore`; solo se versiona `.env.example`.
- El frontend nunca recibe claves de IA.
- Los documentos son compartidos; las conversaciones y la memoria se filtran
  siempre por `user_id`.

> Las credenciales de desarrollo viajaron por chat. Antes de una entrega real
> hay que rotar la contraseña de Neon, la clave de Gemini y `SECRET_KEY`.

---

## 9. Despliegue

La configuración está completa:

| Artefacto | Función |
|-----------|---------|
| `backend/Dockerfile` | Imagen `python:3.12-slim`, usuario no root, `$PORT` |
| `backend/.dockerignore` | Excluye `.venv`, pruebas y `.env` de la imagen |
| `render.yaml` | Blueprint del backend, health check y variables no secretas |
| `frontend/vercel.json` | Build de Vite, rewrite SPA y caché de assets |
| `docs/09-despliegue.md` | Pasos, secretos y comprobaciones posteriores |

**Pendiente:** crear el servicio en Render y el proyecto en Vercel con las
cuentas del autor, definir `DATABASE_URL`, `GOOGLE_API_KEY`, `SECRET_KEY`,
`CORS_ORIGINS` y `VITE_API_URL`, y ejecutar la lista de comprobación. No se
inventa una URL pública que no existe.

---

## 10. Paso a paso: de la instalación al despliegue

Esta sección reproduce el recorrido completo, con los comandos reales y el
resultado esperado en cada etapa. Sirve tanto para corregir la práctica como
para reproducirla desde cero.

### 10.1 Requisitos previos

| Requisito | Versión probada | Nota |
|-----------|-----------------|------|
| Python | 3.12.10 | 3.11 o superior |
| Node.js | 26.13 | 22.12 o superior |
| npm | 11.x | incluido con Node |
| Git | cualquiera reciente | para clonar el repositorio |
| PostgreSQL + pgvector | Neon PostgreSQL 18 + pgvector 0.8.7 | también vale un Postgres local con pgvector |
| Cuentas | Neon, Render y Vercel (planes gratuitos) | solo para el despliegue |

### 10.2 Clonar el repositorio

```powershell
git clone https://github.com/Kledydev/practica3.git
cd practica3
```

### 10.3 Preparar la base de datos (Neon)

1. Crear un proyecto en Neon y copiar la **cadena de conexión directa**
   (`postgresql://...neon.tech/neondb?sslmode=require`).
2. No hace falta ejecutar el esquema a mano: el `lifespan` del backend llama a
   `init_db()`, que activa `pgvector`, crea las tablas, los índices HNSW y las
   tablas del checkpointer de forma idempotente.
3. Guardar la cadena para el paso 10.4.

### 10.4 Instalar y configurar el backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Rellenar `backend/.env` (nunca se versiona):

| Variable | Contenido |
|----------|-----------|
| `DATABASE_URL` | cadena directa de Neon |
| `DATABASE_URL_POOLED` | cadena con `-pooler` (opcional) |
| `GOOGLE_API_KEY` | clave de Google AI Studio |
| `SECRET_KEY` | generar con el comando de abajo, mínimo 32 caracteres |
| `CORS_ORIGINS` | `http://localhost:5173` en local; la URL de Vercel en producción |

Generar la clave de firma:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Arrancar el backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Resultado esperado en el log:

```text
| app.main | Listo. Documentacion interactiva en /docs | Health en /api/health
```

Comprobar la salud real de la pila:

```powershell
curl http://localhost:8000/api/health
```

Debe devolver `status: "ok"` y `database`, `vector_store`, `memory` y `llm` en
`true`. Si `llm` falla, revisar `GOOGLE_API_KEY`.

### 10.5 Cargar la base de conocimientos

```powershell
.\.venv\Scripts\python.exe scripts\ingest_sample_docs.py
```

Salida esperada:

```text
portoviejo.md: ya estaba indexado (sin cambios)
manabi.md: ya estaba indexado (sin cambios)
ecuador.md: ya estaba indexado (sin cambios)
RESULTADO: 3/3 correctos
```

En una base vacía los indexa y genera 3 fragmentos por documento con
`gemini-embedding-2`. Los documentos también se pueden subir desde
**Documentos** en la interfaz.

### 10.6 Instalar y arrancar el frontend

En otra terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

`frontend/.env` solo necesita:

```text
VITE_API_URL=http://localhost:8000
```

La aplicación queda en <http://localhost:5173> y la API en
<http://localhost:8000>. El frontend no contiene ninguna clave de IA.

### 10.7 Verificar localmente

1. Abrir <http://localhost:5173/register> y crear una cuenta.
2. En **Destinos**, elegir país → ciudad (por ejemplo, Portoviejo).
3. En **Chat**, preguntar «¿Qué puedo hacer durante tres días en Portoviejo?».
   Comprobar que la respuesta despliega **Fuentes** con documento y similitud.
4. Preguntar por el clima y comprobar que aparece una fuente de tipo
   **Herramienta** (`consultar_clima`).
5. Recargar la página: el historial y el destino se recuperan del backend.
6. Entrar en **Mi perfil y ajustes** y cambiar el nombre visible.

Ejecutar la suite y el build:

```powershell
cd ..\backend
.\.venv\Scripts\python.exe -m pytest -m "not network"   # 81 passed
.\.venv\Scripts\python.exe -m pytest -m network         # 9 passed
cd ..\frontend
npm run build                                           # tsc + vite
npm run lint                                            # ESLint
```

Resultado real: **90 pruebas** (81 locales + 9 con red), `tsc` sin errores y
build de 3.524 módulos en `dist/`.

### 10.8 Desplegar el backend en Render

1. En Render: **New → Blueprint** y seleccionar el repositorio.
2. Render lee `render.yaml` y crea el servicio Docker con health check
   `/api/health`.
3. Rellenar los secretos marcados `sync: false`:
   `DATABASE_URL`, `DATABASE_URL_POOLED`, `GOOGLE_API_KEY`, `SECRET_KEY` y
   `CORS_ORIGINS` (se puede dejar un marcador y actualizarlo después).
4. Esperar el build y comprobar:

```powershell
curl https://<servicio>.onrender.com/api/health
```

La primera petición tras 15 minutos de inactividad tarda ~1 minuto porque el
plan gratuito duerme el servicio.

### 10.9 Desplegar el frontend en Vercel

1. En Vercel: **Add New → Project** e importar el repositorio.
2. **Root Directory:** `frontend`.
3. Framework: Vite (lo detecta `vercel.json`).
4. Variable de entorno: `VITE_API_URL=https://<servicio>.onrender.com`.
5. **Deploy**. El rewrite de `vercel.json` permite recargar `/chat` o
   `/perfil` sin 404.

### 10.10 Cerrar el círculo y comprobar la URL pública

1. Copiar la URL de Vercel en `CORS_ORIGINS` del backend y redesplegar.
2. Abrir la URL pública y comprobar:
   - portada y globo ASCII;
   - registro e inicio de sesión;
   - panel con métricas y perfil;
   - chat con fuentes RAG y con una herramienta;
   - recarga con historial;
   - un segundo usuario con historial propio vacío.
3. Guardar la URL, el usuario de prueba y el vídeo para el texto de la
   entrega.

**Variables de entorno requeridas (sin valores):** `DATABASE_URL`,
`DATABASE_URL_POOLED`, `GOOGLE_API_KEY`, `SECRET_KEY`, `CORS_ORIGINS`,
`LLM_PROVIDER`, `LLM_MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`,
`RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_TOP_K`, `RAG_MAX_DISTANCE`,
`RAG_EMBED_BATCH_SIZE`, `MAX_UPLOAD_MB` y, en el frontend, `VITE_API_URL`.

---

## 11. Límites conocidos y trabajo futuro

### 11.1 Alucinaciones

El prompt prohíbe inventar horarios, precios, direcciones y coordenadas, y
obliga a declarar si un dato viene de un documento, de una herramienta o es
una recomendación general. Aun así, el modelo puede equivocarse al generalizar
o al interpretar un fragmento ambiguo. Mitigaciones aplicadas: citas con
documento y similitud, alcance geográfico explícito, herramientas que
devuelven datos verificables y pruebas que comprueban que el agente cita lo
recuperado. Lo que no puede garantizar el sistema es que un documento de
terceros sea correcto: la revisión humana sigue siendo necesaria.

### 11.2 Costos

- **Gemini:** cada turno consume tokens del modelo y cada consulta RAG genera
  un embedding. La suite con red consume cuota; por eso las pruebas locales se
  ejecutan con `-m "not network"`.
- **Render Free:** el servicio se duerme a los 15 minutos; no tiene costo,
  pero la primera petición tarda ~1 minuto.
- **Neon Free:** 1 GB de almacenamiento. Los documentos y los checkpoints
  comparten la misma base, así que conviene borrar conversaciones y documentos
  de prueba.
- **Vercel Hobby:** suficiente para estáticos; no ejecuta el backend.

### 11.3 Latencia

- Un turno normal tarda **2–5 s** (LLM + RAG + herramienta). El frontend
  muestra «El guía está consultando sus fuentes...».
- La primera consulta tras arrancar puede tardar más por la inicialización del
  modelo y la conexión a Neon.
- Nominatim limita a 1 petición por segundo; la caché evita repetir consultas.
- Render Free añade ~1 minuto de arranque tras la inactividad. El ping de la
  SPA al montar reduce la espera, pero no la elimina.

### 11.4 Otros límites

1. **Sin resumen automático de conversaciones largas:** el historial completo
   se envía al modelo. Una ventana deslizante o un resumen periódico sería la
   siguiente mejora.
2. **Caché de geocodificación por proceso:** con varios workers se repiten
   algunas consultas; una caché compartida en Postgres la resolvería.
3. **Sin pruebas de navegador automatizadas:** la verificación E2E usa
   `TestClient` y una pasada manual en Chromium; Playwright queda pendiente.
4. **Sin paginación de mensajes:** una conversación muy larga se carga entera.
5. **Token en `localStorage`:** práctico para una SPA; una cookie `HttpOnly`
   sería más resistente a XSS.
6. **Filtro de Wikipedia heurístico:** descarta títulos de sucesos por prefijo.
   Una clasificación por Wikidata (`instance of`) sería más precisa.

---

## 12. Conclusión

El proyecto cumple los objetivos de la práctica: un agente turístico real, con
RAG sobre documentos propios, herramientas externas verificadas, memoria
persistente, aislamiento por usuario y una interfaz completa en TypeScript.
Las decisiones están documentadas con sus límites, y las pruebas distinguen lo
que se verificó contra servicios reales de lo que se simuló.

El único entregable que queda fuera del repositorio es la publicación en una
URL pública, que requiere las cuentas de Render y Vercel. Todo lo demás está
listo para desplegarse siguiendo [`09-despliegue.md`](09-despliegue.md).
