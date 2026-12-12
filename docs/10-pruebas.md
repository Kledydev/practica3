# GlobeGuide AI — FASE 10 y 11: integración, pruebas y evidencias

> Estado: **integrado y verificado** contra Neon, Gemini, Open-Meteo,
> Nominatim y Wikipedia.
> Fecha: 2026-12-10

---

## 1. FASE 10 — integración

### 1.1 Contrato tipado

- El frontend replica los esquemas Pydantic en `frontend/src/types/api.ts`
  (`Message`, `MessageSource`, `Conversation`, `ChatResponse`, `GeoResult`).
- Los servicios (`apiClient`, `conversationService`, `documentService`,
  `destinationService`, `authService`) son la única puerta al backend.
- TanStack Query invalida `conversations` al enviar, renombrar, crear o
  borrar, de modo que la lista y el historial se refrescan solos.

### 1.2 Sesión y errores

- El interceptor de petición añade `Authorization: Bearer` desde
  `localStorage`; el de respuesta convierte cualquier fallo en `ApiError`
  (`status`, `code`, mensaje legible).
- Un `401` limpia el token y `ProtectedRoute` redirige a `/login`.
- Los timeouts son amplios solo donde hace falta: 120 s general, 180 s en
  chat y subida de documentos.
- Al montar la SPA se hace un `GET /` de calentamiento para despertar Render.

### 1.3 CORS

`CORS_ORIGINS` es una lista explícita (nunca `*`). En local apunta a
`http://localhost:5173`; en producción, a la URL de Vercel.

### 1.4 Recorrido E2E

`backend/scripts/verify_chat.py` recorre el flujo real completo con
`TestClient` (mismo código que atiende HTTP, sin navegador):

```text
registro -> crear conversacion -> preguntar (clima) -> preguntar (memoria)
-> comprobar historial y titulo -> intentar leer con otro usuario
-> borrar conversacion -> comprobar mensajes y checkpoints
```

<!-- Evidencia real de scripts/verify_chat.py -->

Salida real (10/12/2026, dos turnos con Gemini y memoria en Neon):

```text
[1] Registro e inicio de sesion
  OK   registro 201
  OK   token recibido

[2] Crear conversacion con destino
  OK   conversacion 201
  OK   thread_id propio
  OK   titulo inicial -> Nueva conversacion

[3] Primer turno: el agente usa herramientas y responde
  OK   turno 1 -> 200
  OK   respuesta con texto -> Hola Lucía. Actualmente en Portoviejo hay una temperatura de 26.3 °C...
  OK   herramientas usadas -> consultar_clima
  OK   fuentes visibles -> 1 fuente(s)
  OK   sin RAG no se inventa alcance -> herramientas: consultar_clima

[4] Segundo turno: la memoria persiste
  OK   turno 2 -> 200
  OK   recuerda el nombre -> Te llamas Lucía y dijiste que viajabas a Portoviejo.
  OK   recuerda la ciudad -> si

[5] Historial persistido
  OK   detalle 200
  OK   cuatro mensajes en orden -> ['user', 'assistant', 'user', 'assistant']
  OK   titulo automatico -> Me llamo Lucia y viajo a Portoviejo. Que clima hace hoy?
  OK   mensajes en la base -> 4 fila(s)
  OK   checkpoints del hilo -> 8 fila(s)

[6] Aislamiento: otro usuario no puede leer la conversacion
  OK   404 para el intruso -> conversation_not_found

[7] Borrado coherente
  OK   delete 204
  OK   mensajes borrados -> 0 fila(s)
  OK   checkpoints borrados -> 0 fila(s)

RESULTADO: todas las comprobaciones pasaron
```

### 1.5 Compilación del frontend

```powershell
cd frontend
npm run build
```

Resultado real: `tsc --noEmit` sin errores, `vite build` con 3524 módulos
transformados y bundle generado en `dist/` (chat en un chunk diferido de
~175 kB por `react-markdown`).

El proyecto incluye además `npm run lint` (ESLint 10, formato flat en
`frontend/eslint.config.js`): reglas de TypeScript y de hooks de React. Termina
sin errores ni avisos.

---

