# GlobeGuide AI — FASE 5: Modelos ORM y autenticación

> Estado: **completada y verificada** contra Neon real.
> Fecha: 2026-12-08

---

## 1. Objetivo de la fase

Crear los modelos de persistencia y el sistema de autenticación completo:
registro, inicio de sesión, cierre de sesión, perfil, rutas protegidas y
**separación real entre usuarios**, de modo que un usuario no pueda ver ni
tocar las conversaciones de otro.

---

## 2. Archivos creados

### Backend
| Archivo | Responsabilidad |
|---------|-----------------|
| `app/models/user.py` | Modelo ORM `User` |
| `app/models/conversation.py` | Modelo ORM `Conversation` (con `thread_id`) |
| `app/models/message.py` | Modelo ORM `Message` |
| `app/models/destination.py` | Modelo ORM `Destination` (catálogo geográfico) |
| `app/auth/password.py` | Hash y verificación con bcrypt |
| `app/auth/tokens.py` | Emisión y validación de JWT (HS256) |
| `app/auth/dependencies.py` | `get_current_user` como dependencia de FastAPI |
| `app/schemas/auth.py` | Contrato Pydantic de registro/login |
| `app/schemas/conversation.py` | Contrato Pydantic de conversaciones |
| `app/services/user_service.py` | Registro, autenticación, búsqueda de usuarios |
| `app/services/conversation_service.py` | CRUD de conversaciones **filtrado por usuario** |
| `app/api/routes/auth.py` | `register`, `login`, `logout`, `me` |
| `app/api/routes/conversations.py` | Listar, crear, leer, renombrar, borrar, historial |
| `app/api/routes/destinations.py` | Catálogo: países, regiones, ciudades |
| `tests/test_auth.py` | 20 pruebas de autenticación y aislamiento |
| `scripts/seed_destinations.py` | Carga del catálogo con coordenadas reales |
| `scripts/check_password_storage.py` | Comprueba que las contraseñas están hasheadas |
| `scripts/cleanup_test_users.py` | Borra las cuentas de prueba |

### Frontend
| Archivo | Responsabilidad |
|---------|-----------------|
| `src/utils/validators.ts` | Esquemas Zod con las mismas reglas que el backend |
| `src/services/authService.ts` | Cliente de autenticación + gestión del token |
| `src/stores/authStore.ts` | Store zustand de la sesión |
| `src/stores/destinationStore.ts` | Store del destino geográfico activo |
| `src/hooks/useDestinations.ts` | Hooks de consulta del catálogo |
| `src/components/layout/ProtectedRoute.tsx` | Guarda de rutas privadas |
| `src/pages/Login.tsx` | Vista de inicio de sesión |
| `src/pages/Register.tsx` | Vista de registro |
| `src/pages/Dashboard.tsx` | Panel principal del usuario |
| `src/pages/Destinations.tsx` | Selector país → región → ciudad |

---

## 3. Modelos de datos

Los modelos ORM se alinean exactamente con `database/schema.sql`, que ya se
había aplicado en Neon. `Base.metadata.create_all()` los crea de forma
idempotente en cada arranque del servidor.

| Tabla | Clave | Notas |
|-------|-------|-------|
| `users` | `id` UUID | `email` y `username` únicos, `password_hash` |
| `conversations` | `id` UUID | `user_id` con `ON DELETE CASCADE`, `thread_id` único |
| `messages` | `id` UUID | `sources` y `tool_trace` en JSONB, `seq` para ordenar |
| `destinations` | `id` UUID | jerarquía en columnas (no JSON) para poder indexar |

**`thread_id` ≠ `id`.** La conversación tiene dos identificadores: su `id`
público y su `thread_id`, que es la clave de hilo de LangGraph. Son UUID
distintos a propósito: el `thread_id` nunca se expone como identificador de
la conversación, de modo que no se puede adivinar desde fuera. En la FASE 8
guardará el checkpoint del agente.

**Cascadas.** `Conversation.messages` y `User.conversations` usan
`cascade="all, delete-orphan"`: al borrar un usuario o una conversación,
sus mensajes se borran solos. No quedan filas huérfanas.

---

## 4. Autenticación

### 4.1 Contraseñas

`passlib` + `bcrypt` 5.1.0 (rounds 12). Verificado en esta máquina: la
combinación funciona y genera hashes `$2b$12$...` con sal aleatoria.

