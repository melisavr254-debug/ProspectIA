# ProspectIA

**ProspectIA** es una aplicación web que automatiza la creación de resúmenes de llamadas telefónicas del área de ventas mediante inteligencia artificial. El sistema forma parte del proyecto de residencia profesional:

**"Automatizar la creación de resúmenes de llamadas telefónicas del área de ventas empleando IA, evaluado bajo el modelo ISO/IEC 25010".**

## Qué hace

* Registro de llamadas y grabación de audio desde el navegador.
* Transcripción automática del audio (Whisper, local).
* Análisis de la llamada con IA: diagnóstico del prospecto, puntuación por filtro (Problema / Preparación / Personalidad), preguntas evaluadas con evidencia, y un **resumen listo para pegar en el CRM**.
* Historial de llamadas con búsqueda y filtros, y estadísticas generales.
* Autenticación por usuario (roles `setter` y `admin`) y panel de administración de usuarios.
* Límite de solicitudes (rate limiting) por IP y por token en toda la API.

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
│   ├── init.sql
│   └── migrations/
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

Se ejecuta en `http://127.0.0.1:8000`. Necesita una base de datos PostgreSQL accesible (ver `database/init.sql` y `database/migrations/`).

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
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciales de PostgreSQL. |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | Usuario y contraseña del admin inicial. Se usan solo una vez, al primer arranque con la tabla `users` vacía (no hay registro público ni forma de crear el primer usuario desde la API); se pueden borrar del `.env` después. |
| `AI_PROVIDER`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_URL`, `OPENROUTER_TIMEOUT` | Proveedor de IA usado para el análisis de llamadas. |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES` | Firma y expiración de los tokens de sesión. `JWT_SECRET_KEY` debe ser aleatorio (`openssl rand -hex 32`), no una frase memorable. |
| `CORS_ORIGINS` | Orígenes permitidos para llamar a la API desde el navegador. |
| `AUDIO_STORAGE_PATH`, `TRANSCRIPTION_STORAGE_PATH`, `SUMMARY_STORAGE_PATH` | Rutas de almacenamiento local de audios, transcripciones y resúmenes. |

### Límites de solicitudes (rate limiting)

La API limita las solicitudes por IP y, cuando existe, por token de acceso. Al superar un límite responde con `429 Too Many Requests` y el encabezado `Retry-After`.

| Variable | Valor predeterminado | Alcance |
| --- | ---: | --- |
| `RATE_LIMIT_DEFAULT_REQUESTS` / `RATE_LIMIT_DEFAULT_WINDOW_SECONDS` | 120 / 60 | Endpoints de API generales |
| `RATE_LIMIT_AUTH_REQUESTS` / `RATE_LIMIT_AUTH_WINDOW_SECONDS` | 5 / 60 | Inicio de sesión |
| `RATE_LIMIT_AUDIO_REQUESTS` / `RATE_LIMIT_AUDIO_WINDOW_SECONDS` | 5 / 600 | Carga de audio |
| `RATE_LIMIT_PUBLIC_REQUESTS` / `RATE_LIMIT_PUBLIC_WINDOW_SECONDS` | 30 / 60 | Raíz, estado y documentación |
| `RATE_LIMIT_MAX_BUCKETS` | 20000 | Máximo de identidades conservadas en memoria |

Si la API se publica detrás de un proxy inverso adicional (fuera del nginx incluido en `docker-compose.yml`), configura `TRUSTED_PROXY_IPS` con sus IPs separadas por comas. Solo entonces se confiará en `X-Forwarded-For`.

## Despliegue en producción (Docker)

`docker-compose.yml` levanta tres servicios:

* **db** — PostgreSQL, expuesto solo en `127.0.0.1:5433` (no accesible desde fuera del servidor).
* **backend** — FastAPI, sin puerto público (solo lo alcanza el contenedor `frontend` dentro de la red interna de Docker).
* **frontend** — build de producción de React servido por nginx en el puerto `80`; nginx también hace proxy de `/api/*` hacia el backend, así que el navegador solo habla con un origen y no hace falta configurar CORS para el flujo normal de la app.

### Pasos

```bash
cp .env.example .env
# completa .env con secretos reales y propios de este servidor (no copies
# los de tu entorno de desarrollo)

docker compose up -d --build
```

La app queda disponible en `http://<ip-o-dominio-del-servidor>/`.

### Antes de considerarlo listo para un despliegue real

- [ ] `.env` del servidor con `JWT_SECRET_KEY` y `POSTGRES_PASSWORD` generados de forma aleatoria (no los valores de desarrollo).
- [ ] Dominio propio + HTTPS. Esta configuración actual sirve la app por HTTP en el puerto 80; para producción real hace falta un certificado (Let's Encrypt vía Certbot, o un proxy como Caddy/Traefik delante de nginx) y apuntar el dominio al servidor.
- [ ] Backups periódicos del volumen de PostgreSQL (`postgres_data`) y de `storage/` (audios, transcripciones, resúmenes).
- [ ] Revisar `CORS_ORIGINS` solo si algo además del propio frontend llamará a la API desde el navegador.

## Estado actual

El prototipo cuenta con el flujo completo: registro de llamada, grabación de audio, transcripción automática, análisis con IA (diagnóstico, puntuación, resumen para CRM), historial de llamadas, autenticación y administración de usuarios, y una configuración de Docker lista para desplegarse en un servidor (pendiente solo de dominio y HTTPS).
