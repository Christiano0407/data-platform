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
│   └── src/workers/
│       ├── pipeline/
│       │   ├── orchestrator.py
│       │   └── workers/
│       │       ├── w1_ingest.py
│       │       ├── w2_clean.py
│       │       └── w3_load.py
│       ├── storage/
│       │   └── s3_minio.py
│       └── core/
│           └── config.py
├── db/
│   └── data/
│       └── data_api_product_v1.csv   # CSV para procesar
│   └── postgres-sql/
│       └── init.sql       # Scripts SQL iniciales
└── README.md
```

## Arquitectura ETL

```
CSV (products)
    ↓
[W1] Ingesta (Extract)      → MinIO (raw bucket)
                            → PostgreSQL (staging)
    ↓
[W2] Clean/Validate         → Validación Pydantic
                            → Reglas de negocio
    ↓
[W3] Load                  → PostgreSQL (catalog)
                            → MinIO (processed bucket - Parquet)
```

### Workers

| Worker | Función | Entrada | Salida |
|--------|--------|--------|-------|
| W1 (w1_ingest) | Extraer | CSV | MinIO raw + Staging |
| W2 (w2_clean) | Transformar | Staging | Validated |
| W3 (w3_load) | Cargar | Validated | PostgreSQL + Parquet |

**Orquestador**: Coordina W1 → W2 → W3 en una transacción.

## Servicios

| Servicio | Puerto | Descripción |
|----------|--------|-------------|
| postgres | 5436 | PostgreSQL 15 |
| minio | 9000/9001 | S3-compatible storage |
| nginx | 8080 | Reverse proxy |
| workers | (batch) | ETL pipeline |

## Comandos

### 1. Verificar archivos necesarios
```bash
ls -la workers/pyproject.toml workers/uv.lock
ls -la nginx/nginx.conf nginx/conf.d/api-gateway.conf
ls -la db/postgres-sql/init.sql
ls -la db/data/
```

### 2. Levantar servicios (DB + Storage)
```bash
docker-compose up -d postgres minio
```

### 3. Verificar que esté corriendo
```bash
docker ps
docker-compose ps
```

### 4. Verificar servicios healthy
```bash
docker-compose ps
# deben mostrar "healthy" en status
```

### 5. Conectar pgAdmin

- **Host:** localhost
- **Port:** 5436
- **Username:** (de .env, ej: travel)
- **Password:** (de .env)
- **Database:** data-travel-db

### 6. Acceder a MinIO Console

- **URL:** http://localhost:9001
- **Access Key:** (MINIO_ROOT_USER de .env)
- **Secret Key:** (MINIO_ROOT_PASSWORD de .env)

### 7. Ejecutar Workers (ETL Pipeline)
```bash
# Opción 1: Con docker-compose
docker-compose up workers

# Opción 2: Con docker-compose (reconstruir si hay cambios)
docker-compose up --build workers

# Opción 3: En background
docker-compose up -d workers

# Ver logs
docker-compose logs -f workers
```

### 8. Ver logs de workers
```bash
# Todos los servicios
docker-compose logs -f

# Solo workers
docker-compose logs -f workers
```

### 9. Detener servicios
```bash
docker-compose down
```

### 10. Reconstruir imágenes
```bash
docker-compose build
```

## Variables de entorno (.env)

Ver `.env-example` para los valores por defecto.

### Variables de Workers

| Variable | Descripción | Ejemplo |
|----------|-------------|--------|
| DB_HOST | Host de PostgreSQL | postgres |
| DB_PORT | Puerto interno | 5432 |
| DB_NAME | Nombre de BD | data-travel-db |
| DB_USER | Usuario | travel |
| DB_PASSWORD | Contraseña | travel_dev_password |
| MINIO_ENDPOINT | URL de MinIO | http://minio:9000 |
| MINIO_BUCKET_RAW | Bucket raw | raw |
| MINIO_BUCKET_PROCESSED | Bucket processed | processed |
| LOCAL_DATA_PATH | Ruta del CSV | /app/data/data_api_product_v1.csv |

## Data CSV

1. Colocar el archivo CSV en la carpeta `data/`
2. Nombrar como `products.csv` o actualizar `LOCAL_DATA_PATH` en `.env`

Archivos CSV esperados con columnas:
- id_producto, nombre_producto, descripcion_corta
- precio_usd, categoria, stock_disponible, sku
- fecha_lanzamiento, activo, marca, peso_kg
- dimensiones_cm, valoracion_promedio, num_valoraciones, url_imagen

## Notas

- El archivo `init.sql` se ejecuta automáticamente al crear el contenedor postgres por primera vez
- Los datos persisten en volúmenes Docker (`postgres_data`, `minio_data`)
- Workers depende de que postgres y minio estén "healthy" antes de ejecutar
- El pipeline corre en batch (una ejecución = una carga de CSV)