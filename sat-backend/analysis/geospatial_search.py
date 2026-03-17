import argparse
import json
import logging
from typing import List, Tuple, Dict, Any

import numpy as np
import geopandas as gpd
from shapely.geometry import shape, box
import rasterio
from rasterio.mask import mask
import rioxarray
from pystac_client import Client
from sklearn.metrics.pairwise import cosine_similarity
import matplotlib.pyplot as plt

# Set up raw logging for CLI usage
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Free STAC API Endpoints
# Element 84 Earth Search is excellent for Sentinel-2 without needing an API key
EARTH_SEARCH_API_URL = "https://earth-search.aws.element84.com/v1"
SENTINEL_COLLECTION = "sentinel-2-l2a"

# Sentinel-2 Bands we want to use for the spectral signature
# B04 = Red, B03 = Green, B02 = Blue, B08 = NIR
DEFAULT_BANDS = ["red", "green", "blue", "nir"]

def load_geojson_polygon(filepath: str) -> gpd.GeoDataFrame:
    """Loads a GeoJSON file containing a reference polygon into a GeoDataFrame."""
    logger.info(f"Loading reference polygon from {filepath}")
    gdf = gpd.read_file(filepath)
    if gdf.empty:
        raise ValueError("The provided GeoJSON file is empty.")
    # Ensure it's WGS84 (EPSG:4326) for STAC querying
    if gdf.crs != "EPSG:4326":
        gdf = gdf.to_crs("EPSG:4326")
    return gdf

def parse_bbox_string(bbox_str: str) -> List[float]:
    """Parses a comma-separated BBOX string into a list of floats."""
    try:
        bbox = [float(x.strip()) for x in bbox_str.split(",")]
        if len(bbox) != 4:
            raise ValueError
        return bbox
    except ValueError:
        raise ValueError("BBOX must be formatted as 'min_lon,min_lat,max_lon,max_lat'")

def search_stac_for_imagery(bbox: List[float], start_date: str, end_date: str, max_cloud_cover: int = 10) -> Any:
    """Queries the Element 84 Earth Search STAC API for Sentinel-2 imagery."""
    logger.info(f"Querying STAC API '{EARTH_SEARCH_API_URL}' for collection '{SENTINEL_COLLECTION}'")
    logger.info(f"BBOX: {bbox}, Dates: {start_date}/{end_date}, Max Cloud Cover: {max_cloud_cover}%")

    client = Client.open(EARTH_SEARCH_API_URL)
    
    search = client.search(
        collections=[SENTINEL_COLLECTION],
        bbox=bbox,
        datetime=f"{start_date}/{end_date}",
        query={"eo:cloud_cover": {"lt": max_cloud_cover}},
        max_items=5
    )
    
    items = list(search.items())
    if not items:
        raise RuntimeError("No suitable satellite imagery found for the given parameters.")
        
    logger.info(f"Found {len(items)} matching items. Using the one with lowest cloud cover.")
    # Sort by cloud cover and pick the clearest one
    items.sort(key=lambda item: item.properties.get("eo:cloud_cover", 100))
    best_item = items[0]
    
    logger.info(f"Selected Item ID: {best_item.id} (Cloud Cover: {best_item.properties.get('eo:cloud_cover')}%)")
    return best_item

