# Documentación técnica — ProspectIA

## 1. Arquitectura general

```
Navegador (setter)
      │  HTTPS
      ▼
Cloudflare                          ← proxy externo, fuera del repo
      │
      ▼
nginx del HOST (fuera del repo, en el servidor directamente)
      │  proxy_pass a 192.168.10.8:8080
      ▼
docker-compose (este repo, docker-compose.yml)
  ┌─────────────────────────────────────────────┐
  │  frontend (nginx + build de React)           │
  │   - sirve los archivos estáticos             │
  │   - proxy /api/* → backend:8000              │
  │   - frontend/nginx.conf                      │
  └───────────────────┬───────────────────────────┘
                       │ red interna (subnet fijo 172.28.0.0/24)
                       ▼
  ┌─────────────────────────────────────────────┐
  │  backend (FastAPI + uvicorn)                 │
  │   - backend/app/main.py                      │
  └───────────────────┬───────────────────────────┘
                       │
                       ▼
  ┌─────────────────────────────────────────────┐
  │  db (Postgres 17)                            │
  │   - puerto 5433 solo en 127.0.0.1 (admin     │
  │     por túnel SSH, nunca expuesto)           │
  └─────────────────────────────────────────────┘
```

**Por qué hay dos nginx.** El nginx del host y el nginx del contenedor `frontend` son cosas distintas. El del host no está en este repositorio — vive directamente en el servidor y lo administra quien tenga acceso a él — y fue el que causó el incidente de los 504 en llamadas largas: le faltaban `client_max_body_size` y `proxy_read_timeout`, cortando la conexión antes de que el backend terminara de responder. El nginx del contenedor (`frontend/nginx.conf`) ya trae esos valores ajustados (`client_max_body_size 30m`, `proxy_read_timeout 900s`), pero eso no sirve de nada si la capa de enfrente corta primero.

**Red interna fija.** `docker-compose.yml` fija el subnet en `172.28.0.0/24` (sección `networks.default.ipam`) en vez de dejar que Docker asigne uno dinámico. Esto es necesario para que el backend pueda confiar en `TRUSTED_PROXY_IPS=172.28.0.0/24` y así calcular la IP real de cada usuario a partir del encabezado `X-Forwarded-For` que manda el nginx del contenedor — sin esto, el limitador de solicitudes (sección 7) agruparía a todos los usuarios bajo una sola IP.

**Importante al desplegar:** si se cambia la configuración de red en `docker-compose.yml`, hay que bajar y volver a levantar los contenedores (`docker compose down && docker compose up -d --build`), no solo `up -d --build` — de lo contrario puede quedar un contenedor viejo colgado de la red anterior, con errores de resolución de DNS entre contenedores (`failed to resolve host db`).

---

## 2. Backend por capas

`backend/app/` sigue una separación de responsabilidades:

```
routes/        → reciben la petición HTTP, validan el esquema de entrada/salida
  ↓
services/      → la lógica de negocio real (call_service.py es el más grande)
  ↓
repositories/  → únicamente acceso a la base de datos (SQL vía psycopg)
  ↓
database/      → conexión a Postgres
```

`schemas/` (Pydantic) define los contratos de entrada/salida de cada endpoint, independiente de las capas anteriores. `security/` (JWT, hash de contraseñas, rate limiting) y `ai/` (proveedor de OpenRouter, construcción de prompts, validación de la respuesta del modelo) son transversales, usados desde `services/`.

Esta separación permite, por ejemplo, que `call_service.py` no sepa nada de SQL (eso vive en `call_repository.py`), y que agregar un segundo proveedor de IA (ya existe un stub en `ai/providers/ollama_provider.py`) no requiera tocar las rutas.

---

## 3. Procesamiento en segundo plano

