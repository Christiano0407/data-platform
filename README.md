# Data Pipeline Platform

## Estructura del Proyecto

```
data-platform/
├── docker-compose.yml     # Orquestación de servicios
├── .env                   # Variables de entorno
├── nginx/                 # Reverse proxy
│   ├── Dockerfile
│   ├── nginx.conf
│   └── conf.d/
│       └── api-gateway.conf
├── workers/               # ETL Workers
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── uv.lock
│   └── etl_workers.py
├── db/
│   └── postgres-sql/
│       └── init.sql       # Scripts SQL iniciales
└── README.md
```

## Servicios

| Servicio | Puerto | Descripción |
|----------|--------|-------------|
| postgres | 5436 | PostgreSQL 15 |
| minio | 9000/9001 | S3-compatible storage |
| nginx | 8080 | Reverse proxy |

## Comandos

### 1. Verificar archivos necesarios
```bash
# Verificar que existen
ls -la workers/pyproject.toml workers/uv.lock
ls -la nginx/nginx.conf nginx/conf.d/api-gateway.conf
ls -la db/postgres-sql/init.sql
```

### 2. Levantar servicios (DB + Storage)
```bash
docker-compose up -d postgres minio
```

### 3. Verificar que esté corriendo
```bash
docker ps
# o
docker-compose ps
```

### 4. Conectar pgAdmin

- **Host:** localhost
- **Port:** 5436
- **Username:** (de .env, ej: travel)
- **Password:** (de .env)
- **Database:** data-travel-db

### 5. Acceder a MinIO Console

- **URL:** http://localhost:9001
- **Access Key:** (MINIO_ROOT_USER de .env)
- **Secret Key:** (MINIO_ROOT_PASSWORD de .env)

### 6. Detener servicios
```bash
docker-compose down
```

### 7. Reconstruir imágenes
```bash
docker-compose build
```

## Variables de entorno (.env)

Ver `.env-example` para los valores por defecto.

## Notas

- El archivo `init.sql` se ejecuta automáticamente al crear el contenedor postgres por primera vez
- Los datos persisten en volúmenes Docker (`postgres_data`, `minio_data`)