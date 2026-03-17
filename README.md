# Satellite Building Analysis

A full-stack application for detecting and analyzing building footprints from GeoJSON polygons using Microsoft's Global Building Footprints dataset.

This repository is split into two parts:
1. **Frontend (`sat-front`)**: A React + Vite web application showcasing interactive mapping and analytics.
2. **Backend (`sat-backend`)**: A Django REST API + Celery application for fetching, processing, and caching building geometries.

---

## 📸 Overview

The user draws an Area of Interest (AOI) polygon on a map. The frontend sends this polygon to the backend, which:
1. Downloads and caches relevant map tiles from Microsoft's Global Building footprints.
2. Clips the geometries strictly to the defined polygon.
3. Calculates density, building sizes, land use approximation, and more.
4. Returns a GeoJSON response directly back to the user, painting the building footprints onto the interactive map with dynamic statistics.

### ✨ New: Geospatial Similarity Search
The platform now includes a **Zero-Cost Geospatial Similarity Search Engine**. 
1. Draw a target polygon over a specific geographic feature (e.g., a mineral cut, specific vegetation, or a commercial structure).
2. The backend streams Cloud Optimized GeoTIFFs (COGs) from the **Element84 Earth Search STAC API** synchronously for the drawn polygon to extract its multi-spectral signature (Red, Green, Blue, NIR).
3. The rest of the bounding screen is fetched, and a **Cosine Similarity Matrix** is computed natively in Python (`scikit-learn` & `rasterio`) to highlight mathematically identical spectral signatures.
4. The result is returned as a base64 encoded heatmap and drawn natively onto the Map. All 100% free and open-source without downloading massive static datasets!

---

## 🛠️ Project Structure

```
SatAnalysis/
├── sat-front/           ← React + Vite frontend application
│   ├── src/             ← React components, hooks, map logic
│   ├── public/
│   ├── package.json
│   └── vite.config.js
└── sat-backend/         ← Django REST API + Celery processor
    ├── analysis/        ← API endpoints, Celery tasks, and analysis logic
    ├── buildings/       ← Data loader and caching for MS Global Building Footprints
    ├── config/          ← Django project settings, URLs, Celery setup
    ├── requirements.txt
    └── manage.py
```

---

## 🚀 Running the Project Locally

### 1. Backend (`sat-backend`)

#### Prerequisites
- **Python 3.11+**
- **Redis 7.x** (for Celery tasks)
- **GDAL / libgdal** & **SpatiaLite** (required for GeoDjango)

#### Setup Steps
1. Navigate to the backend directory:
   ```bash
   cd sat-backend
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment variables template and configure it:
   ```bash
   cp .env.example .env
   ```
5. Apply database migrations:
   ```bash
   python manage.py migrate
   ```
6. Start Redis (using Docker, WSL, or Memurai for Windows):
   ```bash
   # Docker
   docker run -d -p 6379:6379 redis:7-alpine
   # Ubuntu WSL
   sudo service redis-server start
   ```
7. Start the Celery worker (in a separate terminal):
   ```bash
   # Windows requires --pool=solo
   celery -A core worker -l info --pool=solo
   ```
8. Start the Django development server:
   ```bash
   python manage.py runserver 8000
   ```

*The core API will be available at http://localhost:8000/api/*

---

### 2. Frontend (`sat-front`)

#### Prerequisites
- **Node.js** (v18+ recommended)

#### Setup Steps
1. Navigate to the frontend directory:
   ```bash
   cd sat-front
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Set your environment variables (pointing to the backend API):
   Create a `.env.local` file with the following:
   ```env
   VITE_API_URL=http://localhost:8000
   ```
4. Start the frontend development server:
   ```bash
   npm run dev
   ```

*The web application will be accessible via your browser (usually http://localhost:5173).*

---

## 📡 API Reference

Here are the main endpoints exposed by the backend for the frontend:

- **Health Check**: `GET /api/health/`
  Check if the API and connections are up.
- **Submit Analysis**: `POST /api/analyze/`
  Provide a generated `GeoJSON Polygon`. Returns a `task_id` for asynchronous polling.
- **Poll Result**: `GET /api/results/<task_id>/`
  Retrieve the completion status and eventual analysis result containing the metrics and footprint coordinates.
- **History**: `GET /api/history/`
  Fetch previously generated analyses.

---

## 🌍 Data Source

Building footprints are loaded from **Microsoft's Global ML Building Footprints**.
- Data format: GeoJSONL (gzipped), distributed by quad-key tiles via Azure Blob.
- Tiles are cached locally at building data cache dir (`~/.sat_cache/gbf/` by default).

If tiles cannot be natively downloaded for some specific regions or during fallback mode, the backend generates synthetic buildings strictly constrained inside the AOI for immediate demonstration output.