**El problema que resuelve.** Transcribir y analizar una llamada real puede tardar varios minutos. Si eso corriera dentro de la misma petición HTTP de subida de audio, cualquier proxy con un timeout más corto que eso (Cloudflare, el nginx del host) corta la conexión antes de que termine — el navegador del setter ve un error aunque el backend sí haya terminado de procesar.

**La solución.** `POST /calls/:id/audio` (y los reintentos de transcripción/análisis) responden de inmediato, y el trabajo real se manda a un `ThreadPoolExecutor` dedicado (`backend/app/services/background_executor.py`), separado del pool compartido que usa FastAPI/uvicorn para servir el resto de la API:

```python
# background_executor.py
_executor = ThreadPoolExecutor(
    max_workers=config.BACKGROUND_PROCESSING_WORKERS,
    thread_name_prefix="call-audio-processing",
)
```

Está separado del pool compartido a propósito: antes, procesar una subida ocupaba un hilo del pool compartido durante todo el tiempo que tardaba transcribir + analizar — una ráfaga de subidas podía dejar ese pool sin hilos libres para peticiones normales (listados, polling, panel de admin).

**Cómo se entera el frontend.** El frontend hace polling (`pollCallStatus` en `App.jsx`) contra `GET /calls/:id` hasta que el estado de la llamada llega a uno terminal (`analyzed`, `analysis_failed`, `transcription_failed` — ver sección 6).

---

## 4. Transcripción (Whisper)

`backend/app/services/whisper_service.py`, usando `faster-whisper` (CTranslate2) con el modelo `small`, cómputo `int8` (balance de precisión/velocidad adecuado para CPU).

- **`vad_filter=True`** (`whisper_service.py:68`): filtra silencio/ruido antes de transcribir. Sin esto, un tramo largo de silencio (p. ej. una llamada que se queda grabando después de colgar) puede hacer que el modelo "alucine", repitiendo la misma palabra cientos de veces en vez de reconocer que no hay voz — visto en un caso real en producción.
- **`beam_size=2`** (configurable vía `WHISPER_BEAM_SIZE`): el default recomendado por el modelo es 5. Se probó con llamadas reales que 2 da una transcripción prácticamente idéntica a 5, mientras que 1 sí mostró degradación real (una palabra alucinada, un cambio de significado). 2 es el punto de equilibrio entre tiempo de CPU y precisión.

---

## 5. Proveedor de IA (OpenRouter)

`backend/app/ai/providers/openrouter_provider.py`. Dos mecanismos de resiliencia independientes, que no deben confundirse:

**a) Fallback de modelo a nivel de OpenRouter.** Si `OPENROUTER_FALLBACK_MODELS` tiene valor, la petición manda `"models": [modelo_principal, *fallbacks]` en vez de `"model": modelo_principal` (`openrouter_provider.py:151-158`). OpenRouter intenta el primero y, si falla **del lado del proveedor** (modelo caído, saturado), pasa al siguiente dentro de la misma petición. No cubre: modelo con ID inexistente de forma permanente a nivel de cuenta/créditos insuficientes — eso no es una falla "del proveedor", es un error de la petición en sí.

**b) Reintentos propios de la aplicación.** `SummaryService` (`backend/app/ai/summary_service.py`) reintenta hasta 3 veces ante respuesta vacía, tokens filtrados, o fallo de validación del JSON esperado — independiente de (a), y es lo único que cubre esos casos.

**Mensajes de error diferenciados.** `CallService._analysis_failure_message()` (`call_service.py`) traduce cada tipo de fallo a un mensaje distinto y accionable para quien lo ve, en vez de un texto genérico igual para cualquier causa — créditos agotados, configuración faltante, timeout, respuesta inválida del modelo, o validación fallida muestran mensajes distintos, cada uno indicando si conviene reintentar, esperar, o contactar al administrador. `SummaryService` ya reintentó automáticamente antes de llegar aquí (ver `MAX_RETRIES`), así que estos mensajes asumen que ese reintento ya se agotó.