## 2. FASE 11 — suite de pruebas

### 2.1 Resumen

| Comando | Resultado |
|---------|-----------|
| `pytest -m "not network"` | **82 passed**, 9 deselected |
| `pytest -m network` | **9 passed** |
| `pytest` (todo) | **91 passed en 282.22 s** (82 + 9) |
| `npm run build` | tipos + bundle OK |

Distribución:

| Archivo | Pruebas | Qué cubre |
|---------|---------|-----------|
| `tests/test_auth.py` | 26 | registro, login, JWT, hash bcrypt, perfil y cambio de contraseña, aislamiento, CRUD de conversaciones |
| `tests/test_agent.py` | 11 | prompt, contexto geográfico, registro de herramientas, tool calling real |
| `tests/test_conversations.py` | 7 | chat persistente, título automático, 404 ajeno, 401, 422, borrado, memoria real |
| `tests/test_documents.py` | 5 | subida, duplicado 409, formato 422, 401, estadísticas |
| `tests/test_health.py` | 8 | raíz, health real, pgvector, alias, sonda `/livez`, OpenAPI, 404 |
| `tests/test_rag.py` | 18 | extracción, chunking, SHA-256, fuentes, alcance progresivo, ingesta real |
| `tests/test_tools.py` | 16 | registro, filtros, fallback, caché, validación de país, ruido de Wikipedia, red real |
| **Total** | **91** | |

Las 9 pruebas `network` son las que llaman a Gemini, Open-Meteo, Nominatim o
Wikipedia. Las 82 restantes usan Postgres/Neon real y sustituyen solo el
proveedor externo, de modo que la suite local sigue siendo significativa.

### 2.2 Cómo reproducir

```powershell
cd backend
# Cargar las variables de backend/.env en el proceso (PowerShell)
$lines = Get-Content .env
foreach ($line in $lines) {
  if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
    [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
  }
}

.\.venv\Scripts\python.exe -m pytest -m "not network"   # rápido
.\.venv\Scripts\python.exe -m pytest                  # incluye red
```

---

## 3. Evidencias de los 16 puntos de verificación

Los 16 puntos amplían los 14 requisitos de
[`01-arquitectura.md`](01-arquitectura.md): se separan registro, login y rutas
protegidas, y se añade la preparación de despliegue.

| # | Punto | Evidencia | Estado |
|---|-------|-----------|--------|
| 1 | Registro con email y contraseña | `test_registro_devuelve_token_y_usuario`, `verify_chat.py` | ✅ |
| 2 | Login y logout | `test_login_correcto`, `test_logout_requiere_autenticacion`, `test_cambiar_contrasena_permite_login_con_la_nueva` | ✅ |
| 3 | Rutas protegidas | `ProtectedRoute`, `test_me_sin_token_devuelve_401`, `test_conversaciones_exigen_autenticacion` | ✅ |
| 4 | Aislamiento por usuario | `test_usuario_b_no_ve_las_conversaciones_de_a`, `test_chat_fuera_del_propietario_devuelve_404` | ✅ |
| 5 | País → Región → Ciudad | `Destinations.tsx`, catálogo de 89 destinos, `verify_tools.py` (Nominatim) | ✅ |
| 6 | Contexto geográfico persistente | `test_contexto_incluye_todos_los_niveles`, `test_chat_guarda_historial_y_titulo` | ✅ |
| 7 | Chat con historial | `POST /messages`, `test_chat_guarda_historial_y_titulo`, `verify_chat.py` | ✅ |
| 8 | Fuentes visibles | `to_sources()`, `test_to_sources_incluye_rag_y_no_duplica_la_herramienta`, panel `Fuentes` | ✅ |
| 9 | Gestión de conversaciones | crear/renombrar/borrar, `test_borrar_conversacion_elimina_mensajes` | ✅ |
| 10 | Agente LangChain con herramientas | `test_herramientas_registradas`, `test_agente_decide_usar_la_herramienta` | ✅ |
| 11 | RAG real con pgvector | `test_recuperacion_progresiva_contra_postgres`, `test_ingesta_y_recuperacion_con_embeddings_reales` | ✅ |
| 12 | Carga de documentos | `test_subida_listado_detalle_y_borrado`, `verify_upload.py` | ✅ |
| 13 | Herramientas externas | `verify_tools.py`: clima, geocodificación y 8 lugares de Wikipedia | ✅ |
| 14 | Memoria persistente | `verify_memory.py`: recuerda tras conexión nueva, aísla hilos y borra | ✅ |
| 15 | Seguridad | bcrypt, JWT, Pydantic, CORS explícito, `.env` fuera de Git; perfil editable y cambio de contraseña con verificación (`test_actualizar_nombre_del_perfil`, `test_cambiar_contrasena_rechaza_actual_incorrecta`) | ✅ |
| 16 | Despliegue preparado | `render.yaml`, `Dockerfile`, `vercel.json`, `docs/09-despliegue.md` | ✅ (configuración) |

