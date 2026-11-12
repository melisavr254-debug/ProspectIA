# ProspectIA

**ProspectIA** es una aplicación web que automatiza la creación de resúmenes de llamadas telefónicas del área de ventas mediante inteligencia artificial. El sistema forma parte del proyecto de residencia profesional:

**"Automatizar la creación de resúmenes de llamadas telefónicas del área de ventas empleando IA, evaluado bajo el modelo ISO/IEC 25010".**

## Qué hace

* Grabación de audio desde el navegador sin registrar datos, el setter da clic en grabar; los datos del prospecto (nombre, teléfono, empresa, notas) se capturan en un formulario corto *al terminar* la grabación, no antes.
* Transcripción automática del audio (Whisper, local).
* Análisis de la llamada con IA: diagnóstico del prospecto, puntuación por filtro (Problema / Preparación / Personalidad), preguntas evaluadas con evidencia, y un **resumen listo para pegar en el CRM**.
* Historial de llamadas con búsqueda y filtros, y estadísticas generales.
* Autenticación por usuario (roles `setter` y `admin`) y panel de administración de usuarios.
* Límite de solicitudes (rate limiting) por IP y por token en toda la API.

## Documentación

Este README cubre instalación, configuración y despliegue. Para entender cómo está construido el sistema por dentro (capas del backend, procesamiento en segundo plano, proveedor de IA, estados de una llamada, autenticación, frontend) ver **[docs/arquitectura.md](docs/arquitectura.md)** — la documentación técnica del producto, pensada para quien va a dar mantenimiento o extender el código, no solo desplegarlo.

## Tecnologías

* **Frontend:** React + Vite
* **Backend:** FastAPI (Python)
* **Base de datos:** PostgreSQL
* **Transcripción:** faster-whisper (local, no depende de un servicio externo)
* **Análisis con IA:** OpenRouter (modelo configurable)
* **Autenticación:** JWT (bcrypt para contraseñas)
* **Contenedores:** Docker / Docker Compose

## Estructura del proyecto

```text
ProspectIA/
├── backend/
│   ├── app/
│   │   ├── ai/            # Prompt, proveedor de IA y validador de la respuesta
│   │   ├── models/
│   │   ├── repositories/  # Acceso a datos (SQL parametrizado)
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── security/      # JWT, hashing de contraseñas, rate limiting
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── Dockerfile
│   └── .env                # No se sube a git — ver .env.example
│
├── database/
│   └── migrations/          # Se aplican solas al primer arranque de Postgres
│
├── frontend/
│   ├── src/
│   ├── Dockerfile           # Build de producción (nginx)
│   ├── nginx.conf
│   └── package.json
│
├── storage/                 # Audios, transcripciones y resúmenes generados
├── docker-compose.yml
├── .env.example              # Plantilla de variables de entorno
└── README.md
```

## Desarrollo local

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # completa los valores (ver más abajo)
fastapi dev app/main.py
```

Se ejecuta en `http://127.0.0.1:8000`. Necesita una base de datos PostgreSQL accesible con el esquema de `database/migrations/` ya aplicado (al correr vía Docker esto pasa solo; corriendo el backend suelto, aplícalas a mano con `psql -f` en orden).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Se ejecuta en `http://localhost:5173/`.

### Rutas de validación del backend

| Ruta                              | Descripción                                                |
| ---------------------------------- | ----------------------------------------------------------- |
| `http://127.0.0.1:8000/health`     | Valida que el backend esté funcionando correctamente.       |
| `http://127.0.0.1:8000/docs`       | Documentación automática generada por FastAPI.              |
| `http://127.0.0.1:8000/db-check`   | Valida la conexión entre FastAPI y PostgreSQL (requiere `ENABLE_DB_CHECK=true`). |

## Variables de entorno

Copia `.env.example` a `.env` (en la raíz, para Docker; o dentro de `backend/`, para correr el backend sin Docker) y completa los valores. **Nunca reutilices el mismo `.env` entre dos entornos** (tu máquina de desarrollo y el servidor de producción deben tener secretos distintos).

