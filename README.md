# ProspectIA

**ProspectIA** es un prototipo web desarrollado para automatizar la creación de resúmenes de llamadas telefónicas del área de ventas mediante inteligencia artificial. El sistema forma parte del proyecto de residencia profesional:

**“Automatizar la creación de resúmenes de llamadas telefónicas del área de ventas empleando IA, evaluado bajo el modelo ISO/IEC 25010”.**

## Etapa actual

**Etapa 4.1: Preparación del entorno y estructura base del prototipo.**

En esta subetapa se configuró la estructura inicial del proyecto, preparando el entorno técnico necesario para continuar con el desarrollo de los módulos del sistema.

## Objetivo de esta subetapa

Configurar la estructura base del prototipo para permitir el desarrollo posterior de los módulos de registro de llamada, grabación de audio, almacenamiento, transcripción automática, análisis mediante inteligencia artificial, generación de resumen e historial de llamadas procesadas.

## Tecnologías utilizadas

* **Frontend:** React
* **Backend:** FastAPI
* **Base de datos:** PostgreSQL
* **Lenguaje backend:** Python
* **Gestor de paquetes frontend:** npm
* **Almacenamiento:** Carpetas locales para audios, transcripciones y resúmenes
* **Editor de desarrollo:** Visual Studio Code

## Estructura inicial del proyecto

```text
ProspectIA/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── venv/
│   ├── .env
│   └── requirements.txt
│
├── database/
│
├── docs/
│
├── frontend/
│   ├── node_modules/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── storage/
│   ├── audios/
│   ├── transcriptions/
│   └── summaries/
│
├── .gitignore
└── README.md
```

## Descripción de carpetas principales

| Carpeta                   | Descripción                                                             |
| ------------------------- | ----------------------------------------------------------------------- |
| `frontend/`               | Contiene la interfaz web desarrollada con React.                        |
| `backend/`                | Contiene el servidor desarrollado con FastAPI.                          |
| `backend/app/`            | Contiene la estructura principal del backend.                           |
| `database/`               | Carpeta destinada para scripts o archivos relacionados con PostgreSQL.  |
| `storage/audios/`         | Carpeta destinada al almacenamiento de audios generados por el sistema. |
| `storage/transcriptions/` | Carpeta destinada al almacenamiento de transcripciones.                 |
| `storage/summaries/`      | Carpeta destinada al almacenamiento de resúmenes generados.             |
| `docs/`                   | Carpeta destinada para documentación y evidencias del desarrollo.       |

## Configuración del frontend

El frontend fue creado con React utilizando Vite como herramienta de desarrollo.

### Ejecutar frontend

Desde la carpeta principal del proyecto:

```bash
cd frontend
npm install
npm run dev
```

El frontend se ejecuta en:

```text
http://localhost:5173/
```

## Configuración del backend

El backend fue creado con FastAPI y se ejecuta dentro de un entorno virtual de Python.

### Activar entorno virtual

Desde la carpeta principal del proyecto:

```bash
cd backend
source venv/bin/activate
```

### Ejecutar backend

```bash
fastapi dev app/main.py
```

El backend se ejecuta en:

```text
http://127.0.0.1:8000
```

## Rutas de validación del backend

| Ruta                             | Descripción                                               |
| -------------------------------- | --------------------------------------------------------- |
| `http://127.0.0.1:8000/health`   | Valida que el backend esté funcionando correctamente.     |
| `http://127.0.0.1:8000/docs`     | Muestra la documentación automática generada por FastAPI. |
| `http://127.0.0.1:8000/db-check` | Valida la conexión entre FastAPI y PostgreSQL.            |

## Configuración de base de datos

La base de datos utilizada para el prototipo es PostgreSQL.

Para esta subetapa se configuró una base de datos local denominada:

```text
prospectia_db
```

La conexión con la base de datos se administra mediante variables de entorno en el archivo `.env`.

Ejemplo de configuración sin mostrar credenciales reales:

```env
APP_NAME=ProspectIA
DATABASE_URL=postgresql://usuario:contraseña@localhost:5432/prospectia_db
AUDIO_STORAGE_PATH=../storage/audios
```

> Nota: El archivo `.env` no debe compartirse públicamente ni subirse al repositorio, ya que puede contener credenciales o información sensible.

### Límites de solicitudes

La API limita las solicitudes por IP y, cuando existe, por token de acceso. Al superar un límite responde con `429 Too Many Requests` y el encabezado `Retry-After`.

| Variable | Valor predeterminado | Alcance |
| --- | ---: | --- |
| `RATE_LIMIT_DEFAULT_REQUESTS` / `RATE_LIMIT_DEFAULT_WINDOW_SECONDS` | 120 / 60 | Endpoints de API generales |
| `RATE_LIMIT_AUTH_REQUESTS` / `RATE_LIMIT_AUTH_WINDOW_SECONDS` | 5 / 60 | Inicio de sesión |
| `RATE_LIMIT_AUDIO_REQUESTS` / `RATE_LIMIT_AUDIO_WINDOW_SECONDS` | 5 / 600 | Carga de audio |
| `RATE_LIMIT_PUBLIC_REQUESTS` / `RATE_LIMIT_PUBLIC_WINDOW_SECONDS` | 30 / 60 | Raíz, estado y documentación |
| `RATE_LIMIT_MAX_BUCKETS` | 20000 | Máximo de identidades conservadas en memoria |

Si la API se publica detrás de un proxy inverso, configura `TRUSTED_PROXY_IPS` con sus IPs separadas por comas. Solo entonces se confiará en `X-Forwarded-For`.

## Estado actual del prototipo

Actualmente el prototipo cuenta con:

* Estructura general del proyecto creada.
* Frontend configurado con React.
* Pantalla inicial del sistema ProspectIA.
* Backend configurado con FastAPI.
* Endpoint `/health` funcionando.
* Documentación automática de FastAPI disponible en `/docs`.
* PostgreSQL instalado y activo.
* Base de datos inicial configurada.
* Conexión inicial entre FastAPI y PostgreSQL validada mediante `/db-check`.
* Carpetas locales creadas para audios, transcripciones y resúmenes.
* Documentación inicial del proyecto creada.

## Funcionalidades aún no implementadas

En esta subetapa todavía no se implementan las siguientes funciones:

* Registro de llamadas.
* Grabación de audio desde navegador.
* Almacenamiento real de audios grabados.
* Transcripción automática.
* Análisis mediante inteligencia artificial.
* Generación de JSON de salida.
* Generación de resumen para CRM.
* Historial de llamadas procesadas.

Estas funcionalidades serán desarrolladas en las siguientes subetapas de la Etapa 4.

## Próxima subetapa

La siguiente fase corresponde a:

**Etapa 4.2: Desarrollo del módulo de registro y grabación de llamadas.**

En esta subetapa se desarrollará el formulario de registro de llamada, la captura de datos obligatorios del prospecto y la grabación de audio desde el navegador mediante las APIs correspondientes.
