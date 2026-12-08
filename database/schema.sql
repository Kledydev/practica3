-- ==========================================================
--  GlobeGuide AI — esquema de base de datos
--  Motor: PostgreSQL 18 + pgvector 0.8.7
--  Aplicacion con: psql "$DATABASE_URL" -f database/schema.sql
--
--  Este archivo es la referencia del esquema. La aplicacion crea
--  las tablas con SQLAlchemy (Base.metadata.create_all) y las
--  tablas de checkpoints las crea PostgresSaver.setup().
--  Se mantiene para poder auditar o reconstruir la base a mano.
-- ==========================================================

-- ------------------------------------------------------------
-- Extensiones
-- ------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS vector;

-- ------------------------------------------------------------
-- users — usuarios registrados
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(255) NOT NULL UNIQUE,
    username      VARCHAR(64)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name     VARCHAR(160),
    is_active     BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ------------------------------------------------------------
-- destinations — catalogo geografico (pais / region / ciudad)
--   El catalogo se carga con backend/scripts/seed_destinations.py
--   y se enriquece con coordenadas mediante geocodificacion.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS destinations (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    country_code VARCHAR(2)   NOT NULL,
    country      VARCHAR(120) NOT NULL,
    region       VARCHAR(160),
    city         VARCHAR(160),
    lat          DOUBLE PRECISION,
    lon          DOUBLE PRECISION,
    source       VARCHAR(40)  NOT NULL DEFAULT 'catalogo',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT destinations_unique UNIQUE (country_code, region, city)
);

CREATE INDEX IF NOT EXISTS idx_destinations_country ON destinations (country_code);
CREATE INDEX IF NOT EXISTS idx_destinations_region  ON destinations (country_code, region);

-- ------------------------------------------------------------
-- conversations — una conversion por usuario
--   thread_id es la clave de hilo de LangGraph: permite recuperar
--   el estado del agente y separar la memoria entre usuarios.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    thread_id       UUID        NOT NULL UNIQUE,
    title           VARCHAR(200) NOT NULL DEFAULT 'Nueva conversacion',
    country_code    VARCHAR(2),
    country         VARCHAR(120),
    region          VARCHAR(160),
    city            VARCHAR(160),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    last_message_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations (user_id, updated_at DESC);

-- ------------------------------------------------------------
-- messages — historial consultable por SQL
--   El historial visible en la UI se lee aqui; el checkpoint de
--   LangGraph es la memoria de trabajo del agente. Ambos viven en
--   la misma base de datos.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID        NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    user_id         UUID        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    role            VARCHAR(16) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content         TEXT        NOT NULL,
    sources         JSONB       NOT NULL DEFAULT '[]'::jsonb,
    tool_trace      JSONB,
    seq             INTEGER     NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages (conversation_id, seq, created_at);

-- ------------------------------------------------------------
-- documents — documentos cargados en la base de conocimientos
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS documents (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename          VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    title             VARCHAR(255) NOT NULL,
    country_code      VARCHAR(2),
    country           VARCHAR(120),
    region            VARCHAR(160),
    city              VARCHAR(160),
    category          VARCHAR(40)  NOT NULL DEFAULT 'general',
    language          VARCHAR(16)  NOT NULL DEFAULT 'es',
    source            VARCHAR(160) NOT NULL DEFAULT 'carga manual',
    sha256            VARCHAR(64)  NOT NULL UNIQUE,
    chunk_count       INTEGER      NOT NULL DEFAULT 0,
    uploaded_by       UUID         REFERENCES users (id) ON DELETE SET NULL,
    status            VARCHAR(16)  NOT NULL DEFAULT 'indexed'
                      CHECK (status IN ('pending', 'indexed', 'failed')),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_country ON documents (country_code, region, city);

-- ------------------------------------------------------------
-- tourism_chunks — fragmentos indexados en la base vectorial
--   Los metadatos geograficos permiten filtrar la recuperacion.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tourism_chunks (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID        NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    content     TEXT        NOT NULL,
    embedding   vector(768) NOT NULL,
    country_code VARCHAR(2),
    country     VARCHAR(120),
    region      VARCHAR(160),
    city        VARCHAR(160),
    category    VARCHAR(40)  NOT NULL DEFAULT 'general',
    language    VARCHAR(16)  NOT NULL DEFAULT 'es',
    doc_name    VARCHAR(255) NOT NULL,
    source      VARCHAR(160) NOT NULL,
    chunk_index INTEGER      NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Indice HNSW para busqueda por similitud coseno.
CREATE INDEX IF NOT EXISTS idx_tourism_chunks_embedding
    ON tourism_chunks USING hnsw (embedding vector_cosine_ops);

-- Indices para los filtros geograficos progresivos.
CREATE INDEX IF NOT EXISTS idx_tourism_chunks_geo
    ON tourism_chunks (country_code, region, city);
CREATE INDEX IF NOT EXISTS idx_tourism_chunks_document
    ON tourism_chunks (document_id);

-- ------------------------------------------------------------
-- checkpoints / checkpoint_writes / checkpoint_blobs
--   Las crea langgraph-checkpoint-postgres (PostgresSaver.setup()).
--   Se documentan aqui para dejar constancia de que la memoria del
--   agente se persiste en una base de datos real, no en memoria RAM.
-- ------------------------------------------------------------
-- CREATE TABLE checkpoints (
--     thread_id     TEXT NOT NULL,
--     checkpoint_ns TEXT NOT NULL,
--     checkpoint_id TEXT NOT NULL,
--     parent_checkpoint_id TEXT,
--     type          TEXT,
--     checkpoint    BYTEA,
--     metadata      BYTEA,
--     PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
-- );