| Variable | Descripción |
| --- | --- |
| `HTTP_PORT` | Puerto del host donde queda publicada la app (por defecto `80`). Cámbialo si ese puerto ya está ocupado en el servidor — nginx adentro del contenedor siempre escucha en el 80, esto solo cambia el lado del host. |
| `TZ` | Zona horaria de la base de datos y el backend (por defecto `America/Mexico_City`). Sin esto, Postgres corre en UTC y la hora de cada llamada se guarda varias horas adelantada respecto al horario real — cámbialo solo si el servidor atiende otra zona horaria. |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciales de PostgreSQL. |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | Usuario y contraseña del admin inicial. Se usan solo una vez, al primer arranque con la tabla `users` vacía (no hay registro público ni forma de crear el primer usuario desde la API); se pueden borrar del `.env` después. |
| `AI_PROVIDER`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_URL`, `OPENROUTER_TIMEOUT` | Proveedor de IA usado para el análisis de llamadas. Ver la sección de abajo para el resto de las variables de OpenRouter. |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES` | Firma y expiración de los tokens de sesión. `JWT_SECRET_KEY` debe ser aleatorio (`openssl rand -hex 32`), no una frase memorable. |
| `CORS_ORIGINS` | Orígenes permitidos para llamar a la API desde el navegador. |
| `AUDIO_STORAGE_PATH`, `TRANSCRIPTION_STORAGE_PATH`, `SUMMARY_STORAGE_PATH` | Rutas de almacenamiento local de audios, transcripciones y resúmenes. |
| `BACKGROUND_PROCESSING_WORKERS` | Hilos dedicados a transcribir + analizar audio subido (por defecto 2), separados del pool que atiende el resto de la API — así una ráfaga de subidas no deja sin hilos libres a los listados, el polling o el panel de admin. Subir este número no paraleliza Whisper en sí (ver `whisper_service.py`), solo cuántas subidas pueden esperar en cola sin competir por el pool compartido. |

### Ajuste de OpenRouter

OpenRouter enruta un mismo modelo entre distintos proveedores de infraestructura por detrás, así que cada petición puede comportarse un poco distinto (a veces tarda más, a veces responde vacío) — la app ya reintenta sola cuando esto pasa, pero estas variables ayudan a que falle menos seguido y a que el fallo, cuando pasa, sea rápido y claro:

| Variable | Descripción |
| --- | --- |
| `OPENROUTER_MODEL` | El modelo principal. `openrouter/free` es el auto-router gratuito de OpenRouter (rota entre modelos gratis disponibles — variable en calidad y velocidad). Para producción se probó `inclusionai/ling-3.0-flash-fin` y `deepseek/deepseek-v4-flash-0731`, ambos de paga y de costo mínimo (fracciones de centavo por llamada). |
| `OPENROUTER_FALLBACK_MODELS` | Lista de modelos de respaldo separados por coma (opcional). Si `OPENROUTER_MODEL` falla del lado del servidor (proveedor caído o saturado), OpenRouter prueba estos en orden dentro de la misma petición — cubre el punto débil de un modelo con un solo proveedor detrás. No sustituye los reintentos propios de la app: no detecta una respuesta vacía, un token especial filtrado en el texto, ni un 402 por saldo insuficiente, que siguen dependiendo del reintento normal. |
| `OPENROUTER_MAX_TOKENS` | Techo de tokens de salida por llamada. `.env.example` trae 16000 (probado: con 8000 se truncaba el análisis a la mitad en llamadas largas reales; con 16000 no). Si la variable falta por completo en el `.env`, el código cae a 8000 como respaldo conservador, porque OpenRouter rechaza la petición de entrada si el saldo de la cuenta no alcanza para cubrir el techo al 100%, sin importar cuánto vaya a generar el modelo en realidad — un techo alto puede rechazar peticiones con saldo bajo. |
| `OPENROUTER_TIMEOUT` | Segundos que se espera una respuesta antes de darse por vencido. `.env.example` trae 240 (probado: 120 se quedaba corto en llamadas largas con contenido real, de más de ~10 minutos). Si la variable falta por completo en el `.env`, el código cae a 60 como respaldo. |
| `MIN_TRANSCRIPTION_WORDS` | Transcripciones con menos palabras que esto se marcan "no evaluable" sin llamar a la IA (por defecto 10, a propósito muy bajo — solo debe atrapar transcripciones casi vacías, nunca una llamada real por breve que sea). |

