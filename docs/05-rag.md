# GlobeGuide AI — FASE 6: RAG sobre pgvector

> Estado: **completada y verificada** contra Neon y la API real de Gemini.
> Fecha: 2026-12-08

---

## 1. Objetivo de la fase

Construir la base de conocimientos del agente:

- cargar documentos **PDF, TXT y Markdown**;
- extraer y limpiar el texto;
- partirlo en fragmentos con tamaño justificado;
- generar embeddings reales con `gemini-embedding-2` (768 dimensiones);
- persistirlos en **PostgreSQL + pgvector** con índice HNSW;
- recuperarlos con **filtros geográficos progresivos**;
- exponer la carga y consulta mediante una API autenticada;
- devolver al frontend **fuentes RAG** con documento, ubicación, categoría y
  similitud.

---

## 2. Archivos creados

### Modelos y esquema

| Archivo | Responsabilidad |
|---------|-----------------|
| `app/models/document.py` | ORM `Document`: metadatos, SHA-256, estado y recuento de fragmentos |
| `app/models/tourism_chunk.py` | ORM `TourismChunk`: texto, `vector(768)` y metadatos geográficos |
| `app/database/init_db.py` | Crea tablas e índices HNSW/geográficos de forma idempotente |

### Pipeline RAG

| Archivo | Responsabilidad |
|---------|-----------------|
| `app/rag/loaders.py` | Extracción PDF/TXT/MD, limpieza, SHA-256 y validación de firma |
| `app/rag/splitters.py` | `RecursiveCharacterTextSplitter` con 1.000/200 caracteres |
| `app/rag/embeddings.py` | Embeddings en lotes, validación de dimensiones y normalización |
| `app/rag/vectorstore.py` | Inserción y búsqueda por distancia coseno en `tourism_chunks` |
| `app/rag/retriever.py` | Fallback ciudad → región → país → global |
| `app/rag/ingest.py` | Pipeline transaccional archivo → documento indexado |
| `app/tools/documents.py` | Herramienta `buscar_documentos` y parser de fuentes RAG |

### API y pruebas

| Archivo | Responsabilidad |
|---------|-----------------|
| `app/schemas/document.py` | Contrato Pydantic de documentos y fragmentos |
| `app/services/document_service.py` | Listado, detalle, borrado y estadísticas |
| `app/api/routes/documents.py` | Subida, listado, detalle, estadísticas y borrado |
| `tests/test_rag.py` | 18 pruebas del pipeline y del retriever |
| `tests/test_documents.py` | 5 pruebas del contrato HTTP y del borrado en cascada |
| `scripts/verify_rag.py` | Verificación real de extremo a extremo |
| `scripts/ingest_sample_docs.py` | Carga de los documentos de ejemplo |
| `backend/sample_docs/` | Tres documentos de ejemplo (ciudad, región y país) |

---

## 3. Modelo de datos

La tabla canónica es `tourism_chunks`, ya definida en `database/schema.sql`.
Se eligió esta tabla frente a las tablas internas de `langchain-postgres`
(`langchain_pg_embedding`) por tres motivos:

1. **Clave foránea real** a `documents`: al borrar un documento, sus
   fragmentos desaparecen por `ON DELETE CASCADE`, sin código de limpieza
   paralelo.
2. **Metadatos consultables por SQL** (`country_code`, `region`, `city`,
   `category`, `language`, `doc_name`), que son exactamente los filtros del
   retriever.
3. **Coherencia con el esquema documentado** y con `database/schema.sql`.

`langchain-postgres` sigue instalado como alternativa, pero la aplicación usa
`pgvector` mediante SQLAlchemy para no duplicar metadatos ni crear una segunda
capa de persistencia.

```sql
documents (
  id uuid PK, filename, original_filename, title,
  country_code, country, region, city,
  category, language, source, sha256 UNIQUE,
  chunk_count, uploaded_by FK users, status, created_at
)

tourism_chunks (
  id uuid PK, document_id FK documents ON DELETE CASCADE,
  content text, embedding vector(768),
  country_code, country, region, city,
  category, language, doc_name, source, chunk_index, created_at
)
```

Índices:

- `idx_tourism_chunks_embedding` — HNSW con `vector_cosine_ops`;
- `idx_tourism_chunks_geo` — `(country_code, region, city)`;
- `idx_tourism_chunks_document` — `(document_id)`.

Los embeddings **no se exponen** en la API: son 768 floats por fragmento y no
aportan nada a la interfaz.

---

## 4. Pipeline de ingesta

