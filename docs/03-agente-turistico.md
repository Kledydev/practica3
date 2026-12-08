# GlobeGuide AI — FASE 4: Agente turístico

> Estado: **completada y verificada** contra Gemini y Open-Meteo reales.
> Fecha: 2026-12-08

---

## 1. Objetivo de la fase

Construir el agente turístico con LangChain v1 (`create_agent`), dotarlo de un
prompt de sistema que defina su comportamiento, inyectarle el contexto
geográfico activo y equiparlo con herramientas externas reales que decida usar
por su cuenta.

---

## 2. Archivos creados

| Archivo | Responsabilidad |
|---------|-----------------|
| `backend/app/agents/prompts.py` | Prompt de sistema del guía + ensamblado con contexto |
| `backend/app/agents/context.py` | `DestinationContext` y construcción del bloque geográfico |
| `backend/app/agents/models.py` | Fábrica de modelo de chat y de embeddings (Gemini / Ollama) |
| `backend/app/agents/tourist_agent.py` | `create_agent`, ejecución, extracción del rastro de herramientas |
| `backend/app/tools/http_client.py` | Cliente HTTP con timeout, User-Agent y errores tipados |
| `backend/app/tools/geo.py` | Geocodificación (Open-Meteo Geocoding) |
| `backend/app/tools/weather.py` | Herramienta `consultar_clima` con códigos WMO traducidos |
| `backend/app/tools/registry.py` | Registro central de herramientas del agente |
| `backend/app/api/routes/agent_preview.py` | Endpoint de vista previa (desactivado por defecto) |
| `backend/tests/test_agent.py` | 11 pruebas del agente (8 locales + 3 con red) |
| `backend/scripts/verify_agent_v4.py` | Verificación de 6 bloques contra la API real |
| `backend/scripts/check_preview_guard.py` | Comprueba que la vista previa está protegida |
| `backend/scripts/check_encoding.py` | Comprueba la codificación UTF-8 de la respuesta |

---

## 3. El prompt de sistema

`TOURIST_SYSTEM_PROMPT` está estructurado en cinco secciones:

1. **Tu rol** — guía turístico experto, tono cercano, responde en el idioma del
   usuario.
2. **Contexto geográfico activo** — explica que el destino seleccionado es la
   referencia principal, salvo que el usuario mencione otro lugar.
3. **Cómo distingues el origen de la información** — la regla central:
   - **Documento de la base de conocimientos** → la fuente más fiable para
     datos concretos; hay que indicar el nombre del documento.
   - **Herramienta externa** → dato en vivo; hay que indicar fuente y fecha.
   - **Recomendación general** → orientación, nunca dato verificado.
4. **Reglas que no puedes romper** — no inventar horarios, precios, direcciones
   ni coordenadas; no inventar el resultado de una herramienta; reconocer la
   falta de información; distinguir el alcance; no desviar la respuesta.
5. **Cómo organizas las respuestas** — ir al grano, listas para elementos
   comparables, estructura por días en itinerarios, 150-400 palabras.

El requisito *"distinguir entre información recuperada de documentos,
información obtenida mediante herramientas y recomendaciones generales"*
queda codificado en la sección 3, y el comportamiento se verificó en la
sección 5 de este documento.

---

## 4. El contexto geográfico

`DestinationContext` (pais, región, ciudad) se transforma en un bloque de texto
que se añade al final del prompt de sistema:

```
El usuario esta consultando sobre el siguiente destino:
- Destino: Portoviejo, Manabi, Ecuador
- Pais: Ecuador
- Codigo ISO del pais: EC
- Region / provincia / estado: Manabi
- Ciudad: Portoviejo
La base de conocimientos puede no cubrir este destino con el mismo nivel de
detalle. Si los documentos recuperados son de un ambito mas general (region o
pais), indicalo al usuario con claridad.
```

Si el usuario no ha elegido destino, el bloque pide explícitamente que lo
seleccione, en vez de asumir uno.

---

## 5. Herramientas

### 5.1 `consultar_clima` — implementada y funcional

Cadena real: **Open-Meteo Geocoding** (ciudad → lat/lon) → **Open-Meteo
Forecast** (clima actual + 3 días). Sin clave de API. Límite verificado:
600/min, 5.000/h, 10.000/día, 300.000/mes, uso no comercial.

Los códigos WMO se traducen al español antes de devolverlos, para que el
agente nunca exponga números crudos al usuario.

Si la ciudad no se reconoce, la herramienta **lo dice** en lugar de devolver
datos inventados:

> No se pudo obtener el clima de 'X'. Puede que el nombre de la ciudad no se
> haya reconocido. No inventes datos meteorológicos: informa al usuario de que
> la consulta falló.

### 5.2 Manejo de errores de API

`ExternalClient` centraliza timeout, User-Agent obligatorio de Nominatim y los
errores: 429 → "límite de uso alcanzado", error HTTP, respuesta ilegible y
tiempo agotado se traducen a `ExternalServiceError` con un código estable.
Ninguna herramienta devuelve un resultado inventado ante un fallo.

### 5.3 Registro

`app/tools/registry.py` es el punto único de extensión. La FASE 6 añadirá la
búsqueda documental (RAG) y la FASE 7 los puntos de interés y Nominatim:
añadir una herramienta es una línea.

---

## 6. Decisiones de diseño

### 6.1 `create_agent` con checkpointer inyectable

`build_agent(destination, checkpointer)` recibe el checkpointer como parámetro.
En la FASE 4 es `None`; en la FASE 8 se le pasará el `PostgresSaver`. Así la
memoria no queda acoplada al constructor del agente.

### 6.2 `checkpoint_ns` siempre presente

`run_agent` construye el config con `{"thread_id": ..., "checkpoint_ns": ""}`
desde el principio, aunque el checkpointer aún no se use. `PostgresSaver.put()`
hace `configurable.pop("checkpoint_ns")` **sin valor por defecto**, así que
enviarlo desde ya evita un fallo inesperado al activar la memoria en la FASE 8.

### 6.3 Extracción del rastro de herramientas

Los `ToolMessage` se emparejan con su llamada original por `tool_call_id`, de
modo que se sabe **qué** herramienta se usó, **con qué argumentos** y **qué
devolvió**. Eso alimenta las "fuentes" que verá el usuario en la interfaz.

### 6.4 La vista previa está desactivada por defecto

`POST /api/agent-preview` es un endpoint **sin autenticación** que consume
cuota de la API de IA. No debe existir en producción. Se activa solo con
`ENABLE_AGENT_PREVIEW=true` y, cuando está apagado, responde **404** (no 403:
así ni siquiera se revela que existe). El endpoint real de chat, con
autenticación y `thread_id`, llega en la FASE 8.

### 6.5 Sin `temperature` en Gemini

Los modelos de la familia 3.5 Flash-Lite usan valores de muestreo fijos y
avisan por warning si se intenta cambiarlos. El prompt controla el tono, que
es donde importa; se omite el parámetro para evitar el warning.

---

## 7. Evidencias de verificación

### 7.1 Suite de pruebas — 18/18 (15 sin red)

```
tests/test_agent.py::test_prompt_prohibe_inventar_datos PASSED
tests/test_agent.py::test_prompt_distingue_los_tres_origenes PASSED
tests/test_agent.py::test_prompt_admite_que_falte_informacion PASSED
tests/test_agent.py::test_contexto_incluye_todos_los_niveles PASSED
tests/test_agent.py::test_contexto_sin_destino_pide_seleccion PASSED
tests/test_agent.py::test_contexto_advierte_sobre_el_alcance PASSED
tests/test_agent.py::test_prompt_incorpora_el_contexto PASSED
tests/test_agent.py::test_herramientas_registradas PASSED
tests/test_agent.py::test_herramienta_clima_devuelve_datos_reales PASSED
tests/test_agent.py::test_agente_decide_usar_la_herramienta PASSED
tests/test_agent.py::test_agente_no_inventa_datos_ausentes PASSED
tests/test_health.py (7 pruebas) PASSED

18 passed in 41.23s
```

Con `-m "not network"` (para CI sin salida a internet): **15 passed, 3 deselected**.

### 7.2 Verificación por bloques (`scripts/verify_agent_v4.py`)

| Bloque | Resultado |
|--------|-----------|
| 1. Prompt de sistema | ✅ 6/6 reglas obligatorias presentes |
| 2. Contexto geográfico | ✅ 8/8 — ciudad, región, país, código ISO, aviso de alcance, caso vacío |
| 3. Herramientas | ✅ clima real: 26.5 °C, 3 días de pronóstico, fuente citada |
| 4. El agente usa la herramienta | ✅ llamó a `consultar_clima` por su cuenta, con datos reales |
| 5. El agente usa el contexto | ✅ la respuesta menciona Portoviejo / Manabí / Ecuador |
| 6. El agente no inventa | ✅ *"No dispongo de documentos en mi base de conocimientos sobre Portoviejo…"* |

### 7.3 Endpoint real por HTTP