Si ves un error de "saldo insuficiente" en los logs, es literal: hay que recargar crédito en [openrouter.ai/settings/credits](https://openrouter.ai/settings/credits). Ninguna de estas variables lo evita, solo hace que la petición quepa mejor en el saldo que sí haya.

### Rúbrica de calificación (prompt, filtros, preguntas, diagnóstico)

Esto **ya no se edita en archivos ni requiere deploy**. Un administrador puede cambiar el texto completo del prompt y la estructura de calificación (cuántos filtros, cuántas preguntas por filtro, y las bandas de diagnóstico) desde la app: Configuración → "Configurar rúbrica". Los cambios se guardan en la tabla `qualification_config` y se aplican desde el siguiente análisis, sin reiniciar el backend.

`PROMPT_IA.md` sigue existiendo en el repositorio, pero solo como la semilla que la migración `007_add_qualification_config.sql` copia a la base de datos la primera vez, y como respaldo si esa fila llegara a faltar — ya no es la fuente viva en producción. Al actualizar un servidor que ya tenía datos, esta migración (como cualquier otra) se aplica a mano, ver "Actualizar un servidor que ya estaba corriendo" más abajo.

Las 4 categorías de clasificación (Green Flag, Red Flag, Pregunta no realizada, Información insuficiente) siguen fijas en el código — quien edite el prompt debe seguir usando esos mismos nombres exactos; no son parte de lo que se volvió configurable. Detalle técnico completo en [docs/arquitectura.md](docs/arquitectura.md), sección 13.

### Límites de solicitudes (rate limiting)

La API limita las solicitudes por IP y, cuando existe, por token de acceso. Al superar un límite responde con `429 Too Many Requests` y el encabezado `Retry-After`.

| Variable | Valor predeterminado | Alcance |
| --- | ---: | --- |
| `RATE_LIMIT_DEFAULT_REQUESTS` / `RATE_LIMIT_DEFAULT_WINDOW_SECONDS` | 120 / 60 | Endpoints de API generales |
| `RATE_LIMIT_AUTH_REQUESTS` / `RATE_LIMIT_AUTH_WINDOW_SECONDS` | 5 / 60 | Inicio de sesión |
| `RATE_LIMIT_AUDIO_REQUESTS` / `RATE_LIMIT_AUDIO_WINDOW_SECONDS` | 20 / 600 | Carga de audio y reintento de transcripción |
| `RATE_LIMIT_ANALYSIS_REQUESTS` / `RATE_LIMIT_ANALYSIS_WINDOW_SECONDS` | 3 / 600 | Reintento de análisis con IA |
| `RATE_LIMIT_PUBLIC_REQUESTS` / `RATE_LIMIT_PUBLIC_WINDOW_SECONDS` | 30 / 60 | Raíz, estado y documentación |
| `RATE_LIMIT_MAX_BUCKETS` | 20000 | Máximo de identidades conservadas en memoria |

Si la API se publica detrás de un proxy inverso adicional (fuera del nginx incluido en `docker-compose.yml`), configura `TRUSTED_PROXY_IPS` con sus IPs separadas por comas. Solo entonces se confiará en `X-Forwarded-For`.

## Despliegue en producción (Docker)

`docker-compose.yml` levanta tres servicios:

* **db** — PostgreSQL, expuesto solo en `127.0.0.1:5433` (no accesible desde fuera del servidor). Al primer arranque (volumen de datos vacío) aplica solo el esquema — ver `database/migrations/`.
* **backend** — FastAPI, sin puerto público (solo lo alcanza el contenedor `frontend` dentro de la red interna de Docker).
* **frontend** — build de producción de React servido por nginx en el puerto `80`; nginx también hace proxy de `/api/*` hacia el backend, así que el navegador solo habla con un origen y no hace falta configurar CORS para el flujo normal de la app.

### Requisitos del servidor

- Docker y Docker Compose instalados.
- **Al menos 2 GB de RAM libres.** La transcripción (faster-whisper, modelo `small` por defecto) necesita más memoria de la que dan los planes gratuitos típicos (p. ej. 512 MB) — con poca RAM el proceso muere a medias de transcribir y la llamada queda marcada como fallida. Si el servidor es más limitado, baja `WHISPER_MODEL_NAME` a `tiny` o `base` (ver tabla de variables) a cambio de algo menos de precisión.
- Puerto `80` libre, o define `HTTP_PORT` en el `.env` con uno distinto si ya está ocupado.
- **HTTPS real delante de la app, antes de usarla con datos reales.** `docker-compose.yml` solo sirve HTTP plano en el puerto 80 — sin algo que termine TLS delante (Cloudflare, otro proxy, o nginx mismo con un certificado), el token de sesión, las contraseñas del login y las transcripciones de llamadas de venta viajarían sin cifrar. Si se usa Cloudflare, el modo debe ser "Full" o "Full (strict)", no "Flexible" (ese deja el tramo final, proxy→servidor, en HTTP). El `Strict-Transport-Security` que manda nginx no tiene efecto hasta que haya HTTPS real — no rompe nada mientras tanto, solo no hace nada todavía.

### Pasos

```bash
git clone <url-del-repo>
cd ProspectIA

cp .env.example .env
# completa .env con secretos reales y propios de este servidor — no copies
# los de tu entorno de desarrollo. Incluye ADMIN_USERNAME y ADMIN_PASSWORD:
# son el usuario con el que vas a entrar la primera vez.

docker compose up -d --build
```

Eso construye las tres imágenes, crea el esquema de la base de datos (solo la primera vez) y crea el usuario administrador inicial a partir de `ADMIN_USERNAME`/`ADMIN_PASSWORD`. No hace falta ningún paso manual de migraciones ni de creación de usuario.

La app queda disponible en `http://<ip-o-dominio-del-servidor>/`. Entra con el `ADMIN_USERNAME`/`ADMIN_PASSWORD` que pusiste en el `.env`.

Revisa que los tres contenedores queden `healthy`:

```bash
docker compose ps
```

Si alguno no llega a `healthy`, revisa sus logs (`docker compose logs backend`, por ejemplo) antes de asumir que algo del frontend está mal — la mayoría de los problemas de "no carga" o "no entra" vienen de que el backend o la base de datos no terminaron de arrancar bien.

### Actualizar un servidor que ya estaba corriendo

Esto es distinto del primer arranque — un `docker compose up -d --build` solo no siempre basta:

```bash
git pull origin main
docker compose down
docker compose up -d --build
```

`docker compose down` (sin `-v`) no borra el volumen de Postgres ni los archivos de `storage/` — solo quita los contenedores y la red, y `up` los vuelve a crear juntos desde cero. Esto importa porque, si `docker-compose.yml` cambió (por ejemplo la configuración de red), un `up --build` normal solo reconstruye el contenedor cuya imagen cambió (el backend) y deja el resto (la base de datos) corriendo en la red vieja — y entonces el backend ya no puede encontrarla por nombre.

**Después de actualizar, revisa si hay migraciones nuevas en `database/migrations/` que no estén aplicadas.** Las migraciones solo corren solas la primera vez, sobre una base de datos completamente vacía — en un servidor que ya tenía datos de antes, cada migración nueva hay que correrla a mano:

```bash
docker exec -i prospectia-db psql -U <usuario_postgres> -d <nombre_db> < database/migrations/<archivo_nuevo>.sql
```

Son seguras de correr aunque ya estuvieran aplicadas (usan `IF NOT EXISTS`), así que ante la duda no pasa nada por repetirlas.

### Si algo no funciona al desplegar

- **El login se queda cargando y truena, o cualquier acción que toque la base de datos falla:** revisa `docker compose logs backend` buscando errores de conexión a Postgres. `DATABASE_URL` en `docker-compose.yml` usa el hostname `db` — eso es correcto y ya viene resuelto siempre que uses este `docker-compose.yml` tal cual (los tres servicios comparten la misma red interna de Docker); solo sería un problema si cambias esa variable a mano o mueves la base de datos fuera de este `docker-compose.yml`.
- **El log dice `error connecting ... failed to resolve host 'db'`:** la base de datos quedó en una red de Docker distinta a la del backend — típicamente pasa al actualizar sin recrear todo junto. Ver "Actualizar un servidor que ya estaba corriendo" arriba (`docker compose down` + `up -d --build`, no solo `up -d --build`).
- **El backend no arranca y el log dice `RuntimeError: JWT_SECRET_KEY no está configurado o es demasiado corto`:** es literal — el valor en el `.env` tiene menos de 32 caracteres. Genera uno nuevo con `openssl rand -hex 32` y reemplázalo. Esto cierra cualquier sesión que estuviera activa (los tokens firmados con el secreto viejo dejan de ser válidos), pero no afecta contraseñas ni datos guardados.
- **El login responde 500 (no 401) y el log dice `psycopg.errors.UndefinedColumn: column "token_version" does not exist`** (o cualquier otra columna): falta aplicar una migración en un servidor que ya tenía base de datos de antes — ver "Después de actualizar, revisa si hay migraciones nuevas" arriba. El mensaje genérico "Usuario o contraseña incorrectos" de la pantalla de login no distingue un 401 real de un 500 del servidor — si pasa esto, siempre confirma el código de estado real en la pestaña Network antes de asumir que es la contraseña.
- **Una llamada se queda en "No fue posible procesar la llamada" y el contenedor del backend se reinicia solo:** casi siempre es falta de RAM al cargar el modelo de Whisper — ver el requisito de arriba.
- **No puedes entrar con `ADMIN_USERNAME`/`ADMIN_PASSWORD`:** ese usuario solo se crea automáticamente si la tabla `users` estaba vacía en el momento del primer arranque. Si ya existe cualquier usuario (por ejemplo porque restauraste un backup), usa `docker compose exec backend python -m scripts.create_admin --username <usuario> --reset` para fijarle una contraseña conocida.

### Antes de considerarlo listo para un despliegue real

- [ ] `.env` del servidor con `JWT_SECRET_KEY` y `POSTGRES_PASSWORD` generados de forma aleatoria (no los valores de desarrollo).
- [ ] `ADMIN_USERNAME`/`ADMIN_PASSWORD` puestos en el `.env` antes del primer `docker compose up`. Después de confirmar que puedes entrar, puedes borrarlos del `.env` sin que afecte al usuario ya creado.
- [ ] Dominio propio + HTTPS. Esta configuración actual sirve la app por HTTP en el puerto 80; para producción real hace falta un certificado (Let's Encrypt vía Certbot, o un proxy como Caddy/Traefik delante de nginx) y apuntar el dominio al servidor.
- [ ] Backups periódicos del volumen de PostgreSQL (`postgres_data`) y de `storage/` (audios, transcripciones, resúmenes).
- [ ] Revisar `CORS_ORIGINS` solo si algo además del propio frontend llamará a la API desde el navegador.
- [ ] Correr `pip-audit` (dentro de `backend/`) y `npm audit` (dentro de `frontend/`) de vez en cuando — las versiones aquí están fijadas a propósito (ver comentarios en `requirements.txt`), así que no se actualizan solas cuando aparece un CVE nuevo en una versión ya fijada.

## Estado actual

El prototipo cuenta con el flujo completo: registro de llamada, grabación de audio, transcripción automática, análisis con IA (diagnóstico, puntuación, resumen para CRM), historial de llamadas, autenticación y administración de usuarios, y una configuración de Docker lista para desplegarse en un servidor (pendiente solo de dominio y HTTPS).
