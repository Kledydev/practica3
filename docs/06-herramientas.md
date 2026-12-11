# GlobeGuide AI — FASE 7: herramientas externas

> Estado: **completada y verificada** contra Open-Meteo, Nominatim y Wikipedia.
> Fecha: 2026-12-10

---

## 1. Objetivo

Completar el conjunto de herramientas del agente para que pueda responder con
datos reales, no solo con la base documental:

- **clima** actual y pronóstico;
- **lugares de interés** (monumentos, museos, plazas, playas);
- **geocodificación** y desambiguación de destinos;
- manejo uniforme de **timeouts, cuotas y respuestas vacías**, sin inventar.

Las cuatro herramientas se registran en `app/tools/registry.py` y el agente
decide cuándo usar cada una.

---

## 2. Herramientas disponibles

| Herramienta | Fuente | Uso | Coste/límite |
|-------------|--------|-----|--------------|
| `consultar_clima` | Open-Meteo Forecast | Clima actual y pronóstico de 3 días | Sin clave; 10.000/día |
| `buscar_lugares` | Wikipedia (es) + Open-Meteo/Nominatim | Monumentos, museos, playas, plazas | API pública, uso razonable |
| `buscar_destino` | Nominatim + Open-Meteo Geocoding | Resolver nombre → país/región/coordenadas | Nominatim 1 req/s |
| `buscar_documentos` | Neon + pgvector (FASE 6) | Datos concretos de la base documental | Cuota de embeddings |

Atribuciones que el agente repite al usuario:

- Open-Meteo: **CC BY 4.0**.
- Wikipedia: **CC BY-SA 4.0**.
- Nominatim/OpenStreetMap: **ODbL**.

---

## 3. Geocodificación con dos proveedores

`app/tools/geo.py` implementa una cadena de proveedores:

```
geocode(name, country_code)
  ├─ Open-Meteo Geocoding   (principal; sin rate limit estricto)
  └─ Nominatim (OSM)        (respaldo; 1 req/s + caché)
```

`search_destinations()` invierte el orden: Nominatim entiende mejor consultas
como «Museo de la Cultura, Quito»; si no devuelve nada, cae a Open-Meteo.

### 3.1 Política de uso de Nominatim

La política de OpenStreetMap exige un **User-Agent identificable** y como
máximo **1 petición por segundo**. El código lo cumple:

- `USER_AGENT` incluye el nombre de la aplicación y un correo de contacto
  (`globeguide-ai@proton.me`). No se usa un dominio `example.com`, que
  Nominatim bloquea.
- `_wait_for_nominatim_slot()` serializa las llamadas con un `Lock` y espera
  `1.1 s` entre peticiones.
- La caché en memoria (`TTL = 1 h`) evita repetir la misma consulta. En un
  proceso con varios workers cada uno tiene su caché; es un límite aceptado.

### 3.2 Validación del país

Open-Meteo puede devolver una ciudad homónima de otro país aunque se envíe
`country_code` (por ejemplo, «Montañita» → La Montañita, Colombia). Cuando el
país del resultado no coincide con el solicitado, `geocode()` **descarta el
resultado y prueba el siguiente proveedor**. Así el clima de Montañita (Santa
Elena, Ecuador) se resuelve con Nominatim y no con la localidad colombiana.
La prueba `test_geocode_descarta_un_pais_equivocado` cubre el caso.

### 3.3 Reintentos y errores

`ExternalClient` aplica hasta **2 reintentos** con espera creciente ante
`429` y `5xx`. Si el fallo persiste lanza `ExternalServiceError`, que el
agente convierte en un mensaje explícito («la fuente no está disponible, no
inventes datos»). Un proveedor caído no impide probar el otro.

---

## 4. Lugares de interés con Wikipedia

`app/tools/places.py` usa la API de Wikipedia en español:

```
action=query
generator=geosearch
ggscoord=<lat>|<lon>
ggsradius=<500..10000>
ggslimit=<1..20>
prop=extracts|coordinates|info
inprop=url
exintro=1&explaintext=1
```

Cada página se convierte en `PlaceSummary`:

- título, resumen recortado a 360 caracteres (sin cortar palabras);
- URL del artículo;
- coordenadas y **distancia al centro** calculada con Haversine.

Los resultados se ordenan por distancia. Si el usuario pide un tema
(`interes="museos"`), se filtra por título y resumen con comparación **sin
tildes y con singular/plural básico** (`museos → museo`).

`generator=geosearch` devuelve **cualquier** artículo geolocalizado, no solo
lugares turísticos: un asesinato o una batalla también tienen coordenadas. Para
evitar ese ruido, `find_places` descarta los títulos que empiezan por términos
de sucesos (`asesinato`, `homicidio`, `masacre`, `batalla`, `terremoto`, …) y
los `Anexo:`. El filtro mira solo el comienzo del título para no perder sitios
válidos como «Museo de la Guerra». Se piden hasta 20 candidatos y se recortan a
`limit` después de filtrar. La prueba `test_find_places_descarta_sucesos_y_anexos`
verifica ambos lados del filtro.

