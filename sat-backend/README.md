# Satellite Building Analysis — Django Backend

A Django REST API for detecting and analyzing building footprints from GeoJSON polygons using Microsoft's Global Building Footprints dataset.

## Project Structure

```
sat-backend/
├── manage.py
├── requirements.txt
├── .env.example
├── config/
│   ├── __init__.py      ← Celery app init
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── celery.py
├── analysis/
│   ├── models.py        ← AnalysisTask
│   ├── serializers.py
│   ├── views.py         ← 4 API endpoints
│   ├── urls.py
│   ├── tasks.py         ← Celery pipeline
│   └── admin.py
└── buildings/
    ├── models.py        ← CachedTile
    ├── data_loader.py   ← GBF tile download + clip
    └── admin.py
```

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.11+ | 3.14 also supported |
| Redis | 7.x | For Celery broker |
| GDAL / libgdal | 3.x | Required for GeoDjango |
| SpatiaLite | - | Bundled with SQLite on most systems |

### Windows: SpatiaLite Setup

On Windows, `mod_spatialite` must be accessible. The easiest way is via OSGeo4W:
1. Install [OSGeo4W](https://trac.osgeo.org/osgeo4w/) and select `gdal`, `spatialite`
2. Add `C:\OSGeo4W\bin` to your `PATH`

Alternatively, install GDAL wheels:
```powershell
pip install GDAL==$(gdal-config --version) --find-links https://girder.github.io/large_image_wheels
```

## Setup

### 1. Create and activate virtual environment

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your values (SECRET_KEY, database settings, etc.)
```

### 4. Run database migrations

```bash
python manage.py migrate
```

### 5. Create a superuser (optional, for /admin/)

```bash
python manage.py createsuperuser
```

### 6. Start Redis

```bash
# Using Docker (recommended)
docker run -d -p 6379:6379 redis:7-alpine

# Or install Redis locally:
# Windows: https://github.com/microsoftarchive/redis/releases
# macOS: brew install redis && redis-server
```

### 7. Start Celery worker (in a separate terminal)

```bash
# Activate venv first
venv\Scripts\activate

# Start worker
celery -A config worker --loglevel=info
```

> **Windows note**: Celery on Windows requires `--pool=solo` or `--pool=gevent`:
> ```bash
> celery -A config worker --loglevel=info --pool=solo
> ```

### 8. Start Django development server

```bash
python manage.py runserver 8000
```

The API is now available at **http://localhost:8000/api/**

---

## API Reference

### Health Check
```
GET /api/health/

→ 200 {"status": "ok", "service": "satellite-building-analysis", "timestamp": "..."}
```

### Submit Analysis
```
POST /api/analyze/
Content-Type: application/json

{
  "region_name": "Lahore Downtown",
  "geojson": {
    "type": "Polygon",
    "coordinates": [[[74.3, 31.5], [74.4, 31.5], [74.4, 31.6], [74.3, 31.6], [74.3, 31.5]]]
  }
}

→ 202 {"task_id": "uuid", "status": "pending"}
```

### Poll Result
```
GET /api/results/<task_id>/

→ 200 {
    "task_id": "...",
    "status": "completed",
    "total_buildings": 1247,
    "total_area_km2": 3.42,
    "avg_building_size_m2": 187,
    "density_per_km2": 364,
    "size_distribution": {"small": 423, "medium": 614, "large": 210},
    "land_use": {"residential": 820, "commercial": 215, "industrial": 98, "unknown": 114},
    "density_zones": [...],
    "geojson": {"type": "FeatureCollection", "features": [...]}
  }
```

### History
```
GET /api/history/

→ 200 {"count": N, "results": [...]}
```

---

## Data Source

Building footprints are loaded from **Microsoft's Global ML Building Footprints**:
- **GitHub**: https://github.com/microsoft/GlobalMLBuildingFootprints
- **Data format**: GeoJSONL (gzipped), distributed by quad-key tiles via Azure Blob
- **Coverage**: 1.4 billion+ buildings globally
- **Caching**: Tiles are cached locally at `BUILDING_DATA_CACHE_DIR` (default: `~/.sat_cache/gbf/`)
- **Fallback**: If tiles can't be downloaded (offline / unsupported region), synthetic buildings are generated for demonstration

## Connecting to the Frontend

Update `d:/sat-front/.env.local`:

```env
VITE_API_URL=http://localhost:8000
```

The React app will automatically POST to `/api/analyze/` and poll `/api/results/:id`.

---

## Switching to PostGIS (Production)

```env
DATABASE_ENGINE=postgis
DB_NAME=sat_analysis
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432
```

Then run `python manage.py migrate`.
