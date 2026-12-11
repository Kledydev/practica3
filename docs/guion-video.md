# Guion del vídeo de demostración

**Duración objetivo:** 4-6 minutos.
**Requisito:** mostrar la URL pública, el usuario de prueba y las evidencias
principales (RAG, herramienta, historial y dos usuarios).

---

## 1. Antes de grabar

- Usar la **URL pública** desplegada, no `localhost`.
- Tener a mano la cuenta de prueba (`docente@globeguide.ai`) y su contraseña
  (se entrega por el texto de la entrega, no en el repositorio).
- Ventana del navegador a 1920 × 1080, zoom al 100 % y sin pestañas personales.
- Cerrar notificaciones del sistema.
- Comprobar que la portada y `/api/health` responden antes de grabar.

### Herramientas recomendadas

| Herramienta | Cuándo usarla |
|-------------|----------------|
| **OBS Studio** (gratis) | Grabación local sin límite de tiempo, pantalla + micrófono. |
| **Loom** (gratis, extensión) | La opción más rápida: pantalla + cámara + enlace para compartir. |
| **Grabadora de pantalla de Windows** (`Win + Shift + S` → vídeo) | Sin instalar nada; suficiente para una demo corta. |
| **QuickTime** (macOS) | Alternativa nativa en Mac. |

> No hace falta edición: con cortes entre escenas y una voz clara es
> suficiente. Si se graba sin micrófono, añadir rótulos con el texto clave.

---

## 2. Guion escena por escena

### 0:00 — Portada (20 s)

- Abrir la URL pública. Mostrar la barra de direcciones (queda claro que es
  el despliegue).
- Arrastrar el globo ASCII unos segundos.
- Decir: «GlobeGuide AI es un guía turístico con RAG, memoria persistente y
  herramientas en vivo. Todo lo que responde se puede comprobar».

### 0:20 — Registro o inicio de sesión (30 s)

- Ir a **Entrar** e iniciar sesión con la cuenta de prueba.
- Mostrar el panel y decir que cada usuario ve solo sus conversaciones.

### 0:50 — Panel (40 s)

- Señalar el destino activo y las métricas reales (conversaciones, mensajes,
  documentos y fragmentos).
- Mostrar las conversaciones recientes y la base de conocimientos.
- Abrir **Mi perfil y ajustes** (tarjeta inferior izquierda): explicar que la
  configuración de la cuenta vive ahí, no en el menú principal.
- No grabar la contraseña al escribirla.

### 1:30 — Elegir destino (25 s)

- Ir a **Destinos** y elegir país → ciudad (o buscar «Portoviejo, Ecuador»).
- Pulsar **Hablar con el guía**.

### 1:55 — RAG con fuentes (60 s)

- Preguntar: «¿Qué puedo hacer durante tres días en Portoviejo? Cita la guía
  de la ciudad».
- Al responder, desplegar **Fuentes** y leer en voz alta: documento,
  ubicación y similitud. Señalar la etiqueta de **alcance: ciudad**.

### 2:55 — Herramienta externa (45 s)

- Preguntar: «¿Qué tiempo hará mañana en Portoviejo? Consulta el clima real».
- Desplegar la fuente y mostrar que es de tipo **Herramienta**
  (`consultar_clima`, Open-Meteo), distinta de las fuentes documentales.

### 3:40 — Historial y memoria (45 s)

- Recargar la página (`F5`). Mostrar que el historial y el destino se
  recuperan del backend.
- Abrir la conversación anterior y preguntar: «Si llueve el segundo día, ¿qué
  plan bajo techo me recomiendas?».
- Señalar que el agente recuerda el itinerario y el pronóstico sin repetirlos.

### 4:25 — Dos usuarios (30 s)

- Cerrar sesión y entrar con la segunda cuenta (`segundo@globeguide.ai`).
- Mostrar que su historial está vacío: no ve las conversaciones de la primera
  cuenta.

### 4:55 — Cierre (15 s)

- Volver al panel, mostrar el nombre de la URL pública y despedirse.
- Mencionar el repositorio y que el informe está adjunto.

---

## 3. Qué debe quedar visible

- [ ] URL pública en la barra de direcciones.
- [ ] Panel con métricas y perfil.
- [ ] Respuesta RAG con documento, fuente y similitud.
- [ ] Respuesta con herramienta externa (Open-Meteo).
- [ ] Historial tras recargar y conversación continuada.
- [ ] Segundo usuario con historial propio vacío.

## 4. Errores que conviene evitar

- Enseñar claves, tokens o la consola con secretos.
- Grabar `localhost` en lugar de la URL desplegada.
- Cortar antes de que se desplieguen las fuentes.
- Grabar en vertical o con notificaciones personales.