def extract_signature_from_item(item: Any, gdf: gpd.GeoDataFrame, bands: List[str]) -> np.ndarray:
    """
    Given a STAC Item and a GeoDataFrame containing a polygon, this streams the 
    Cloud Optimized GeoTIFFs (COGs) for the specified bands, masks the data to the polygon,
    and returns the median spectral signature.
    """
    logger.info("Extracting spectral signature from reference polygon via COG streaming... (waiting for CRS from Rasterio)")
    
    signatures = []
    local_gdf = None
    geometries = None

    for band_name in bands:
        asset = item.assets.get(band_name)
        if not asset:
            logger.warning(f"Band '{band_name}' not found in STAC item. Skipping.")
            continue
            
        href = asset.href
        logger.info(f"Streaming band '{band_name}' from {href}")
        
        # We use rasterio with VSI (/vsicurl/) to stream ONLY the bytes we need
        # instead of downloading water/cloud/useless areas.
        with rasterio.open(href) as src:
            if local_gdf is None:
                # Wait until we actually open the TIFF to verify its real CRS
                # This fixes 'Input shapes do not overlap raster' bugs
                logger.info(f"Dynamically reprojecting reference polygon to raster crs: {src.crs}")
                local_gdf = gdf.to_crs(src.crs)
                geometries = local_gdf.geometry.values
                
            out_image, out_transform = mask(src, geometries, crop=True)
            
            # Mask out the nodata values (usually 0)
            nodata = src.nodata or 0
            valid_pixels = out_image[out_image != nodata]
            
            if len(valid_pixels) == 0:
                logger.error(f"No valid pixels found for band '{band_name}' inside the polygon.")
                continue
                
            # Calculate the median value to avoid outliers
            band_median = np.median(valid_pixels)
            signatures.append(band_median)
            
    signature_vector = np.array(signatures)
    logger.info(f"Calculated signature vector ({'-'.join(bands)}): {signature_vector}")
    return signature_vector

def stream_and_calculate_similarity(item: Any, search_bbox: List[float], reference_signature: np.ndarray, bands: List[str], output_file: str):
    """
    Streams the target search window, calculates cosine similarity against the reference,
    and saves the output.
    """
    logger.info("Streaming search area and calculating similarity grid...")
    
    # 1. Create a bounding box geometry for our search area
    search_geom = box(*search_bbox)
    search_gdf = gpd.GeoDataFrame(geometry=[search_geom], crs="EPSG:4326")
    search_geometries = None
    
    band_data = []
    out_meta = None
    
    # 2. Read the pixel data for the search area for all required bands
    for band_name in bands:
        asset = item.assets.get(band_name)
        if not asset:
            continue
            
        href = asset.href
        with rasterio.open(href) as src:
            if search_geometries is None:
                local_search_gdf = search_gdf.to_crs(src.crs)
                search_geometries = local_search_gdf.geometry.values
                
            try:
                out_image, out_transform = mask(src, search_geometries, crop=True)
            except ValueError as e:
                # Mask fails if it completely misses the raster grid footprint, e.g corner bounding
                logger.warning(f"Rasterio clip failed (bbox missing image intersect): {e}")
                continue
                
            band_data.append(out_image[0]) # Assuming single band per asset
            
            if out_meta is None:
                out_meta = src.meta.copy()
                out_meta.update({
                    "driver": "GTiff",
                    "height": out_image.shape[1],
                    "width": out_image.shape[2],
                    "transform": out_transform,
                    "count": 1,          # Similarity map is a single band (1 layer)
                    "dtype": 'float32',
                    "nodata": -1.0       # Similarity ranges from 0 to 1, -1 means nodata
                })
                
    # Stack the bands: Shape becomes (bands, height, width)
    cube = np.stack(band_data, axis=0)
    bands_count, height, width = cube.shape
    
    logger.info(f"Target search area pixel cube shape: {cube.shape}")
    
    # 3. Flatten the spatial dimensions for sklearn
    # New shape: (height * width, bands)
    pixels_flat = cube.reshape(bands_count, -1).T
    
    # Mask out completely dark/nodata pixels to save compute
    # Assuming pixels where all bands are 0 are nodata
    valid_mask = np.any(pixels_flat != 0, axis=1)
    
    # Prepare the target array (initialized to nodata)
    similarity_flat = np.full(pixels_flat.shape[0], -1.0, dtype=np.float32)
    
    # 4. Calculate Cosine Similarity locally (Zero Cost Compute)
    if np.any(valid_mask):
        valid_pixels = pixels_flat[valid_mask]
        # Reshape reference signature to (1, bands)
        ref_sig_2d = reference_signature.reshape(1, -1)
        
        # Calculate! 
        logger.info(f"Calculating Cosine Similarity for {len(valid_pixels)} valid pixels...")
        sim_scores = cosine_similarity(valid_pixels, ref_sig_2d)
        
        # Map the 1D results back to our flattened array
        similarity_flat[valid_mask] = sim_scores.flatten()
        
    # 5. Reshape back to spatial grid (height, width)
    similarity_grid = similarity_flat.reshape(height, width)
    
    # 6. Save the output
    logger.info(f"Saving similarity map to {output_file}")
    with rasterio.open(output_file, "w", **out_meta) as dest:
        dest.write(similarity_grid, 1)
        
    return similarity_grid

