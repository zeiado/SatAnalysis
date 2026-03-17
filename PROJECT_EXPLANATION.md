# SatAnalysis: System Architecture and Logic Overview

This document provides a concise, high-level explanation of the SatAnalysis application, detailing its core logic, processes, and the mathematical methods utilized. It is designed to be easily understandable for academic review and presentation.

## 1. System Architecture
The platform is built on an asynchronous, decoupled full-stack architecture:
*   **Frontend**: Built with React and Leaflet.js. It handles user interactions, polygon drawing, and dynamic map rendering.
*   **Backend API**: Built with Django REST Framework. Receives geographical coordinates and manages analysis requests.
*   **Asynchronous Task Queue**: Uses Celery and Redis. Heavy geospatial processing (streaming satellite data) can take 30-60 seconds. Celery offloads this work to background worker processes so the main web server remains responsive and doesn't timeout during HTTP requests.

---

## 2. Core Features and Logic

### Feature A: Building Footprint Analysis
**Goal:** Calculate building density, total area, and land use estimations within a user-drawn Area of Interest (AOI).

*   **Process:**
    1. The user draws a geographic polygon (GeoJSON) on the interactive map.
    2. The backend fetches building footprint geometries within that bounding box (using OpenStreetMap/Overpass API or cached Microsoft Global Building Footprints).
    3. The retrieved geometries are spatially "clipped" strictly to the bounds of the user's drawn boundary.
    4. Buildings are analyzed and classified into size categories (Small, Medium, Large) based on their footprint area.
*   **Key Python Libraries**: `geopandas` (spatial dataframes), `shapely` (geometric operations), `pyproj` (projection engines).
*   **Mathematical / Geospatial Methods:**
    *   **Coordinate Reference System (CRS) Dynamic Reprojection:** Satellite coordinates are natively stored in **WGS84 (EPSG:4326)**, which uses degrees (Latitude/Longitude). You cannot accurately calculate physical area using degrees. Therefore, the system automatically calculates the correct localized **UTM (Universal Transverse Mercator)** zone for the user's drawn polygon and mathematically reprojects the geometries into 2D Cartesian coordinates (Meters).
    *   **Area Calculation:** Once in UTM, the system uses the Shoelace formula (polygon area calculation algorithm) to calculate exact square meter ($m^2$) physical footprints for metric aggregations.

---

### Feature B: Geospatial Spectral Similarity Search
**Goal:** Allow users to highlight a specific geographic feature (e.g., a specific mineral cut, a water body, or vegetation type) and instantly find all mathematically similar features across the map.

*   **Process:**
    1. **Target Selection**: The user draws a small reference polygon over the desired feature on the map.
    2. **STAC API Query**: The backend queries the public Element84 SpatioTemporal Asset Catalog (STAC) API to find the clearest Sentinel-2 satellite image covering the bounding box.
    3. **Cloud Optimized GeoTIFF (COG) Streaming**: Instead of downloading massive 100MB+ raw satellite images, the system uses smart HTTP Range Requests to *stream* only the exact bytes of pixel data needed for the drawn polygon.
    4. **Signature Extraction**: The system extracts multi-spectral pixel data (Red, Green, Blue, and Near-Infrared bands) from inside the reference polygon.
    5. **Matrix Scanning**: It then streams the pixel data for the rest of the map viewport and scans every pixel, comparing it to the reference signature.
    6. **Heatmap Generation**: Highly similar pixels are plotted as dark blue "hotspots", while dissimilar pixels are yellow. The image is encoded into Base64 and sent to the frontend to overlay on the map.
*   **Key Python Libraries**: `pystac-client` (API cataloging), `rasterio` and `rioxarray` (COG streaming and spatial clipping), `scikit-learn` (machine learning metrics), `matplotlib` (visual rendering).
*   **Mathematical Methods:**
    *   **Median Signature Vector**: The "Spectral Signature" of the target is created by determining the *median* numeric value of each spectral band inside the drawn polygon. Using the median (rather than the mean) mathematically filters out anomalies, noise, or shadows in the reference area.
    *   **Cosine Similarity**: This is the core formula used to match the materials. Instead of measuring Euclidean coordinate distance, Cosine Similarity measures the angular distance between two multi-dimensional vectors. 
        
        $$ \text{Similarity} = \cos(\theta) = \frac{A \cdot B}{\|A\| \|B\|} $$
        
        Where $A$ is the multi-spectral signature vector of the target, and $B$ is the vector of a pixel being scanned. This formula is highly effective for satellite imagery because it measures the *proportions* of light reflection (the material itself), making the algorithm highly resistant to shadows, cloud cover, or changes in overall sunlight intensity (magnitude differences).
