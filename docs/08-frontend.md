# GlobeGuide AI — FASE 9: frontend en TypeScript

> Estado: **implementado y compilando** (`tsc --noEmit` + `vite build`).
> Fecha: 2026-12-10

---

## 1. Objetivo

Construir la interfaz del producto en **React 19 + TypeScript 6 + Vite 8 +
Tailwind 4**, conectada al backend real (no a datos de ejemplo):

- registro e inicio de sesión con JWT;
- selector de destino (catálogo local + búsqueda externa);
- chat con historial persistente, Markdown y **panel de fuentes**;
- gestión de la base de conocimientos (subir, listar, ver fragmentos, borrar);
- estado del backend.

---

## 2. Estructura

```
frontend/src/
├── components/layout/
│   ├── AppShell.tsx          # barra lateral, cabecera y tarjeta de perfil
│   └── ProtectedRoute.tsx    # guarda de rutas privadas
├── hooks/
│   ├── useConversations.ts   # lista, detalle, crear, borrar, enviar
│   ├── useDestinations.ts    # catalogo + busqueda externa
│   ├── useDocuments.ts       # documentos y estadisticas
│   └── useHealth.ts
├── pages/
│   ├── Landing.tsx           # presentación con globo ASCII interactivo
│   ├── Login.tsx / Register.tsx
│   ├── Dashboard.tsx         # destino, métricas, hilos y base documental
│   ├── Profile.tsx           # cuenta, seguridad y sesión
│   ├── Destinations.tsx
│   ├── Documents.tsx
│   └── AgentChat.tsx
├── router/AppRouter.tsx      # rutas + lazy loading
├── services/                 # axios tipado por dominio
├── stores/                   # zustand: auth + destino activo
├── types/api.ts              # contrato con Pydantic
├── utils/asciiGlobe.ts       # proyección y sombreado del globo ASCII
├── utils/landMask.ts         # mapa de tierra Natural Earth 144x72
└── utils/validators.ts
```

### 2.1 Decisiones de estado

- **TanStack Query** para datos del servidor: caché, invalidación y estados
  de carga sin escribir reducers.
- **Zustand** para estado de cliente: sesión y destino activo (persistidos /
  compartidos entre pantallas).
- **React Router 7** con `createBrowserRouter` y páginas pesadas en `lazy`.

---

## 3. Rutas

| Ruta | Acceso | Pantalla |
|------|--------|----------|
| `/` | público | Presentación con globo terráqueo en ASCII |
| `/login`, `/register` | público | Autenticación |
| `/health` | público | Estado del backend |
| `/dashboard` | JWT | Panel: destino, métricas, hilos y base documental |
| `/perfil` | JWT | Cuenta, seguridad y sesión |
| `/destinos` | JWT | Selector de destino + búsqueda |
| `/documentos` | JWT | Base de conocimientos |
| `/chat` | JWT | Conversaciones y chat (`?conversacion=<id>` abre un hilo) |

`ProtectedRoute` comprueba la sesión restaurada y redirige a `/login`.

### 3.1 Landing ASCII

La portada (`Landing.tsx`) es una presentación del producto, no un formulario
de acceso. Todo el recorrido es claro y editorial —arena, azul profundo y
tipografía de titular— y el globo conserva una cara nocturna sobre una
tarjeta clara: el planeta oscuro se convierte en el punto de atención sin
romper el lenguaje visual del resto de la página.

- `utils/landMask.ts` contiene una rejilla equirectangular de **144 × 72**
  celdas generada a partir de Natural Earth 1:110m (dominio público). Se
  versiona como texto: no hay peticiones de red ni imágenes externas.
- `utils/asciiGlobe.ts` proyecta esa rejilla sobre una esfera ortográfica,
  ilumina cada punto desde arriba a la izquierda y elige un carácter según la
  luz recibida. El resultado son **dos capas** superpuestas: océano (puntos en
  azul tenue) y tierra (trazos densos en arena). La columna del mapa se
  desplaza 180° porque la rejilla empieza en -180, no en el meridiano de
  Greenwich.
- El globo **gira solo** y se puede **arrastrar** con el puntero o girar con
  las flechas del teclado. Respeta `prefers-reduced-motion` y expone una
  etiqueta accesible con la longitud visible.
- La tarjeta mide su propio ancho con `ResizeObserver`: usa una rejilla de
  **120 × 60** celdas en escritorio y **64 × 36** en tarjetas estrechas, y
  escala la tipografía monoespaciada para que el globo nunca desborde. Se
  actualiza a ~12 fps sin canvas ni WebGL: solo dos elementos `<pre>` y una
  función pura, así que no añade dependencias al bundle.