def plot_similarity(similarity_grid: np.ndarray, output_image: str = "similarity_preview.png"):
    """Quickly visualize the similarity matrix using matplotlib."""
    logger.info(f"Plotting similarity heatmap to {output_image}")
    plt.figure(figsize=(10, 8))
    # Mask our nodata values for plotting
    masked_grid = np.ma.masked_where(similarity_grid == -1.0, similarity_grid)
    
    img = plt.imshow(masked_grid, cmap='viridis', vmin=0.5, vmax=1.0) # Vmin 0.5 to highlight higher similarities
    plt.colorbar(img, label='Cosine Similarity Score')
    plt.title('Geospatial Spectral Similarity Map')
    plt.axis('off')
    plt.tight_layout()
    plt.savefig(output_image, dpi=150)
    plt.close()

def main():
    parser = argparse.ArgumentParser(description="Zero-Cost Geospatial Similarity Search using STAC COGs.")
    parser.add_argument("--reference", required=True, help="Path to reference GeoJSON polygon.")
    parser.add_argument("--search-bbox", required=True, help="Comma-separated BBOX: min_lon,min_lat,max_lon,max_lat")
    parser.add_argument("--dates", default="2023-01-01/2023-12-31", help="Date range (e.g., 2023-01-01/2023-12-31).")
    parser.add_argument("--cloud-cover", type=int, default=10, help="Maximum allowed cloud cover percentage.")
    parser.add_argument("--output", default="similarity_result.tif", help="Output GeoTIFF filename.")
    parser.add_argument("--plot", action="store_true", help="Generate a PNG preview visualization.")

    args = parser.parse_args()
    
    try:
        # 1. Parse Inputs
        target_bbox = parse_bbox_string(args.search_bbox)
        target_start, target_end = args.dates.split("/")
        
        # 2. Load Reference Geometry
        ref_gdf = load_geojson_polygon(args.reference)
        ref_bounds = ref_gdf.total_bounds # [minx, miny, maxx, maxy]
        
        # 3. Find Best Satellite Imagery for Reference Area
        logger.info("--- Phase 1: Locating imagery for Reference Signature ---")
        ref_item = search_stac_for_imagery(list(ref_bounds), target_start, target_end, args.cloud_cover)
        
        # 4. Extract Spectral Signature (Locally streaming COG)
        signature = extract_signature_from_item(ref_item, ref_gdf, DEFAULT_BANDS)
        
        # 5. Find Best Satellite Imagery for Target Search Area
        logger.info("--- Phase 2: Locating imagery for Target Search Area ---")
        search_item = search_stac_for_imagery(target_bbox, target_start, target_end, args.cloud_cover)
        
        # 6. Stream Target Area, Calculate Similarity, and Save Result
        sim_grid = stream_and_calculate_similarity(search_item, target_bbox, signature, DEFAULT_BANDS, args.output)
        
        # 7. Optional Plotting
        if args.plot:
            plot_similarity(sim_grid)
            
        logger.info("Similarity Search completed successfully.")
        
    except Exception as e:
        logger.error(f"Error during execution: {e}")

if __name__ == "__main__":
    main()