> El punto 16 queda **preparado y documentado**, pero la URL pública requiere
> las cuentas de Render y Vercel del autor. Es el único punto que no se puede
> cerrar desde el repositorio.

---

## 4. Pruebas manuales en interfaz

Verificado en Chromium (Vite 8 en `localhost:5173` + backend en `localhost:8000`):

| Comprobación | Resultado |
|--------------|-----------|
| Portada `/` con globo ASCII, rotación y arrastre | ✅ |
| Registro desde `/register` y llegada a `/dashboard` | ✅ |
| El panel muestra nombre, correo, fecha y destino | ✅ |
| `/destinos`: país → ciudad desde el catálogo | ✅ (Ecuador → Portoviejo) |
| Búsqueda externa «Montañita, Ecuador» | ✅ 5 resultados de OpenStreetMap |
| Fijar un resultado como destino activo | ✅ «Montañita > Santa Elena > Ecuador» |
| Chat: primera pregunta crea la conversación y responde | ✅ |
| Fuentes desplegables bajo la respuesta | ✅ `Herramienta · buscar_lugares` |
| Renombrar conversación desde la barra lateral | ✅ «Escapada a Montañita» |
| Recargar `/chat`: historial, título y destino se recuperan | ✅ |
| Borrar conversación (confirmación) | ✅ |
| Consola del navegador sin errores | ✅ |

La prueba de navegador se hizo contra el backend y la base reales; no se usaron
datos simulados. La captura de chat mostró una respuesta con cinco lugares de
Wikipedia (Santuario Blanca Estrella de la Mar, Olón, Manglaralto, Dos Mangas y
Cadeate) y su distancia.

### 4.1 Incidencias reales detectadas y corregidas

La verificación E2E encontró dos problemas que las pruebas unitarias no
cubrían:

1. **Geocodificación al país equivocado.** Al preguntar por el clima de
   Montañita, Open-Meteo devolvía La Montañita (Colombia) aunque se enviara
   `country_code=EC`. El agente se dio cuenta y no presentó el dato como
   válido, pero la herramienta no debía aceptarlo. Ahora `geocode()` descarta
   los resultados cuyo país no coincide y cae a Nominatim; el prompt exige
   pasar el código de país en cada consulta.
2. **Ruido de Wikipedia.** `generator=geosearch` devolvía como primer lugar un
   artículo sobre un asesinato (también geolocalizado). El agente lo ignoró,
   pero aparecía en el panel de fuentes. `find_places` descarta títulos de
   sucesos, batallas y anexos, y pide candidatos de más para no quedarse corto.

Ambas correcciones tienen prueba unitaria y se volvieron a verificar contra los
servicios reales.

---

## 5. Límites conocidos

1. **Coste de Gemini**: las pruebas con red consumen cuota. La suite local las
   excluye con `-m "not network"`.
2. **Latencia**: una respuesta real tarda 2–5 s por turno (LLM + RAG +
   herramientas). La interfaz muestra un estado explícito mientras espera.
3. **Sin pruebas de navegador automatizadas**: la verificación E2E usa
   `TestClient` y comprobaciones manuales; añadir Playwright queda como mejora.
4. **Sin paginación de mensajes**: una conversación larga se carga completa.
5. **Caché de geocodificación por proceso**: con varios workers se repiten
   algunas consultas (documentado en `06-herramientas.md`).