Este mensaje se guarda en `calls.analysis_failure_message` (migración `006_add_analysis_failure_message_to_calls.sql`) y se limpia al tener éxito un análisis posterior. Es necesario persistirlo porque la respuesta inmediata de `retry_analysis` ya no es la que el frontend termina mostrando (sección 3: hace polling sobre `GET /calls/:id` en vez de leer esa respuesta) — sin guardarlo, el mensaje calculado se perdía y la pantalla mostraba siempre el mismo texto genérico (`STATUS_FALLBACK_MESSAGES` en `App.jsx`) sin importar la causa real.

**Notas para siguiente contacto (`notas_seguimiento`).** Campo adicional del JSON de análisis, separado de las 15 preguntas de calificación: captura info que el prospecto comparte y que no suma ni resta puntos, pero sirve para retomar el contacto (viajes, mejor horario, cambio de interlocutor, etc.). Se evalúa sin importar si `llamada_evaluable` es `true` o `false` — en una llamada no evaluable suele ser lo único aprovechable. Definido en tres lugares que deben mantenerse en sync: el prompt (`PROMPT_IA.md`, sección "NOTAS PARA SIGUIENTE CONTACTO"), el schema de function-calling (`openrouter_provider.py::_analysis_schema`, como `string_array` requerido) y la normalización en `SummaryValidator._normalize_notas_seguimiento` (a diferencia de los campos de calificación, este se normaliza en vez de rechazar el análisis si el modelo lo omite o lo manda mal — faltante o inválido simplemente se vuelve `[]`). Cuando no está vacío, `SummaryValidator._append_notas_seguimiento` lo agrega como sección final de `resumen_para_crm` (`NOTAS PARA SIGUIENTE CONTACTO`); si está vacío, la sección se omite por completo en vez de mostrarse con un placeholder. El frontend lo lee de `ai_json.notas_seguimiento` (`utils/analysis.js::getAnalysisViewModel`) y lo muestra como tarjeta aparte tanto en el resultado evaluable como en el no evaluable.

**Verificación al arrancar.** Desde `main.py` (`_check_openrouter_model`), el backend consulta el catálogo de OpenRouter al arrancar y compara contra `OPENROUTER_MODEL`/`OPENROUTER_FALLBACK_MODELS` configurados, dejando un error claro en el log si alguno ya no existe. Esto se agregó después de que `inclusionai/ling-3.0-flash-fin` dejó de existir en el catálogo sin aviso, lo que hizo fallar el análisis de IA en silencio para cada llamada nueva durante varios días antes de notarse. Detalle de verificación manual y qué hacer si vuelve a pasar: ver la sección correspondiente en la documentación de configuración de la clave de OpenRouter.

---

## 6. Base de datos — estados de una llamada

`backend/app/models/call_status.py` centraliza los valores que `call_repository.py` escribe en `calls.status` (antes estaban repetidos como strings sueltos en varios archivos, con riesgo de typo no detectado hasta tiempo de ejecución):

```
REGISTERED → PROCESSING → TRANSCRIBED → ANALYZED
                 │                          │
                 ▼                          ▼
      TRANSCRIPTION_FAILED          ANALYSIS_FAILED
```

`REGISTERED` es el único estado que no tiene audio asociado todavía (la llamada se registró pero se abandonó antes de grabar) — el frontend lo trata como no recuperable, sin iniciar polling. Los estados terminales desde el punto de vista del frontend (`TERMINAL_CALL_STATUSES` en `App.jsx`) son `analyzed`, `analysis_failed` y `transcription_failed`: al llegar a cualquiera de estos, el polling se detiene.

---

## 7. Rate limiting

`backend/app/security/rate_limit.py` — ventana deslizante (sliding window) en memoria, con una regla independiente por tipo de endpoint (`RATE_LIMIT_ANALYSIS_*`, `RATE_LIMIT_AUDIO_*`, `RATE_LIMIT_AUTH_*`, etc.), cada una con su propio diccionario y lock. Están separadas a propósito: un setter agotando su límite de reintentos de análisis no debe bloquearlo también para subir audio o iniciar sesión.