```
$2b$12$hogiY80J59JtKFnoi.hbnucXC...   (usuario A)
$2b$12$DS3GqSC.D04mVLmNCp3oEOE0q...   (usuario B)
```

Dos usuarios con la misma contraseña tienen **hashes distintos**, porque
bcrypt genera una sal aleatoria por cada hash. El script
`check_password_storage.py` lo comprueba explícitamente: verifica que el
hash cumple el formato `$2b$<rounds>$<53 chars>` (sal + hash), lo que por
estructura descarta que sea texto plano, y que dos usuarios nunca comparten
hash.

**Ninguna contraseña está escrita en el repositorio.** Las pruebas generan
una contraseña aleatoria distinta en cada ejecución:

```python
def _contrasena_aleatoria() -> str:
    return f"Clave{secrets.token_hex(8)}9"
```

La cuenta de prueba se borra al terminar, pero una credencial fija en el
código puede acabar en un tutorial o en un README sin querer.

### 4.2 Tokens

JWT firmado con HS256 y `SECRET_KEY` (de las variables de entorno). El claim
`sub` lleva el `id` del usuario; `exp` la expiración (1440 min por defecto,
configurable). `decode_access_token` convierte token inválido, manipulado o
caducado en el **mismo** error, para no filtrar por qué falló.

### 4.3 `get_current_user`

Dependencia de FastAPI que resuelve el token de la cabecera `Authorization` y
devuelve el usuario. Distingue cuatro casos, cada uno con su código:

| Situación | Código HTTP | `code` |
|-----------|-------------|---------|
| Sin cabecera `Authorization` | 401 | `missing_credentials` |
| Esquema distinto de `Bearer` | 401 | `invalid_scheme` |
| Token invalido o caducado | 401 | `invalid_token` |
| El usuario ya no existe | 401 | `user_not_found` |
| La cuenta esta desactivada | 401 | `user_inactive` |

### 4.4 Cierre de sesión

El JWT es stateless: no hay lista de revocación, así que el cierre de sesión
es **del lado del cliente** (el navegador borra el token). El endpoint
`POST /api/auth/logout` existe para que el frontend tenga un contrato claro y
para poder añadir invalidación de tokens más adelante sin cambiar la interfaz.

---

## 5. Aislamiento entre usuarios — el punto crítico

La regla se aplica en **todas** las operaciones, en `conversation_service`:

```python
conversacion = db.get(Conversation, conversation_id)
if conversacion is None or conversacion.user_id != user_id:
    raise NotFoundError("La conversacion no existe.", "conversation_not_found")
```

Tres decisiones:

1. **Se filtra por `user_id` en la consulta**, no se filtra en el codigo de
   la ruta. Una sola puerta por la que pasa todo el acceso.
2. **Mismo error (404) si el recurso no existe o si es de otro usuario.** Si
   el de otro devolviera 403, un atacante podría enumerar qué
   identificadores existen. Con 404 no se confirma nada.
3. **`get_conversation` es la única forma de obtener una conversación.** La
   usan leer, renombrar, borrar y listar mensajes. No hay un segundo camino
   que se olvide del filtro.

El listado de conversaciones ni siquiera acepta un `user_id` como parámetro:
toma el del usuario autenticado de la dependencia.

### 5.1 Verificación por HTTP real

```
1. Registro de A                    -> 201, id y token
2. Registro de B                    -> 201, id y token
3. A crea una conversacion          -> id, thread_id
4. A ve sus conversaciones          -> 1 conversacion
5. B ve sus conversaciones          -> 0 conversaciones
6. B abre la conversacion de A      -> 404
7. Sin token                        -> 401
8. Contrasena en la BD              -> $2b$12$..., no aparece en claro
```

---

## 6. Validación de entradas

Las reglas viven en **dos** capas que se mantienen sincronizadas:

| Regla | Backend (Pydantic) | Frontend (Zod) |
|-------|--------------------|----------------|
| Correo con formato válido | `email_valido` | `emailSchema` |
| Correo normalizado a minúsculas | `email_valido` | `.transform()` |
| Usuario de 3–64 caracteres, `[a-zA-Z0-9_.-]` | `username_valido` | `usernameSchema` |
| Contraseña de 8+ caracteres | `Field(min_length=8)` | `passwordSchema` |
| Contraseña con letra y número | `password_valido` | dos `.refine()` |

Duplicar las reglas no es el ideal, pero es lo que permite al usuario ver el
error **antes** de viajar al servidor. El frontend valida primero y el
backend vuelve a validar: la validación del cliente es una comodidad, nunca
una garantía.

