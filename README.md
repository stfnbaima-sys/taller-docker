# Gestión de reparaciones de taller

Aplicación web para gestionar reparaciones de vehículos, recepciones, presupuestos, facturas y solicitudes de cita. Incluye una interfaz web estática, una API en FastAPI y una base de datos PostgreSQL.

## Funcionalidades

- Registro y seguimiento de reparaciones.
- Acceso de clientes a sus reparaciones mediante DNI/NIE y código de acceso.
- Registro de recepción del vehículo y almacenamiento de fotografías.
- Historial de estados y creación de presupuestos con decisión y firma del cliente.
- Solicitudes de cita para clientes y gestión de citas para empleados.
- Creación y consulta de facturas.
- Inicio de sesión para empleados.

## Requisitos

- Docker Desktop con Docker Compose, o Docker Engine con el complemento Compose.
- Git para clonar el repositorio.

## Ejecutar la demo con Docker

Desde la carpeta del proyecto, crea el archivo local de variables de entorno a partir de la plantilla:

```powershell
Copy-Item .env.demo.example .env.demo
```

Edita `.env.demo` y reemplaza los valores de ejemplo por contraseñas aleatorias. No subas `.env.demo` a GitHub.

Inicia los servicios:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml up -d --build
```

Abre [http://localhost:5001](http://localhost:5001). El área de empleados requiere iniciar sesión:

- **Usuario inicial:** `demo-admin`
- **Contraseña:** el valor de `DEMO_STAFF_PASSWORD` en `.env.demo`

La demo también incluye páginas públicas para consultar reparaciones y solicitar citas. Los datos de demostración se cargan al inicializar PostgreSQL por primera vez.

### Comandos útiles

Ver el estado de los servicios:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml ps
```

Ver los registros:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml logs -f
```

Detener los servicios sin borrar los datos:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml down
```

Para borrar también la base de datos y las fotografías de demostración:

```powershell
docker compose --env-file .env.demo -f docker-compose.demo.yml down -v
```

> **Aviso:** la configuración demo solo publica la web en el propio ordenador (`localhost`). No está diseñada para exponerla directamente a Internet ni para guardar datos reales.

## Desarrollo y pruebas

La API requiere PostgreSQL. La forma más sencilla de iniciar la base de datos y la aplicación es utilizar la demo anterior. Para ejecutar las pruebas unitarias en Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

## Configuración de producción

`docker-compose.yml` utiliza las variables definidas en `.env`. Como mínimo, configura:

| Variable | Descripción |
| --- | --- |
| `POSTGRES_DB` | Nombre de la base de datos |
| `POSTGRES_USER` | Usuario de PostgreSQL |
| `POSTGRES_PASSWORD` | Contraseña fuerte de PostgreSQL |
| `STAFF_USERNAME` | Usuario inicial del personal |
| `STAFF_PASSWORD` | Contraseña fuerte del usuario inicial |
| `SESSION_SECRET` | Secreto de sesión aleatorio de al menos 32 caracteres |
| `COOKIE_SECURE` | Usa `true` cuando la aplicación se sirva mediante HTTPS |
| `TALLER_NOMBRE` | Nombre del taller (opcional) |
| `TALLER_NIF` | NIF del taller (opcional) |
| `TALLER_DIRECCION` | Dirección del taller (opcional) |

No uses las credenciales de demostración en producción. Antes de publicar la aplicación en un servidor, configura HTTPS, limita el acceso a PostgreSQL —el Compose actual publica el puerto `5432`— y establece secretos propios en `.env`. No subas `.env` ni `.env.demo` al repositorio.

La creación de facturas no incluye integración de facturación electrónica. Confirma los requisitos fiscales aplicables antes de utilizar esos documentos como facturas oficiales.

## Tecnologías

- Python 3.12, FastAPI y Uvicorn
- PostgreSQL 16
- Nginx
- Docker Compose