La IP de cada usuario se calcula a partir de `X-Forwarded-For`, confiando solo en el rango `TRUSTED_PROXY_IPS` (ver sección 1) — sin esto, cualquier cliente podría mandar su propio `X-Forwarded-For` falso y esquivar el límite.

Al exceder el límite, la respuesta `429` incluye el encabezado `Retry-After` con los segundos exactos restantes de la ventana.

---

## 8. Autenticación

JWT (`python-jose`) + bcrypt (`passlib`). Piezas relevantes: `security/jwt.py`, `security/password.py`, `services/auth_service.py`, `routes/auth.py`.

**Login (`AuthService.login`).** Busca el usuario, verifica contraseña con `verify_password`, y si todo es válido firma un JWT con `sub` (username), `user_id`, `role` y `tv` (token_version). Expira en `JWT_EXPIRE_MINUTES` (480 = 8h), o 7 días si `remember_me`.

**Mitigación de timing attack.** `verify_password` corre siempre, exista o no el usuario — contra `DUMMY_PASSWORD_HASH` (un hash válido de una contraseña que nadie tiene) cuando no existe o está inactivo. Sin esto, el tiempo de respuesta de `/api/auth/login` por sí solo delata qué usernames son reales (bcrypt tarda ~200ms; un early-return no). Mismo patrón en ambos lados: no hay mensaje distinto para "usuario no existe" vs "contraseña incorrecta", solo "Credenciales inválidas".

**Validación en cada request (`get_current_user`, `security/jwt.py`).** La firma del JWT solo prueba que el token es auténtico, no que sigue siendo válido *ahora* — puede durar hasta 7 días. Por eso cada request re-consulta `is_active`, `role` y `token_version` en la base de datos (un solo SELECT indexado por `user_id`, vía `UserRepository.get_auth_state`):

- `role` se toma de esta consulta, no del claim del propio token — un cambio de rol aplica en el siguiente request, no hasta que expire el token viejo.
- `token_version` debe coincidir con el de la base de datos. `update_password` (`user_repository.py`) la incrementa en cada cambio de contraseña — así, cambiar la contraseña invalida de inmediato cualquier token viejo ya emitido, sin necesidad de una lista de tokens revocados.
- `is_active=false` corta el acceso sin esperar a que expire el token (p. ej. al desactivar una cuenta).

**Autorización.** `require_admin` envuelve a `get_current_user` y además exige `role == "admin"` — usado como dependencia de FastAPI en las rutas de `routes/admin.py`.

---

## 9. Endpoints de la API

**`routes/calls.py`** (`/api/calls`, requiere `get_current_user`):

| Método y ruta | Qué hace |
|---|---|
| `POST /` | Crea el registro de una llamada (datos del prospecto, antes de grabar) |
| `PUT /{id}` | Edita los datos de una llamada existente |
| `POST /{id}/start` | Marca el momento real en que empezó la grabación |
| `GET /` | Lista llamadas (paginado, búsqueda, filtro por estado) |
| `GET /stats` | Estadísticas agregadas para el panel |
| `GET /{id}` | Detalle de una llamada |
| `POST /{id}/audio` | Sube el audio — responde de inmediato, procesa en segundo plano (ver sección 3) |
| `POST /{id}/analysis` | Reintenta el análisis de IA sobre la transcripción ya guardada |
| `POST /{id}/transcription/retry` | Reintenta la transcripción sobre el audio ya guardado |
| `GET /{id}/audio/stream` | Sirve el audio para reproducirlo en el navegador |
| `GET /{id}/audio/download` | Descarga el audio |
| `GET /{id}/transcription/download` | Descarga la transcripción en texto plano |