### 6.1 Un hallazgo del tipado estricto

`exactOptionalPropertyTypes: true` (activo en el `tsconfig.json`) rechazó
este código:

```ts
await register(validado.data)   // full_name?: string | undefined
```

El backend declara `full_name?: string` (sin `undefined`), así que enviar la
clave con valor `undefined` no era válido. La corrección fue no enviar la
clave cuando el campo está vacío, en vez de relajar el tipado:

```ts
const { full_name: fullNameEnviado, ...resto } = validado.data
const payload: RegisterPayload = {
  ...resto,
  ...(fullNameEnviado ? { full_name: fullNameEnviado } : {}),
}
```

---

## 7. Catálogo de destinos

`scripts/seed_destinations.py` carga 89 destinos de 10 países. **Las
coordenadas no son inventadas**: se obtienen de la API de geocodificación de
Open-Meteo en el momento de la carga.

```
Lugares en el catalogo: 89
Con coordenadas: 88
AR: 7   CO: 7   EC: 15   ES: 12   FR: 8
IT: 8   JP: 7   MX: 8    PE: 7    US: 10
```

El único sin coordenadas es *Machu Picchu*, que es un sitio arqueológico y no
una ciudad: el geocodificador no lo reconoce como población.

El script es **idempotente**: se puede volver a ejecutar sin duplicar filas.

---

## 8. Frontend: sesión y rutas protegidas

### 8.1 Store de sesión (zustand)

El token vive en `localStorage` para sobrevivir a un refresco de página. Al
cargar la aplicación, `SessionBootstrap` llama a `restore()`, que valida el
token contra `/api/auth/me`. Si el token caducó, se borra y el usuario vuelve
al login.

Sin esa revalidación, la aplicación creería que el usuario sigue dentro y
las rutas privadas fallarían más tarde con un error confuso.

### 8.2 Guarda de rutas

`ProtectedRoute` espera a que la revalidación termine (`isLoading`) antes de
decidir. Es un detalle que se pierde fácil: si redirigiera al login mientras
`isLoading` es `true`, al recargar la página el usuario sería expulsado
aunque su token fuera válido.

Las rutas privadas cuelgan de ella como hijas en el `createBrowserRouter`, de
modo que la guarda se aplica a todo el subárbol.

### 8.3 Carga diferida

`Dashboard`, `Destinations` y `AgentChat` se cargan con `React.lazy`. El
bundle principal se queda en **500 kB (157 kB gzip)** y `react-markdown` en un
chunk aparte de **171 kB**. Sin la carga diferida, el bundle principal llegaba
a 579 kB y Vite avisaba del tamaño.

---

## 9. Evidencias de verificación

### 9.1 Pruebas de pytest — 20/20

```
test_registro_devuelve_token_y_usuario PASSED
test_registro_rechaza_email_duplicado PASSED
test_registro_rechaza_correo_invalido PASSED
test_registro_rechaza_contrasena_corta PASSED
test_registro_normaliza_el_correo PASSED
test_login_correcto PASSED
test_login_con_contrasena_incorrecta PASSED
test_login_con_correo_inexistente PASSED
test_me_sin_token_devuelve_401 PASSED
test_me_con_token_invalido_devuelve_401 PASSED
test_me_devuelve_el_usuario_autenticado PASSED
test_conversaciones_exigen_autenticacion PASSED
test_usuario_b_no_ve_las_conversaciones_de_a PASSED
test_usuario_b_no_puede_abrir_la_conversacion_de_a PASSED
test_usuario_b_no_puede_renombrar_ni_borrar_la_conversacion_de_a PASSED
test_crear_conversacion_asigna_thread_id_unico PASSED
test_renombrar_conversacion PASSED
test_borrar_conversacion PASSED
test_contrasena_se_guarda_hasheada PASSED
test_logout_requiere_autenticacion PASSED

20 passed in 110.42s
```

Las pruebas usan la base de datos real de Neon y **borran los usuarios que
crean** al terminar, para no dejar basura.

### 9.2 Comprobación de contraseñas

```
Usuarios registrados: 2
  usuario: pa_639c017d <prueba-639c017d-a@example.com>
    hash: $2b$12$hogiY80J59JtKFnoi.hbnucXC...
    algoritmo bcrypt: True
  usuario: pb_639c017d <prueba-639c017d-b@example.com>
    hash: $2b$12$DS3GqSC.D04mVLmNCp3oEOE0q...
    algoritmo bcrypt: True

  OK: los 2 hashes son distintos (sal aleatoria por usuario)
```