```
POST /api/agent-preview
destino: Portoviejo, Manabi, Ecuador
uso herramientas: True
llamadas: 1 → consultar_clima
  "Clima actual en Portoviejo, Manabí, Ecuador: parcialmente nublado,
   26.3 °C, humedad 85 %, viento 5 km/h."
fuentes: 1
```

**Respuesta completa del agente**, que demuestra las tres fuentes diferenciadas:

> El clima actual en Portoviejo es parcialmente nublado, con una temperatura de
> 26.3 °C, una humedad del 85% y vientos suaves de 5 km/h **(Fuente: Open-Meteo,
> datos en vivo)**. Para los próximos días se esperan condiciones similares…
>
> **Como no dispongo de documentos específicos cargados para esta ciudad**, las
> siguientes recomendaciones de visita se basan en **orientación general** sobre
> el destino:
> - Parque Central y la Catedral de Nuestra Señora de O…
> - Parque Metropolitano La Rotonda…
> - Gastronomía local en la zona de Crucita…
>
> Si buscas información sobre horarios específicos, precios o rutas detalladas,
> ten en cuenta que **no cuento con documentos oficiales verificados** en mi base
> de conocimientos para este nivel de detalle en Portoviejo.

Esto es exactamente el comportamiento exigido: dato de herramienta etiquetado
con su fuente, recomendación general marcada como orientativa, y reconocimiento
explícito de lo que no sabe.

### 7.4 Codificación UTF-8

Comprobado sobre los bytes reales de la respuesta HTTP: `Manabí` y `°C` llegan
correctos. El `charset=utf-8` de la cabecera y el `ensure_ascii` de JSON
mantienen los acentos intactos de extremo a extremo.

### 7.5 La vista previa está protegida

```
[1] Con ENABLE_AGENT_PREVIEW=false → /api/agent-preview -> 404  ✅
[2] Con ENABLE_AGENT_PREVIEW=true  → /api/agent-preview -> 200  ✅
```

---

## 8. Incidencias encontradas y corregidas

| Incidencia | Causa | Corrección |
|---|---|---|
| Test pedía la frase *"Distingue el origen de la informacion"* | El prompt usa el encabezado *"Como distingues el origen de la informacion"* | Aserción alineada con el texto real |
| Test pedía *"nivel de detalle"* en el prompt | Esa frase está en `context.py`, no en el prompt | Aserción movida a su módulo correcto |
| Test pedía la palabra *"Celsius"* | El modelo responde con `°C` | Aserción ajustada a `°C` |
| La prueba de guard arrancaba en un puerto ocupado | `winerror 10048`: otro proceso tenía el puerto | Ahora se reserva un puerto libre del sistema operativo |
| El guard devolvía 200 con la bandera "ausente" | El `.env` local tiene `ENABLE_AGENT_PREVIEW=true` y el `.env` gana sobre el entorno | El test fuerza el valor por entorno en ambos sentidos |

---

## 9. Comandos para reproducir

```powershell
cd backend

# Verificación completa contra la API real (6 bloques)
.\.venv\Scripts\python.exe scripts\verify_agent_v4.py

# Suite de pruebas
.\.venv\Scripts\python.exe -m pytest                    # 18/18
.\.venv\Scripts\python.exe -m pytest -m "not network"    # 15/15 sin internet

# Guard de la vista previa
.\.venv\Scripts\python.exe scripts\check_preview_guard.py

# Codificación UTF-8
.\.venv\Scripts\python.exe scripts\check_encoding.py
```

Prueba manual con el servidor en marcha:

```powershell
$body = @{
  message = "Que tiempo hace hoy en Portoviejo y que me recomiendas visitar?"
  country_code = "EC"; country = "Ecuador"; region = "Manabi"; city = "Portoviejo"
} | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/agent-preview `
  -Method POST -Body $body -ContentType 'application/json'
```

Requiere `ENABLE_AGENT_PREVIEW=true` en `.env`.

---

## 10. Qué queda para las siguientes fases

- **FASE 5:** modelos ORM (`User`, `Conversation`, `Message`) y autenticación
  JWT + bcrypt. La dependencia `get_current_user` se añadirá aquí.
- **FASE 6:** la herramienta de búsqueda documental (RAG) entra en
  `registry.py` y aporta las fuentes de tipo `rag` en `to_sources()`.
- **FASE 7:** Nominatim como segundo geocodificador y puntos de interés.
- **FASE 8:** `PostgresSaver` como checkpointer, `thread_id` por conversación y
  el endpoint real `POST /api/conversations/{id}/messages`.