**Scoping por rol.** Cada handler calcula `user_id = None if current_user["role"] == "admin" else current_user["user_id"]` antes de llamar al servicio — un admin ve/opera sobre cualquier llamada (`user_id=None`), un setter solo sobre las suyas. El filtro real ocurre en `call_repository.py` (la condición `WHERE user_id = %s` se omite cuando es `None`), no en la ruta — así que un endpoint nuevo que olvide este cálculo expondría datos de otros usuarios sin que la capa de autenticación lo detecte, al venir ya autenticado.

**`routes/admin.py`** (`/api/admin`, requiere `require_admin`, rol admin):

| Método y ruta | Qué hace |
|---|---|
| `GET /test` | Verifica que el token tiene rol admin (sin efectos) |
| `GET /users` | Lista todos los usuarios |
| `POST /users` | Crea un usuario — `409` si el username ya existe (`UniqueViolation`) |
| `PATCH /users/{id}/status` | Activa/desactiva un usuario |
| `PATCH /users/{id}/password` | Resetea la contraseña de un usuario |

**Protección contra auto-desactivación.** `AdminService.update_user_status` rechaza con `400` si `user_id == current_user_id and not is_active` — sin esto, un admin podría desactivar su propia cuenta y quedar sin forma de reactivarla (no hay registro público, ver `services/bootstrap.py`).

---

## 10. Almacenamiento de archivos

Solo el **audio** se guarda como archivo (`AudioService`, `backend/app/services/audio_service.py`), en `AUDIO_STORAGE_PATH` (montado como volumen Docker — ver `docker-compose.yml`, `./storage:/app/storage`). Transcripción y análisis de IA se guardan **solo en la base de datos** (columnas `transcription`/`ai_json` en `calls`), nunca en disco — `TRANSCRIPTION_STORAGE_PATH`/`SUMMARY_STORAGE_PATH` están definidas en `docker-compose.yml` pero no las usa ningún código; son variables muertas.

**Validación durante el guardado, no al final.** `AudioService.save()` lee el archivo en chunks de 1MB y valida cada uno a medida que llega (`validate_audio_chunk`), en vez de guardar todo y validar después:

- **Tamaño** (`MAX_AUDIO_SIZE_BYTES = 25MB`): corta apenas se excede, no hasta terminar de recibir un archivo enorme.
- **Firma del archivo** (`_has_expected_audio_signature`, solo en el primer chunk): compara los bytes mágicos reales (`RIFF`/`WAVE` para WAV, `\x1a\x45\xdf\xa3` para WebM, `ftyp` para M4A, etc.) contra el `Content-Type` declarado — un archivo renombrado o con tipo MIME falsificado no pasa, aunque la extensión sea la correcta.

Si cualquier validación falla a medio guardado, se borra el archivo parcial (`except: ... self.delete(file_path)`) — nunca queda un archivo corrupto/truncado ocupando el nombre.

**Defensa contra path traversal.** `get_stored_path()` resuelve la ruta y exige que quede dentro de `storage_path` (`path.relative_to(self.storage_path)`, lanza `404` si no) — relevante porque la ruta del archivo de cada llamada se arma a partir de datos que en algún punto vinieron del cliente (nombre del prospecto, ver `utils/filenames.py`).

**Nombres de archivo.** `generate_audio_name()` combina `slugify(nombre_prospecto)` + fecha + `call_id` + un sufijo random de 8 caracteres (`uuid4()[:8]`) — el sufijo evita colisiones entre dos llamadas con el mismo prospecto el mismo minuto; `slugify()` quita acentos/ñ y cualquier caracter fuera de `[a-z0-9_]`, así que el nombre del prospecto nunca llega crudo al nombre de archivo ni a una ruta del sistema.

---

## 11. Panel de administración