```
archivo (PDF/TXT/MD)
   │
   ├─ validación de extensión, tamaño y firma PDF
   ├─ extracción de texto (pypdf / decodificación UTF-8)
   ├─ limpieza (saltos, espacios, caracteres de control, NFC)
   ├─ SHA-256 ──► ¿ya existe?  ── sí, indexado ──► 409
   │                              └─ sí, failed ──► se reintenta
   ├─ chunking (1.000 caracteres, 200 de solapamiento)
   ├─ embeddings por lotes (32) + validación de 768 dimensiones
   └─ inserción transaccional en documents + tourism_chunks
```

### 4.1 Formatos y límites

| Comprobación | Comportamiento |
|--------------|----------------|
| Extensión `.pdf`, `.txt`, `.md`, `.markdown` | Aceptada |
| Otra extensión | `422 unsupported_file_type` |
| PDF sin firma `%PDF-` | `422 invalid_pdf_signature` |
| PDF escaneado sin texto | `422 empty_document`, con indicación de usar OCR |
| Archivo vacío | `422 empty_document` |
| Tamaño mayor que `MAX_UPLOAD_MB` | `422 file_too_large` |
| Mismo SHA-256 ya indexado | `409 document_already_indexed` |
| Fallo de embeddings | El documento queda `failed`; se puede reintentar |

### 4.2 Chunking

`RecursiveCharacterTextSplitter` con separadores `\n\n`, `\n`, `. `, `; `,
`, `, espacio y vacío. Se mantienen los parámetros en variables de entorno
(`RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`) para poder ajustarlos sin tocar
código. En la verificación, los tres documentos de ejemplo de ~2.000
caracteres generaron **3 fragmentos cada uno**.

---

## 5. Embeddings

- Modelo: `gemini-embedding-2` con `output_dimensionality=768`.
- Ya devuelve vectores normalizados; aun así se normaliza en el código para
  que un cambio a Ollama no altere la escala de la distancia coseno.
- Validaciones: número de vectores = número de fragmentos, dimensiones
  exactas y vector no nulo.
- Lotes de 32 fragmentos configurables con `RAG_EMBED_BATCH_SIZE`.

Medición real durante la verificación:

```
Modelo de embeddings: gemini-embedding-2 (768 dims)
OK  dimensiones -> 768 dims
OK  vector normalizado -> norma 1.0000
```

---

## 6. Recuperación con alcance progresivo

`app/rag/retriever.py` construye candidatos de filtro y se queda con el
primero que devuelve fragmentos por debajo del umbral de distancia:

| Intento | Filtros | Nivel |
|---------|---------|-------|
| 1 | `country_code + country + region + city` | `city` |
| 2 | `country_code + country + region` | `region` |
| 3 | `country_code + country` | `country` |
| 4 | sin filtros | `global` |

La comparación de texto es insensible a mayúsculas y tildes de categoría,
pero los nombres geográficos se comparan en minúsculas contra lo guardado en
la base. El catálogo y los documentos usan los mismos nombres
(`Portoviejo`, `Manabi`, `Ecuador`).

### 6.1 Umbral de distancia

`RAG_MAX_DISTANCE=0.75`. Sin umbral, el fallback global devolvería siempre
los `top_k` fragmentos más cercanos, aunque fueran de otro país. Con umbral,
si no hay nada suficientemente cercano el retriever devuelve una lista vacía
y el agente recibe la instrucción explícita de **no inventar**.

### 6.2 Alcance declarado

Cada resultado lleva un `scope` (`city`, `region`, `country`, `global` o
`none`) y una etiqueta legible. La herramienta devuelve al modelo una frase
como:

> La información recuperada corresponde al alcance región: Manabí, Ecuador.
> Si es más general que el destino consultado, indícalo al usuario.

Así se cumple el requisito de no presentar información regional como si
fuera de la ciudad.

### 6.3 Herramienta del agente

`buscar_documentos(consulta, ciudad?, region?, pais?, codigo_pais?)`:

- lee el destino activo de un `ContextVar` para que el modelo no tenga que
  repetir los argumentos;
- abre su propia sesión de base de datos;
- devuelve fragmentos con documento, ubicación, categoría y similitud;
- captura errores de la base o de Gemini y responde con un texto que ordena
  al modelo no inventar.

Las **fuentes RAG** se adjuntan al resultado del agente. LangGraph puede
ejecutar las herramientas en otro contexto, así que, si el `ContextVar` no
sobrevive, `AgentResult.to_sources()` reconstruye las fuentes parseando el
texto estructurado de la herramienta. La llamada a `buscar_documentos` no se
duplica como fuente de tipo `tool`.

---

## 7. API de documentos

Todas las rutas requieren `Authorization: Bearer`.