- El resto de la página presenta las cuatro capacidades, el flujo de un turno
  con una respuesta de ejemplo y los accesos a login/registro.

### 3.2 Panel y perfil

`AppShell.tsx` da al área privada una barra lateral con Panel, Destinos,
Conversaciones y Documentos. La tarjeta inferior abre `/perfil`, que
concentra los ajustes de la cuenta; no hay un acceso de configuración en la
navegación principal. En móvil la barra se convierte en una fila de accesos.

`Dashboard.tsx` cruza conversaciones y documentos para mostrar:

- el destino activo (se recupera de la conversación más reciente si Zustand
  está vacío tras el login);
- métricas reales: conversaciones, mensajes, documentos y fragmentos;
- conversaciones recientes con enlace directo a `/chat?conversacion=<id>`;
- los últimos documentos indexados y el acceso a la base de conocimientos.

`Profile.tsx` permite cambiar el nombre visible (`PATCH /api/auth/me`),
cambiar la contraseña (`POST /api/auth/me/password`), consultar los datos de
la cuenta y cerrar la sesión. La contraseña actual se verifica y un error no
cierra la sesión: el backend responde 422, no 401.

---

## 4. Chat persistente

`AgentChat.tsx`:

- barra lateral con las conversaciones del usuario (título, renombrar y borrar);
- `?conversacion=<id>` abre un hilo concreto desde el panel y mantiene la URL
  sincronizada al cambiar de conversación;
- historial cargado desde `GET /api/conversations/{id}`;
- envío a `POST /api/conversations/{id}/messages`;
- burbujas de usuario y de agente; Markdown con GFM;
- **fuentes desplegables** bajo cada respuesta:
  - `Documento` → título, ubicación y similitud;
  - `Herramienta` → nombre y salida;
  - `General` → nota;
- etiqueta de **alcance** (`ciudad`, `region`, `pais`, `global`) leída de
  `tool_trace.scope_label`, persistida con el mensaje;
- si no hay conversación activa, la primera pregunta crea una con el destino
  seleccionado;
- al recargar, el destino en memoria de Zustand se **rehidrata** desde la
  conversación activa, para que el encabezado y las nuevas preguntas sigan
  apuntando al mismo lugar;
- estado «El guía está consultando sus fuentes...» mientras responde.

El frontend **no guarda memoria**: solo muestra el historial que devuelve el
backend. La memoria de LangGraph vive en Neon.

---

## 5. Destinos

1. Catálogo jerárquico desde Neon: país → región (si existe) → ciudad.
2. **Búsqueda externa** (`/api/destinations/search`) para destinos que no
   están en el catálogo: muestra etiqueta, fuente (OpenStreetMap/Open-Meteo)
   y permite fijarlo como destino activo.
3. El destino se guarda en Zustand y se envía al crear la conversación.

---

## 6. Documentos

`Documents.tsx` + `useDocuments.ts`:

- subida multipart de PDF/TXT/MD con metadatos geográficos y categoría;
- estadísticas (documentos, fragmentos, por categoría y país);
- detalle con fragmentos y **número de dimensiones** del embedding (sin
  exponer los 768 floats);
- borrado con confirmación;
- errores del backend traducidos (`409` duplicado, `422` formato, etc.).

---

## 7. Cliente HTTP

`services/apiClient.ts`:

- base URL desde `VITE_API_URL` + `/api`;
- interceptor que añade `Authorization: Bearer` desde `localStorage`;
- interceptor de respuesta que convierte cualquier fallo en `ApiError`
  (`status`, `code`, mensaje legible);
- si el backend responde `401`, limpia el token;
- timeout de 120 s (180 s en subidas y chat) porque el agente puede encadenar
  LLM + RAG + herramientas.

Al montar la SPA se hace un `GET /` de calentamiento para despertar Render.

---

## 8. Verificación

```powershell
cd frontend
npm run build     # tsc --noEmit + vite build
```

Resultado esperado: 0 errores de tipos y bundle generado en `dist/`.

Además se verificó el flujo completo en Chromium contra el backend real:
registro, selección de destino (catálogo y búsqueda externa), chat con dos
turnos, renombrado, recarga con historial y borrado. El detalle está en
[`10-pruebas.md`](10-pruebas.md).

<!-- Evidencia real de npm run build y prueba E2E -->

---

## 9. Límites conocidos

1. **Sin SSR**: SPA con rewrite en Vercel. Suficiente para el proyecto.
2. **Token en `localStorage`**: práctico para una SPA; una cookie `HttpOnly`
   sería más segura frente a XSS y queda como mejora.
3. **Sin paginación de mensajes**: una conversación larga se carga completa.
4. **Sin editor de Markdown en las respuestas**: el agente responde en
   Markdown y se renderiza con `react-markdown` (GFM).