`AdminService`/`AdminRepository` (`backend/app/services/admin_service.py`, `admin_repository.py`) — gestión de usuarios (`role` es `admin` o `setter`). Sin autorregistro: la única forma de crear el primer usuario es `ensure_admin_bootstrap()` (`services/bootstrap.py`), que se corre una vez al arrancar (`main.py`, lifespan) y solo actúa si la tabla `users` está vacía — toma `ADMIN_USERNAME`/`ADMIN_PASSWORD` del `.env`, nunca sobreescribe un admin ya existente. De ahí en adelante, todo usuario nuevo se crea desde el panel (`POST /api/admin/users`), ya autenticado como admin.

**`token_version` se incrementa en cada operación administrativa que afecta el acceso de un usuario** — `update_user_status` (activar/desactivar) y `update_user_password` (reset de contraseña) en `admin_repository.py`, igual que el cambio de contraseña propio (sección 8). Esto invalida de inmediato cualquier token ya emitido para ese usuario. Importante: esto aplica también al **reactivar**, no solo al desactivar — sin eso, un token emitido antes de una desactivación (robado, o de una sesión nunca cerrada) volvería a ser válido en cuanto is_active regresara a true, sin que el usuario tuviera que volver a iniciar sesión.

Reglas de negocio ya cubiertas en la sección 9: no autodesactivación, y `409` al crear un username duplicado.

---

## 12. Frontend

React 19 + Vite + React Router. Todo el core vive en un solo componente (`App.jsx`, ~1550 líneas) montado en varias rutas distintas (`router/AppRouter.jsx`) — no hay un árbol de componentes por ruta: `App` deriva su propia "vista" (`getViewFromPath`) a partir de `window.location.pathname`. React Router aquí decide solo *qué URL existe*, no qué se renderiza.

**Estado: un único `useReducer`.** `appReducer` en `App.jsx` centraliza todo el estado de la pantalla (`currentCall`, `analysisResult`, `currentStep`, flags de polling, etc.). La mayoría de las acciones tiene una rama explícita; el reducer cae a un fallback genérico al final (`return { ...state, [action.type]: action.value }`) para sets simples de un campo — por eso en el código se ven `dispatch({ type: "isProcessing", value: false })` sin una rama `if` correspondiente: ese patrón pasa directo por el fallback.

**Máquina de pasos.** `currentStep` recorre `"record" → "process" → "summary"` — grabar, procesar (subiendo/transcribiendo/analizando), ver resultado. `isHistoryView` distingue si se llegó aquí grabando una llamada nueva o revisando el historial, reusando la misma vista "summary" para ambos casos.

**Polling con "generación".** Después de subir audio o reintentar transcripción/análisis, el frontend no espera la respuesta — hace polling a `GET /calls/:id` cada `POLL_INTERVAL_MS` (4s) hasta `POLL_MAX_WAIT_MS` (10 min) o hasta que el estado sea terminal (`TERMINAL_CALL_STATUSES`, sección 6). `pollGenerationRef` (un contador en un `useRef`) evita que un poll viejo pise el estado actual: cada nueva acción de polling incrementa el contador, y el loop se revisa a sí mismo contra ese valor en cada iteración — si no coincide (el usuario navegó a otra llamada, o lanzó otro reintento mientras tanto), el loop viejo simplemente se cancela sin tocar el estado.

**Si el polling se agota sin resultado** (`lastKnownCallStatus`): si el último estado visto fue `transcribed`, el análisis es lo único que falta y se puede completar a mano con "Reintentar análisis" sin volver a grabar; si fue `processing` (o algo inesperado), ni la transcripción llegó a guardarse y no hay nada que reintentar del lado del servidor — hay que grabar de nuevo.

**`apiFetch` centraliza el logout en 401.** (`utils/auth.js`) Envuelve `fetch` para toda petición autenticada: un 401 significa que el token expiró o fue revocado (ver `token_version`, sección 8), y en vez de que cada pantalla muestre su propio "no se pudo cargar", `apiFetch` limpia `localStorage` y redirige a `/login` en un solo lugar. Lanza un error (no cuelga la promesa) para que el `try/finally` de quien llamó corra igual — p. ej., para apagar un botón en estado "descargando...".

