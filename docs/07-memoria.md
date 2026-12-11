# GlobeGuide AI — FASE 8: memoria persistente y chat

> Estado: **completada y verificada** contra Neon.
> Fecha: 2026-12-10

---

## 1. Objetivo

Convertir el agente en un guía con **memoria de conversación** que sobrevive
a recargas de la página y a reinicios del backend:

- `PostgresSaver` de LangGraph como checkpointer;
- un `thread_id` por conversación, aislado por usuario;
- endpoint `POST /api/conversations/{id}/messages`;
- historial visible persistido en `messages` y memoria de trabajo en el
  checkpoint;
- borrado coherente de ambos al eliminar la conversación.

---

## 2. Dos capas de persistencia

| Capa | Tabla(s) | Para qué |
|------|----------|----------|
| Historial visible | `messages` | Lo que muestra la interfaz: rol, texto, fuentes y rastro de herramientas |
| Memoria del agente | `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` | Estado interno de LangGraph (mensajes, herramientas, siguiente nodo) |

Separarlas permite:

- listar y paginar el historial con SQL sin deserializar checkpoints;
- borrar la memoria de trabajo sin perder el historial (o al revés);
- cambiar de framework de agente sin migrar la tabla que ve el usuario.

Ambas viven en la **misma** base Neon: Render no tiene disco persistente.

---

## 3. Implementación

### 3.1 `app/memory/checkpointer.py`

```python
@contextmanager
def checkpointer_session() -> Iterator[PostgresSaver]:
    ensure_checkpoint_tables()
    with _connect() as conn:
        yield PostgresSaver(conn)
```

- **Una conexión por petición** (psycopg 3). Neon suspende el compute tras
  unos minutos; una conexión global acabaría rota. Reconectar cuesta menos
  que un checkpointer que falla de forma intermitente.
- `ensure_checkpoint_tables()` ejecuta `PostgresSaver.setup()` una sola vez
  por proceso (idempotente) y también se llama desde `init_db()` al arrancar.
- `checkpointer_dsn()` acepta URLs `postgresql+psycopg://` de SQLAlchemy.
- `delete_thread(thread_id)` borra la memoria al eliminar la conversación;
  un fallo ahí se registra pero no impide borrar el historial.

### 3.2 `run_agent`

`app/agents/tourist_agent.py` ya aceptaba `checkpointer` y `thread_id`. En
esta fase se añadió:

- lectura del estado previo (`agent.get_state`) para devolver **solo** el
  rastro de herramientas del turno actual, no el de toda la conversación;
- `scope` y `scope_label` en `AgentResult`, reconstruidos desde el texto de
  `buscar_documentos` si el `ContextVar` no sobrevive a LangGraph.

### 3.3 Endpoint de chat

`POST /api/conversations/{conversation_id}/messages`

```json
{ "content": "¿Qué museos hay en Portoviejo?" }
```

Respuesta:

```json
{
  "user_message": { "...": "..." },
  "message": { "role": "assistant", "content": "...", "sources": [] },
  "sources": [],
  "tool_calls": [],
  "scope": "city",
  "scope_label": "ciudad: Portoviejo, Manabi, Ecuador",
  "thread_id": "..."
}
```

Flujo:

1. Verifica que la conversación pertenece al usuario (404 si no).
2. Guarda el mensaje del usuario (`seq` incremental).
3. Abre una sesión del checkpointer y ejecuta el agente con el `thread_id`.
4. Guarda la respuesta con sus fuentes y el rastro de herramientas.
5. Si el título sigue siendo «Nueva conversacion», usa la primera pregunta
   (60 caracteres) como título.
6. Devuelve el par de mensajes y el alcance.

### 3.4 Borrado

`DELETE /api/conversations/{id}`:

- borra el hilo de LangGraph (`checkpoint*`);
- borra la conversación y, por `ON DELETE CASCADE`, sus mensajes.

---

## 4. Salud del sistema

`GET /api/health` incorpora `memory: true|false`, que comprueba que existan
`checkpoints` y `checkpoint_writes`. El estado global es `ok` solo si la base,
el vector store y la memoria están operativos.

---

## 5. Pruebas

### 5.1 Sin red

`backend/tests/test_conversations.py` sustituye el agente por un doble y
valida:

- el historial se guarda y se recupera en orden;
- el título se actualiza con la primera pregunta;
- las fuentes y las herramientas llegan al mensaje;
- un usuario no puede escribir en la conversación de otro (404);
- sin token → 401; mensaje vacío → 422;
- borrar la conversación elimina sus mensajes;
- renombrar funciona.

### 5.2 Con red

- `test_memoria_real_sobrevive_a_una_nueva_conexion`: dos invocaciones con
  conexiones distintas comparten el mismo hilo y el agente recuerda el nombre.

### 5.3 Script de verificación

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_memory.py
```

---

## 6. Evidencias

Salida real de `scripts/verify_memory.py` (10/12/2026, contra Neon y Gemini):

```text
[1] Tablas del checkpointer
  OK   checkpoints creadas -> checkpoints, checkpoint_blobs, checkpoint_writes

[2] El agente recuerda dentro del mismo hilo

[3] El recuerdo sobrevive a una conexion nueva
  OK   recuerda el nombre -> Te llamas Ana y tu plato favorito es el corviche.
  OK   recuerda el plato -> si
  OK   checkpoints persistidos -> 6 fila(s)

[4] Aislamiento entre hilos
  OK   el hilo nuevo no conoce el nombre -> No lo se, ya que no me has dicho tu nombre.

[5] Borrado de la memoria
  OK   el hilo se borra -> 0 fila(s) restantes

RESULTADO: todas las comprobaciones pasaron
```

El segundo turno se ejecutó en una sesión nueva del checkpointer (conexión
nueva a Neon), lo que equivale a un proceso distinto del backend.

`tests/test_conversations.py` (sin red) cubre el contrato HTTP con un agente
sustituido; la prueba marcada `network`
(`test_memoria_real_sobrevive_a_una_nueva_conexion`) repite la memoria real
con Gemini. El flujo completo, incluido borrado y aislamiento, se verifica en
`scripts/verify_chat.py` (evidencia en
[`10-pruebas.md`](10-pruebas.md)).

---

## 7. Decisiones y límites

1. **Conexión por petición**: prioriza robustez frente a latencia. Para una
   demo académica es irrelevante; en producción se podría usar un pool con
   `check` de conexión.
2. **Sin resumen automático**: el historial crece y se envía completo al
   modelo. Con conversaciones muy largas habría que resumir o recortar por
   ventana; se documenta como mejora futura.
3. **Un hilo por conversación**: cambiar de conversación es cambiar de
   `thread_id`; no se comparte memoria entre conversaciones del mismo usuario.
4. **Aislamiento**: el `thread_id` se guarda en la conversación, pero el
   endpoint siempre valida `user_id` antes de usarlo. Conocer el UUID no
   permite leer ni escribir.
5. **El endpoint de vista previa** (`/api/agent-preview`) sigue existiendo
   desactivado por defecto para desarrollo; el frontend ya no lo usa.