`buscar_lugares` devuelve un texto estructurado con la lista, la distancia y
la atribución. Si no hay resultados, lo dice en lugar de rellenar con datos
inventados.

---

## 5. API de búsqueda de destinos

`GET /api/destinations/search?q=Portoviejo&country_code=EC&limit=5`

- Requiere JWT: cada búsqueda puede consumir cuota de Nominatim, así que no
  se expone como endpoint público.
- Devuelve `label`, `name`, `country`, `country_code`, `region`, `lat`,
  `lon` y `source` (`nominatim` u `open-meteo`).
- El frontend lo usa en **Destinos → Buscar cualquier lugar** para añadir
  destinos que no están en el catálogo local.

---

## 6. Cambios en el agente

- El prompt de sistema enumera las herramientas y recuerda citar Wikipedia y
  no inventar resultados si una fuente falla.
- `AgentResult` conserva el rastro de cada herramienta; `to_sources()` las
  expone como fuentes `kind: "tool"` con su salida.
- El endpoint de chat (FASE 8) persiste esas fuentes junto al mensaje.

---

## 7. Pruebas

### 7.1 Unitarias (sin red)

`backend/tests/test_tools.py`:

- registro de las cuatro herramientas;
- normalización de tildes y filtro por interés (singular/plural);
- etiquetas de distancia;
- fallback Open-Meteo → Nominatim;
- descarte de un resultado cuyo país no coincide (`test_geocode_descarta_un_pais_equivocado`);
- ambos proveedores caídos → lista vacía (sin excepción);
- caché (la segunda llamada no repite la petición);
- `prefer="nominatim"`;
- parseo y orden de la respuesta de Wikipedia con un cliente falso;
- descarte de sucesos, batallas y anexos en `find_places`.

### 7.2 Con red

- `test_geocodificacion_real_open_meteo`
- `test_busqueda_real_en_nominatim`
- `test_lugares_reales_desde_wikipedia`
- `test_herramienta_buscar_lugares_cita_la_fuente`

### 7.3 Script de verificación

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_tools.py
```

---

## 8. Evidencias

Salida real de `scripts/verify_tools.py` (10/12/2026, contra los servicios en vivo):

```text
[1] Geocodificacion Open-Meteo
  OK   encuentra Portoviejo -> Portoviejo, Manabi, Ecuador
  OK   pais y region -> Portoviejo, Manabi, Ecuador

[2] Geocodificacion Nominatim (respaldo, 1 req/s)
  OK   devuelve candidatos -> 2 resultado(s)
  OK   fuente Nominatim -> nominatim
       duracion de la busqueda: 12.28s (incluye rate limit/cache)

[3] Cache de geocodificacion
  OK   la segunda consulta usa cache -> 0.000s vs 12.28s

[4] Lugares de Wikipedia
  OK   encuentra articulos geolocalizados -> 8 lugares
  OK   incluye resumen, URL y distancia -> Museo y Archivo Historico de Portoviejo
       primero: Museo y Archivo Historico de Portoviejo (a 85 m del centro)

[5] Registro de herramientas
  OK   las cuatro herramientas registradas -> buscar_destino, buscar_documentos,
       buscar_lugares, consultar_clima

[6] Herramienta buscar_lugares
  OK   cita Wikipedia -> Lugares de interes cerca de Portoviejo, Manabi, Ecuador
  OK   incluye distancia -> si

[7] El agente usa una herramienta de lugares
  OK   usa al menos una herramienta -> buscar_documentos, buscar_lugares
  OK   responde con texto -> En Portoviejo y sus alrededores puedes visitar puntos
       de interes patrimonial, cultural y arquitectonico...
  OK   las fuentes llegan al resultado -> 4 fuente(s)

RESULTADO: todas las comprobaciones pasaron
```

Pruebas automáticas con red (`pytest -m network tests/test_tools.py`):

```text
tests/test_tools.py ....                                             [100%]
4 passed
```

---

## 9. Decisiones y límites

1. **Dos proveedores de geocodificación**: Open-Meteo es más estable, pero
   Nominatim entiende direcciones y lugares concretos. Se usan ambos según el
   caso.
2. **Caché por proceso**: suficiente para la demo; en un despliegue con
   varios workers se repetirían algunas consultas. Una caché compartida en
   Postgres sería una mejora futura.
3. **Wikipedia en español**: el proyecto responde en el idioma del usuario,
   pero los artículos geolocalizados se piden en español para mantener la
   coherencia del contenido. Añadir otros idiomas es un parámetro.
4. **Radio máximo 10 km**: límite de la API `geosearch`. Para áreas
   metropolitanas grandes se puede repetir la búsqueda por barrios.
5. **Sin claves**: las cuatro fuentes son gratuitas y sin registro; el límite
   real es la cuota y el rate limit, documentados y respetados.