**`ProtectedAudioPlayer`** existe porque un `<audio>` nativo no puede mandar el header `Authorization` — el componente trae el archivo con `apiFetch` y arma un object URL del blob en el navegador.

**`ErrorBoundary`** envuelve la app para que un error no controlado en el render no deje una pantalla en blanco — muestra un mensaje y un botón de recargar en vez de un crash silencioso.

**Mapa de componentes** (`src/components/`):

| Componente | Qué hace |
|---|---|
| `Sidebar` | Navegación lateral |
| `Panel` | Vista principal (estadísticas) |
| `WorkflowPanel` | Indicador de pasos del flujo de grabación |
| `CallQuickForm` | Formulario de datos del prospecto |
| `AudioRecorder` | Grabación del navegador, sube el audio al terminar |
| `AudioPreview` | Previsualización antes de confirmar |
| `CallHistory` | Listado/búsqueda del historial |
| `ExpandableListCard` | Tarjeta colapsable reusada en varias listas (red/green flags, etc.) |
| `AccountSettings` | Cambio de contraseña propio |
| `AdminUsers` | Panel de administración de usuarios (sección 11) |
| `Login` / `LoginRoute` | Pantalla e integración de login |
| `ProtectedAudioPlayer` | Reproductor de audio con Bearer token |
| `ErrorBoundary` | Captura errores de render |

**CSS dividido por área** (`src/styles/`, 11 archivos — antes un solo `App.css` de ~5100 líneas). El orden de los `import` en `App.jsx` importa: debe coincidir con el orden en que esas reglas vivían en el archivo original, para que la cascada resuelva igual que antes (ver comentario junto a los imports).

**Tarjeta de "Notas para el siguiente contacto" — dos puntos de render mutuamente excluyentes.** La tarjeta que muestra `ai_json.notas_seguimiento` (sección 5) aparece en dos lugares distintos del JSX de `App.jsx`, uno por cada rama del resultado: dentro del bloque `!isEvaluable` (llamada no evaluable, dentro de `.non-evaluable-result`) y, más abajo, en el bloque común de llamada evaluable, ahí condicionado también a `isEvaluable && followUpNotes.length > 0` — sin ese segundo `isEvaluable &&`, ambas ramas podían evaluarse como verdaderas a la vez y la tarjeta se duplicaba en pantalla. Si se vuelve a tocar esta tarjeta, hay que mantener la exclusión mutua entre esos dos puntos, no agregar un tercero.

**Clases CSS muertas en `.non-evaluable-*`.** El JSX de la llamada no evaluable usa las clases `non-evaluable-result`, `non-evaluable-badge` y `non-evaluable-description`; en `analysis-result.css` llegó a haber reglas para nombres parecidos pero no usados (`non-evaluable-view`, `non-evaluable-heading`) que no aplicaban a nada — de ahí que el espaciado entre el motivo y el resto del bloque se viera apretado pese a "tener estilos". `.non-evaluable-result` ahora es un `flex column` con `gap` propio, que es lo que realmente separa a sus hijos (ícono, badge, título, descripción, motivo y la tarjeta de notas). Antes de agregar una regla CSS para una clase de este bloque, confirma que el nombre existe tal cual en el JSX — no asumas que una clase con nombre parecido ya la cubre.

## 13. Rúbrica de calificación configurable

El área de ventas cambió su filtro real de calificación de 15 preguntas a 3, y puede volver a cambiarlo. Antes, el rubric (3 filtros fijos, 5 preguntas cada uno, escala de diagnóstico de 4 bandas) estaba hardcodeado en Python en varios archivos a la vez (`app/ai/rubric.py`, el esquema de function-calling en `openrouter_provider.py`, y la lógica de `SummaryValidator`) y el prompt completo vivía solo en `PROMPT_IA.md` — cualquier cambio de rúbrica requería editar código y volver a desplegar.