### 9.3 Verificación visual en el navegador

- `/register` — el formulario renderiza con todos los campos y sus pistas.
- `/login` → `/dashboard` — el inicio de sesión funciona y el panel muestra
  los datos reales del usuario (*"Hola, Usuario A"*, su correo, fecha de
  alta).
- `/destinos` — los 10 países cargan desde la base de datos. Al elegir
  **Ecuador** aparecen sus 15 ciudades y el resumen pasa a
  *"Ecuador"*; al elegir **Portoviejo** pasa a *"Portoviejo > Ecuador"*.
- Recarga de página en `/destinos`: la guarda revalida la sesión y deja
  pasar (no expulsa al usuario).
- **Consola del navegador sin errores ni warnings** en todas las vistas.

### 9.4 Limpieza

`scripts/cleanup_test_users.py` borró las 2 cuentas de prueba y su
conversación de Neon. Base de datos verificada: **0 usuarios**.

---

## 10. Endpoints disponibles

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/auth/register` | — | Registra un usuario y devuelve su token |
| POST | `/api/auth/login` | — | Inicia sesión |
| POST | `/api/auth/logout` | ✅ | Cierra sesión |
| GET | `/api/auth/me` | ✅ | Perfil del usuario autenticado |
| PATCH | `/api/auth/me` | ✅ | Actualiza el nombre visible del perfil |
| POST | `/api/auth/me/password` | ✅ | Cambia la contraseña verificando la actual |
| GET | `/api/conversations` | ✅ | Conversaciones del usuario |
| POST | `/api/conversations` | ✅ | Crea una conversación |
| GET | `/api/conversations/{id}` | ✅ | Conversación con su historial |
| PATCH | `/api/conversations/{id}` | ✅ | Renombra la conversación |
| DELETE | `/api/conversations/{id}` | ✅ | Borra la conversación |
| GET | `/api/conversations/{id}/messages` | ✅ | Historial de mensajes |
| GET | `/api/destinations/countries` | — | Países del catálogo |
| GET | `/api/destinations/regions` | — | Regiones de un país |
| GET | `/api/destinations/cities` | — | Ciudades de un país |

El chat real (`POST /api/conversations/{id}/messages`) llega en la FASE 8,
cuando el agente tenga `thread_id` y memoria persistente.

---

## 11. Incidencias encontradas y corregidas

| Incidencia | Causa | Corrección |
|---|---|---|
| `exactOptionalPropertyTypes` rechazó el payload de registro | `full_name?: string \| undefined` no es asignable a `full_name?: string` | La clave solo se envía si tiene valor |
| El helper `require_self_or_admin` referenciaba `is_admin` | Campo que no existe en el modelo ni en el esquema | Helper eliminado: el aislamiento se garantiza filtrando por `user_id` |
| `_consultar_catalogo` devolvía un context manager con nombre engañoso | Nomenclatura confusa | Cada endpoint abre su propio `session_scope()` |
| El navegador bloquea el formulario por tener campo de contraseña | La protección de credenciales del navegador | Autorización del usuario para usar la cuenta de prueba |

---

## 12. Comandos para reproducir

```powershell
cd backend

.\.venv\Scripts\python.exe -m pytest tests\test_auth.py   # 20/20
.\.venv\Scripts\python.exe scripts\check_password_storage.py
.\.venv\Scripts\python.exe scripts\seed_destinations.py   # catalogo (idempotente)
.\.venv\Scripts\python.exe scripts\cleanup_test_users.py  # borra cuentas de prueba
```

```powershell
cd frontend
npm run build    # incluye tsc --noEmit
```

---

## 13. Qué queda para las siguientes fases

- **FASE 6:** ingesta de documentos, chunking, embeddings y pgvector; la
  herramienta de búsqueda entra en `registry.py`.
- **FASE 7:** Nominatim y puntos de interés.
- **FASE 8:** `PostgresSaver` como checkpointer, `thread_id` por conversación
  y el endpoint `POST /api/conversations/{id}/messages`. El `thread_id` ya
  se genera y se persiste: la FASE 8 solo tiene que connectarlo.
- **FASE 9:** barra lateral con las conversaciones, historial visible y
  carga de documentos desde la interfaz.