| Método | Ruta | Entrada | Salida |
|--------|------|---------|--------|
| `POST` | `/api/documents` | multipart: `file`, `country_code`, `country`, `region`, `city`, `category`, `language`, `source`, `title` | `201 {document, chunks_created}` |
| `GET` | `/api/documents` | `?country_code=&category=&status=` | `200 [Document]` |
| `GET` | `/api/documents/stats` | — | `200 {documents, chunks, by_category, by_country, latest}` |
| `GET` | `/api/documents/{id}` | — | `200 {document, chunks[]}` |
| `DELETE` | `/api/documents/{id}` | — | `204` |

Los documentos son **compartidos** entre usuarios: son una fuente común de
información turística. El aislamiento por `user_id` se aplica a las
conversaciones y a la memoria del agente, no al catálogo documental.

---

## 8. Evidencias de verificación

### 8.1 `scripts/verify_rag.py`

```
Modelo de embeddings: gemini-embedding-2 (768 dims)
Umbral de distancia coseno: 0.75

[1] Extraccion y fragmentacion
  OK  extrae el texto -> 323 chars
  OK  normaliza saltos y espacios -> 'Hola\n\nMundo con espacios'
  OK  genera fragmentos -> 1 fragmento(s)
  OK  respeta el tamano maximo -> chunk_size=1000

[2] Embeddings reales
  OK  dimensiones -> 768 dims
  OK  vector normalizado -> norma 1.0000

[3] Ingesta en Neon
  OK  documento indexado -> id a8ed81b3-...
  OK  fragmentos insertados -> 1 fragmentos
  OK  chunks persistidos -> 1 en tourism_chunks

[4] Recuperacion progresiva
  OK  alcance city -> ciudad: Portoviejo, Manabi, Ecuador | 1 fragmento(s)
  OK  alcance region -> region: Manabi, Ecuador | 1 fragmento(s)
  OK  alcance country -> pais: Ecuador | 1 fragmento(s)
  OK  fallback global desde otro pais -> global (toda la base) | 1 fragmento(s)

[5] Borrado en cascada
  OK  documento borrado -> 1 fragmentos eliminados

RESULTADO: todas las comprobaciones pasaron
```

### 8.2 Carga de los documentos de ejemplo

```
portoviejo.md: indexado: fe9e08d6-... (3 fragmentos)
manabi.md: indexado: 419aa4bf-... (3 fragmentos)
ecuador.md: indexado: aaf677c2-... (3 fragmentos)

RESULTADO: 3/3 correctos
```

### 8.3 Agente real usando RAG

Pregunta: *"¿Qué platos típicos debería probar en Portoviejo?"*

```
TOOLS: ['buscar_documentos']
SOURCES: [
  ('rag', 'Portoviejo, capital de Manabi', 'Portoviejo, Manabi, Ecuador', 0.73),
  ('rag', 'Portoviejo, capital de Manabi', 'Portoviejo, Manabi, Ecuador', 0.71),
  ('rag', 'Portoviejo, capital de Manabi', 'Portoviejo, Manabi, Ecuador', 0.66)
]
```

El agente citó el documento y respondió con ceviche, corviche, tonga, bolón,
muchines y dulces de tamarindo, sin inventar horarios ni precios.

### 8.4 Pruebas

```
tests/test_agent.py ...........
tests/test_auth.py ....................
tests/test_documents.py .....
tests/test_health.py .......
tests/test_rag.py ..................
```

- 61 pruebas en total, incluidas las que usan red (Gemini, Open-Meteo).
- `pytest -m "not network"` ejecuta 57 pruebas locales sin consumir cuota.
- `tests/test_documents.py` usa embeddings falsos: prueba el contrato HTTP,
  la autenticación, el 409 por duplicado, el 422 por formato y el borrado en
  cascada sin gastar API.

---

## 9. Decisiones y límites

1. **Una sola base de datos.** Documentos, vectores, usuarios, conversaciones
   y checkpoints de LangGraph viven en Neon. Es lo que permite desplegar en
   Render sin disco persistente.
2. **Sin almacenamiento del archivo original.** El archivo se procesa en
   memoria y solo se persisten texto, metadatos y embeddings. Es coherente
   con el sistema de archivos efímero de Render.
3. **PDF escaneado.** No se implementa OCR: se devuelve un error claro. Añadir
   Tesseract sería una fase posterior si el proyecto lo requiere.
4. **Cuota de Gemini.** La ingesta consume embeddings. Los documentos de
   ejemplo son pequeños (3 fragmentos cada uno) y las pruebas locales usan
   vectores falsos.
5. **Concurrencia.** El pipeline es transaccional por documento. Dos subidas
   simultáneas del mismo archivo pueden competir por el `sha256`; una
   terminará con 409 y la otra indexará. Es el comportamiento esperado.
6. **Borrado compartido.** Cualquier usuario autenticado puede borrar un
   documento de la base común. Si en el futuro se necesita un rol de
   administrador, se añadirá en la fase de seguridad.