**`qualification_config`** (migración `007_add_qualification_config.sql`): tabla de una sola fila (`id=1`) con `prompt_text` (el contenido completo que antes era `PROMPT_IA.md`), `filters` (JSONB: lista ordenada de `{nombre, num_preguntas}`) y `diagnosis_tiers` (JSONB: lista de `{etiqueta, min, max}`). Sembrada con los valores exactos de hoy, así que el comportamiento no cambia al desplegar esto. `PROMPT_IA.md` se queda en disco solo como respaldo si la fila llegara a faltar — ya no es la fuente de verdad en producción.

**`app/ai/qualification_config.py`** reemplaza a `rubric.py`: `QualificationRubric` es un dataclass con propiedades calculadas (`filter_order`, `total_questions`, `question_codes`, `diagnosis_for(score)`) a partir de la lista de filtros/bandas, en vez de constantes fijas. `DEFAULT_RUBRIC` (el 3×5/4-bandas de siempre) es el valor por defecto en los constructores de `SummaryValidator` y `OpenRouterProvider`, así que construirlos sin argumentos (como hacen todas las pruebas existentes) sigue comportándose exactamente igual que antes.

**El rubric se lee fresco por análisis, nunca se cachea.** `routes/calls.py` crea `CallService()` (y por lo tanto `SummaryService()`) una sola vez al arrancar el proceso — es un singleton de toda la vida del backend, compartido por los workers del background executor. Si el rubric se "horneara" en el constructor de `SummaryService`, un cambio guardado desde el panel de admin nunca surtiría efecto hasta reiniciar el backend. Por eso `SummaryService.analyze()` llama primero a `QualificationConfigService.get_rubric_for_analysis()` (una sola lectura a BD) y con ese resultado construye un `OpenRouterProvider`/`SummaryValidator` nuevos para ese análisis — el mismo rubric se reusa entre los reintentos de esa llamada, pero el siguiente análisis vuelve a leer la config vigente.

**Sin versionado de rúbrica por llamada.** Cada llamada ya guarda su `ai_json` completo, incluyendo `puntuacion_por_filtro` (con el `total_preguntas` real de cada filtro) y `diagnostico_prospecto.total_preguntas`. En vez de agregar una columna que diga qué rubric se usó, el frontend (`utils/analysis.js`) deriva los filtros, sus máximos y el total directamente del `ai_json` propio de cada llamada en vez de una lista fija (`FILTER_DEFINITIONS` ya no existe) — así una llamada vieja (15 preguntas) y una nueva (las que sean) se muestran correctas sin migrar nada.

**Panel de admin** (`QualificationConfig.jsx`, accesible desde Configuración → "Configurar rúbrica", mismo patrón que `AdminUsers.jsx`): un textarea grande para el prompt y dos textareas de JSON crudo para filtros y bandas de diagnóstico — no un formulario visual de agregar/quitar filas, porque quien lo usa (Agustín) es un perfil técnico y esto es bastante más simple de construir y mantener. La validación estructural (filtros no vacíos, nombres únicos, bandas sin huecos ni traslapes que cubran exactamente `0..total_preguntas`) vive en `QualificationConfigUpdate` (Pydantic, `model_validator`), no en el frontend.

**El texto del prompt NO pasa por los validadores anti-inyección genéricos** (`app/utils/input_validation.py`). Esos patrones rechazan comillas invertidas, `{{`, palabras tipo `CREATE TABLE`, etc. — pensados para campos cortos como username o teléfono — y `PROMPT_IA.md` ya contiene docenas de comillas invertidas legítimas en su prosa. Aplicarle ese validador al prompt rechazaría el propio texto semilla.
