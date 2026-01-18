import osmnx as ox
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import matplotlib.colors as mcolors
import numpy as np
from geopy.geocoders import Nominatim
from tqdm import tqdm
import time
import json
import os
from datetime import datetime
import argparse

THEMES_DIR = "themes"
FONTS_DIR = "fonts"
POSTERS_DIR = "posters"
CACHE_DIR = "cache"

# Configure osmnx to use local cache directory
if not os.path.exists(CACHE_DIR):
    os.makedirs(CACHE_DIR)
ox.settings.cache_folder = CACHE_DIR
ox.settings.use_cache = True

def load_fonts():
    """
    Load Roboto fonts from the fonts directory.
    Returns dict with font paths for different weights.
    """
    fonts = {
        'bold': os.path.join(FONTS_DIR, 'Roboto-Bold.ttf'),
        'regular': os.path.join(FONTS_DIR, 'Roboto-Regular.ttf'),
        'light': os.path.join(FONTS_DIR, 'Roboto-Light.ttf')
    }
    
    # Verify fonts exist
    for weight, path in fonts.items():
        if not os.path.exists(path):
            print(f"⚠ Font not found: {path}")
            return None
    
    return fonts

FONTS = load_fonts()

def generate_output_filename(city, theme_name):
    """
    Generate unique output filename with city, theme, and datetime.
    """
    if not os.path.exists(POSTERS_DIR):
        os.makedirs(POSTERS_DIR)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    city_slug = city.lower().replace(' ', '_')
    filename = f"{city_slug}_{theme_name}_{timestamp}.png"
    return os.path.join(POSTERS_DIR, filename)

def get_available_themes():
    """
    Scans the themes directory and returns a list of available theme names.
    """
    if not os.path.exists(THEMES_DIR):
        os.makedirs(THEMES_DIR)
        return []
    
    themes = []
    for file in sorted(os.listdir(THEMES_DIR)):
        if file.endswith('.json'):
            theme_name = file[:-5]  # Remove .json extension
            themes.append(theme_name)
    return themes

def load_theme(theme_name="feature_based"):
    """
    Load theme from JSON file in themes directory.
    """
    theme_file = os.path.join(THEMES_DIR, f"{theme_name}.json")
    
    if not os.path.exists(theme_file):
        print(f"⚠ Theme file '{theme_file}' not found. Using default feature_based theme.")
        # Fallback to embedded default theme
        return {
            "name": "Feature-Based Shading",
            "bg": "#FFFFFF",
            "text": "#000000",
            "gradient_color": "#FFFFFF",
            "water": "#C0C0C0",
            "parks": "#F0F0F0",
            "road_motorway": "#0A0A0A",
            "road_primary": "#1A1A1A",
            "road_secondary": "#2A2A2A",
            "road_tertiary": "#3A3A3A",
            "road_residential": "#4A4A4A",
            "road_default": "#3A3A3A"
        }
    
    with open(theme_file, 'r') as f:
        theme = json.load(f)
        print(f"✓ Loaded theme: {theme.get('name', theme_name)}")
        if 'description' in theme:
            print(f"  {theme['description']}")
        return theme

# Load theme (can be changed via command line or input)
THEME = None  # Will be loaded later

def create_gradient_fade(ax, color, location='bottom', zorder=10):
    """
    Creates a fade effect at the top or bottom of the map.
    """
    vals = np.linspace(0, 1, 256).reshape(-1, 1)
    gradient = np.hstack((vals, vals))
    
    rgb = mcolors.to_rgb(color)
    my_colors = np.zeros((256, 4))
    my_colors[:, 0] = rgb[0]
    my_colors[:, 1] = rgb[1]
    my_colors[:, 2] = rgb[2]
    
    if location == 'bottom':
        my_colors[:, 3] = np.linspace(1, 0, 256)
        extent_y_start = 0
        extent_y_end = 0.25
    else:
        my_colors[:, 3] = np.linspace(0, 1, 256)
        extent_y_start = 0.75
        extent_y_end = 1.0

    custom_cmap = mcolors.ListedColormap(my_colors)
    
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    y_range = ylim[1] - ylim[0]
    
    y_bottom = ylim[0] + y_range * extent_y_start
    y_top = ylim[0] + y_range * extent_y_end
    
    ax.imshow(gradient, extent=[xlim[0], xlim[1], y_bottom, y_top], 
              aspect='auto', cmap=custom_cmap, zorder=zorder, origin='lower')

def get_edge_colors_by_type(G):
    """
    Assigns colors to edges based on road type hierarchy.
    Returns a list of colors corresponding to each edge in the graph.
    """
    edge_colors = []
    
    for u, v, data in G.edges(data=True):
        # Get the highway type (can be a list or string)
        highway = data.get('highway', 'unclassified')
        
        # Handle list of highway types (take the first one)
        if isinstance(highway, list):
            highway = highway[0] if highway else 'unclassified'
        
        # Assign color based on road type
        if highway in ['motorway', 'motorway_link']:
            color = THEME['road_motorway']
        elif highway in ['trunk', 'trunk_link', 'primary', 'primary_link']:
            color = THEME['road_primary']
        elif highway in ['secondary', 'secondary_link']:
            color = THEME['road_secondary']
        elif highway in ['tertiary', 'tertiary_link']:
            color = THEME['road_tertiary']
        elif highway in ['residential', 'living_street', 'unclassified']:
            color = THEME['road_residential']
        else:
            color = THEME['road_default']
        
        edge_colors.append(color)
    
    return edge_colors

def get_edge_widths_by_type(G):
    """
    Assigns line widths to edges based on road type.
    Major roads get thicker lines.
    """
    edge_widths = []
    
    for u, v, data in G.edges(data=True):
        highway = data.get('highway', 'unclassified')
        
        if isinstance(highway, list):
            highway = highway[0] if highway else 'unclassified'
        
        # Assign width based on road importance
        if highway in ['motorway', 'motorway_link']:
            width = 1.2
        elif highway in ['trunk', 'trunk_link', 'primary', 'primary_link']:
            width = 1.0
        elif highway in ['secondary', 'secondary_link']:
            width = 0.8
        elif highway in ['tertiary', 'tertiary_link']:
            width = 0.6
        else:
            width = 0.4
        
        edge_widths.append(width)
    
    return edge_widths


def filter_to_major_roads(G):
    """
    Filters graph to only include major roads (motorways, trunk, primary, secondary).
    Used when suburb mode is enabled to reduce visual clutter.
    """
    major_road_types = {
        'motorway', 'motorway_link',
        'trunk', 'trunk_link',
        'primary', 'primary_link',
        'secondary', 'secondary_link',
        'tertiary', 'tertiary_link',
    }

    edges_to_remove = []
    for u, v, key, data in G.edges(keys=True, data=True):
        highway = data.get('highway', 'unclassified')
        if isinstance(highway, list):
            highway = highway[0] if highway else 'unclassified'
        if highway not in major_road_types:
            edges_to_remove.append((u, v, key))

    G_filtered = G.copy()
    G_filtered.remove_edges_from(edges_to_remove)

    # Remove isolated nodes (nodes with no edges)
    isolated_nodes = list(nx.isolates(G_filtered))
    G_filtered.remove_nodes_from(isolated_nodes)

    return G_filtered


def get_coordinates(city, country):
    """
    Fetches coordinates for a given city and country using geopy.
    Includes rate limiting to be respectful to the geocoding service.
    """
    print("Looking up coordinates...")
    geolocator = Nominatim(user_agent="city_map_poster")
    
    # Add a small delay to respect Nominatim's usage policy
    time.sleep(1)
    
    location = geolocator.geocode(f"{city}, {country}")
    
    if location:
        print(f"✓ Found: {location.address}")
        print(f"✓ Coordinates: {location.latitude}, {location.longitude}")
        return (location.latitude, location.longitude)
    else:
        raise ValueError(f"Could not find coordinates for {city}, {country}")


def get_country_admin_levels(country):
    """
    Returns appropriate admin_level values for suburb boundaries based on country.
    Different countries use different admin_level values in OSM.
    """
    country_lower = country.lower()

    # Country-specific admin levels for suburb/neighbourhood boundaries
    admin_level_map = {
        'australia': [9, 10],
        'uk': [10, 11],
        'united kingdom': [10, 11],
        'great britain': [10, 11],
        'england': [10, 11],
        'usa': [8, 9],
        'united states': [8, 9],
        'canada': [8, 9],
        'germany': [9, 10],
        'france': [8, 9],
        'italy': [8, 9],
        'spain': [8, 9],
        'netherlands': [9, 10],
        'japan': [7, 8],
        'india': [8, 9],
        'brazil': [8, 9],
        'south africa': [9, 10],
        'new zealand': [9, 10],
    }

    return admin_level_map.get(country_lower, [9, 10])


def fetch_admin_boundaries(point, dist, admin_levels):
    """
    Fetches administrative boundaries from OSM.
    Returns GeoDataFrame with polygon boundaries or None if none found.
    """
    from shapely.geometry import Polygon, MultiPolygon
    import geopandas as gpd
    import pandas as pd

    all_boundaries = []

    for level in admin_levels:
        try:
            boundaries = ox.features_from_point(
                point,
                tags={'boundary': 'administrative', 'admin_level': str(level)},
                dist=dist
            )
            if boundaries is not None and not boundaries.empty:
                # Filter to only Polygon and MultiPolygon geometries
                mask = boundaries.geometry.apply(
                    lambda g: isinstance(g, (Polygon, MultiPolygon))
                )
                filtered = boundaries[mask]
                if not filtered.empty:
                    all_boundaries.append(filtered)
        except Exception as e:
            # Silently continue if a particular level fails
            pass

    if not all_boundaries:
        return None

    # Combine all boundaries into single GeoDataFrame
    combined = pd.concat(all_boundaries, ignore_index=True)
    return gpd.GeoDataFrame(combined, geometry='geometry')


def get_suburb_theme_defaults(theme):
    """
    Returns suburb styling with defaults for missing theme keys.
    Auto-derives colours based on theme brightness for good contrast.
    """
    import matplotlib.colors as mcolors

    bg_color = theme.get('bg', '#FFFFFF')
    text_color = theme.get('text', '#000000')

    # Calculate background luminance to determine if theme is light or dark
    bg_rgb = mcolors.to_rgb(bg_color)
    bg_luminance = 0.299 * bg_rgb[0] + 0.587 * bg_rgb[1] + 0.114 * bg_rgb[2]
    is_dark_theme = bg_luminance < 0.5

    if is_dark_theme:
        # Dark theme: use lighter, muted version of text colour
        text_rgb = mcolors.to_rgb(text_color)
        # Desaturate and lighten for subtle appearance
        avg = sum(text_rgb) / 3
        muted_rgb = tuple(c * 0.6 + avg * 0.4 for c in text_rgb)
        # Lighten slightly
        border_rgb = tuple(min(1.0, c * 1.2) for c in muted_rgb)
        label_rgb = tuple(min(1.0, c * 1.4) for c in muted_rgb)
        border_alpha = 0.4
        label_alpha = 0.5
    else:
        # Light theme: use darker, muted version
        text_rgb = mcolors.to_rgb(text_color)
        # Blend towards grey for subtlety
        grey = 0.5
        border_rgb = tuple(c * 0.7 + grey * 0.3 for c in text_rgb)
        label_rgb = tuple(c * 0.6 + grey * 0.4 for c in text_rgb)
        border_alpha = 0.35
        label_alpha = 0.5

    border_hex = mcolors.to_hex(border_rgb)
    label_hex = mcolors.to_hex(label_rgb)

    return {
        'suburb_border': theme.get('suburb_border', border_hex),
        'suburb_border_width': theme.get('suburb_border_width', 1.0),
        'suburb_border_alpha': theme.get('suburb_border_alpha', border_alpha),
        'suburb_label': theme.get('suburb_label', label_hex),
        'suburb_label_size': theme.get('suburb_label_size', 7),
        'suburb_label_alpha': theme.get('suburb_label_alpha', label_alpha),
    }


def plot_suburb_boundaries(ax, boundaries, theme, min_area_km2, xlim, ylim, max_area_km2=50.0, labels_only=False):
    """
    Plots suburb boundary outlines and labels.
    - Boundaries are plotted at z=2.5 (between parks and roads)
    - Labels are plotted at z=4 (above roads)
    - Small suburbs (below min_area_km2) don't get labels but still show borders
    - Large boundaries (above max_area_km2) are excluded entirely (e.g. regional divisions)
    """
    if boundaries is None or boundaries.empty:
        return

    import math

    suburb_style = get_suburb_theme_defaults(theme)

    # Filter out boundaries that are too large (regional/divisional boundaries)
    def calc_area_km2(geom):
        centroid = geom.centroid
        lat = centroid.y
        km_per_deg_lat = 111.0
        km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
        return geom.area * km_per_deg_lat * km_per_deg_lon

    boundaries = boundaries.copy()
    boundaries['area_km2'] = boundaries.geometry.apply(calc_area_km2)
    filtered_boundaries = boundaries[boundaries['area_km2'] <= max_area_km2]

    if filtered_boundaries.empty:
        return

    # Plot boundary outlines (unless labels_only mode)
    if not labels_only:
        filtered_boundaries.boundary.plot(
            ax=ax,
            color=suburb_style['suburb_border'],
            linewidth=suburb_style['suburb_border_width'],
            alpha=suburb_style['suburb_border_alpha'],
            zorder=2.5
        )

    # Get font for labels
    if FONTS:
        from matplotlib.font_manager import FontProperties
        font_suburb = FontProperties(
            fname=FONTS['regular'],
            size=suburb_style['suburb_label_size']
        )
    else:
        from matplotlib.font_manager import FontProperties
        font_suburb = FontProperties(
            family='monospace',
            size=suburb_style['suburb_label_size']
        )

    # Plot labels at centroids for suburbs above minimum area
    for idx, row in filtered_boundaries.iterrows():
        geom = row.geometry
        area_km2 = row['area_km2']

        # Get suburb name
        name = row.get('name', None)
        if not name or not isinstance(name, str):
            continue

        # Skip label if below minimum area
        if area_km2 < min_area_km2:
            continue

        # Check if centroid is within plot bounds
        centroid = geom.centroid
        if not (xlim[0] <= centroid.x <= xlim[1] and ylim[0] <= centroid.y <= ylim[1]):
            continue

        # Plot label at centroid (replace spaces with newlines for multi-word names)
        label_text = name.upper().replace(' ', '\n')
        ax.text(
            centroid.x, centroid.y,
            label_text,
            fontproperties=font_suburb,
            color=suburb_style['suburb_label'],
            alpha=suburb_style['suburb_label_alpha'],
            ha='center', va='center',
            zorder=4
        )


def create_poster(city, country, point, dist, output_file,
                  show_suburbs=False, admin_level=None, min_suburb_area=0.0,
                  suburb_labels_only=False):
    print(f"\nGenerating map for {city}, {country}...")

    # Determine progress steps (4 if suburbs enabled, else 3)
    total_steps = 4 if show_suburbs else 3
    suburbs = None

    # Progress bar for data fetching
    with tqdm(total=total_steps, desc="Fetching map data", unit="step", bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}') as pbar:
        # 1. Fetch Street Network
        pbar.set_description("Downloading street network")
        G = ox.graph_from_point(point, dist=dist, dist_type='bbox', network_type='all')
        pbar.update(1)
        time.sleep(0.5)  # Rate limit between requests

        # 2. Fetch Water Features
        pbar.set_description("Downloading water features")
        try:
            water = ox.features_from_point(point, tags={'natural': 'water', 'waterway': 'riverbank'}, dist=dist)
            # Filter to polygons only (exclude points like fountains)
            if water is not None and not water.empty:
                from shapely.geometry import Polygon, MultiPolygon
                water = water[water.geometry.apply(lambda g: isinstance(g, (Polygon, MultiPolygon)))]
        except:
            water = None
        pbar.update(1)
        time.sleep(0.3)

        # 3. Fetch Parks
        pbar.set_description("Downloading parks/green spaces")
        try:
            parks = ox.features_from_point(point, tags={'leisure': 'park', 'landuse': 'grass'}, dist=dist)
            # Filter to polygons only (exclude points like benches, bins)
            if parks is not None and not parks.empty:
                from shapely.geometry import Polygon, MultiPolygon
                parks = parks[parks.geometry.apply(lambda g: isinstance(g, (Polygon, MultiPolygon)))]
        except:
            parks = None
        pbar.update(1)

        # 4. Fetch Suburb Boundaries (if enabled)
        if show_suburbs:
            pbar.set_description("Downloading suburb boundaries")
            time.sleep(0.3)
            if admin_level is not None:
                admin_levels = [admin_level]
            else:
                admin_levels = get_country_admin_levels(country)
            try:
                suburbs = fetch_admin_boundaries(point, dist, admin_levels)
                if suburbs is not None:
                    print(f"  Found {len(suburbs)} suburb boundaries")
            except Exception as e:
                print(f"  Warning: Could not fetch suburb boundaries: {e}")
                suburbs = None
            pbar.update(1)

    print("✓ All data downloaded successfully!")
    
    # 2. Setup Plot
    print("Rendering map...")
    fig, ax = plt.subplots(figsize=(12, 16), facecolor=THEME['bg'])
    ax.set_facecolor(THEME['bg'])
    ax.set_position([0, 0, 1, 1])
    
    # 3. Plot Layers
    # Layer 1: Polygons (below roads)
    if water is not None and not water.empty:
        water.plot(ax=ax, facecolor=THEME['water'], edgecolor='none', zorder=0.5)
    if parks is not None and not parks.empty:
        parks.plot(ax=ax, facecolor=THEME['parks'], edgecolor='none', zorder=0.6)

    # Layer 2: Roads with hierarchy coloring (z=3)
    # Filter to major roads only when suburb mode is enabled
    if show_suburbs:
        print("Filtering to major roads...")
        G = filter_to_major_roads(G)

    print("Applying road hierarchy colors...")
    edge_colors = get_edge_colors_by_type(G)
    edge_widths = get_edge_widths_by_type(G)

    ox.plot_graph(
        G, ax=ax, bgcolor=THEME['bg'],
        node_size=0,
        edge_color=edge_colors,
        edge_linewidth=edge_widths,
        show=False, close=False
    )

    # Layer 3: Suburb boundaries (z=2.5) and labels (z=4)
    # Rendered after roads so axis limits are set, but z-order places borders below roads
    if show_suburbs and suburbs is not None:
        print("Rendering suburb labels..." if suburb_labels_only else "Rendering suburb boundaries...")
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        plot_suburb_boundaries(ax, suburbs, THEME, min_suburb_area, xlim, ylim, labels_only=suburb_labels_only)

    # Layer 4: Gradients (Top and Bottom)
    create_gradient_fade(ax, THEME['gradient_color'], location='bottom', zorder=10)
    create_gradient_fade(ax, THEME['gradient_color'], location='top', zorder=10)
    
    # 4. Typography using Roboto font
    if FONTS:
        font_main = FontProperties(fname=FONTS['bold'], size=60)
        font_top = FontProperties(fname=FONTS['bold'], size=40)
        font_sub = FontProperties(fname=FONTS['light'], size=22)
        font_coords = FontProperties(fname=FONTS['regular'], size=14)
    else:
        # Fallback to system fonts
        font_main = FontProperties(family='monospace', weight='bold', size=60)
        font_top = FontProperties(family='monospace', weight='bold', size=40)
        font_sub = FontProperties(family='monospace', weight='normal', size=22)
        font_coords = FontProperties(family='monospace', size=14)
    
    spaced_city = "  ".join(list(city.upper()))

    # --- BOTTOM TEXT ---
    ax.text(0.5, 0.14, spaced_city, transform=ax.transAxes,
            color=THEME['text'], ha='center', fontproperties=font_main, zorder=11)
    
    ax.text(0.5, 0.10, country.upper(), transform=ax.transAxes,
            color=THEME['text'], ha='center', fontproperties=font_sub, zorder=11)
    
    lat, lon = point
    coords = f"{lat:.4f}° N / {lon:.4f}° E" if lat >= 0 else f"{abs(lat):.4f}° S / {lon:.4f}° E"
    if lon < 0:
        coords = coords.replace("E", "W")
    
    ax.text(0.5, 0.07, coords, transform=ax.transAxes,
            color=THEME['text'], alpha=0.7, ha='center', fontproperties=font_coords, zorder=11)
    
    ax.plot([0.4, 0.6], [0.125, 0.125], transform=ax.transAxes, 
            color=THEME['text'], linewidth=1, zorder=11)

    # --- ATTRIBUTION (bottom right) ---
    if FONTS:
        font_attr = FontProperties(fname=FONTS['light'], size=8)
    else:
        font_attr = FontProperties(family='monospace', size=8)
    
    ax.text(0.98, 0.02, "© OpenStreetMap contributors", transform=ax.transAxes,
            color=THEME['text'], alpha=0.5, ha='right', va='bottom', 
            fontproperties=font_attr, zorder=11)

    # 5. Save
    print(f"Saving to {output_file}...")
    plt.savefig(output_file, dpi=300, facecolor=THEME['bg'])
    plt.close()
    print(f"✓ Done! Poster saved as {output_file}")

def print_examples():
    """Print usage examples."""
    print("""
City Map Poster Generator
=========================

Usage:
  python create_map_poster.py --city <city> --country <country> [options]

Examples:
  # Iconic grid patterns
  python create_map_poster.py -c "New York" -C "USA" -t noir -d 12000           # Manhattan grid
  python create_map_poster.py -c "Barcelona" -C "Spain" -t warm_beige -d 8000   # Eixample district grid
  
  # Waterfront & canals
  python create_map_poster.py -c "Venice" -C "Italy" -t blueprint -d 4000       # Canal network
  python create_map_poster.py -c "Amsterdam" -C "Netherlands" -t ocean -d 6000  # Concentric canals
  python create_map_poster.py -c "Dubai" -C "UAE" -t midnight_blue -d 15000     # Palm & coastline
  
  # Radial patterns
  python create_map_poster.py -c "Paris" -C "France" -t pastel_dream -d 10000   # Haussmann boulevards
  python create_map_poster.py -c "Moscow" -C "Russia" -t noir -d 12000          # Ring roads
  
  # Organic old cities
  python create_map_poster.py -c "Tokyo" -C "Japan" -t japanese_ink -d 15000    # Dense organic streets
  python create_map_poster.py -c "Marrakech" -C "Morocco" -t terracotta -d 5000 # Medina maze
  python create_map_poster.py -c "Rome" -C "Italy" -t warm_beige -d 8000        # Ancient street layout
  
  # Coastal cities
  python create_map_poster.py -c "San Francisco" -C "USA" -t sunset -d 10000    # Peninsula grid
  python create_map_poster.py -c "Sydney" -C "Australia" -t ocean -d 12000      # Harbor city
  python create_map_poster.py -c "Mumbai" -C "India" -t contrast_zones -d 18000 # Coastal peninsula
  
  # River cities
  python create_map_poster.py -c "London" -C "UK" -t noir -d 15000              # Thames curves
  python create_map_poster.py -c "Budapest" -C "Hungary" -t copper_patina -d 8000  # Danube split

  # With suburb boundaries and labels
  python create_map_poster.py -c "Brisbane" -C "Australia" -t ocean -d 15000 --suburbs
  python create_map_poster.py -c "Melbourne" -C "Australia" -t noir -d 12000 --suburbs --min-suburb-area 1.0

  # List themes
  python create_map_poster.py --list-themes

Options:
  --city, -c           City name (required)
  --country, -C        Country name (required)
  --theme, -t          Theme name (default: feature_based)
  --distance, -d       Map radius in meters (default: 29000)
  --suburbs, -s        Enable suburb boundaries with labels
  --admin-level        Override OSM admin_level for suburb boundaries
  --min-suburb-area    Minimum area in km² for suburb labels (default: 0)
  --list-themes        List all available themes

Distance guide:
  4000-6000m   Small/dense cities (Venice, Amsterdam old center)
  8000-12000m  Medium cities, focused downtown (Paris, Barcelona)
  15000-20000m Large metros, full city view (Tokyo, Mumbai)

Available themes can be found in the 'themes/' directory.
Generated posters are saved to 'posters/' directory.
""")

def list_themes():
    """List all available themes with descriptions."""
    available_themes = get_available_themes()
    if not available_themes:
        print("No themes found in 'themes/' directory.")
        return
    
    print("\nAvailable Themes:")
    print("-" * 60)
    for theme_name in available_themes:
        theme_path = os.path.join(THEMES_DIR, f"{theme_name}.json")
        try:
            with open(theme_path, 'r') as f:
                theme_data = json.load(f)
                display_name = theme_data.get('name', theme_name)
                description = theme_data.get('description', '')
        except:
            display_name = theme_name
            description = ''
        print(f"  {theme_name}")
        print(f"    {display_name}")
        if description:
            print(f"    {description}")
        print()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate beautiful map posters for any city",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python create_map_poster.py --city "New York" --country "USA"
  python create_map_poster.py --city Tokyo --country Japan --theme midnight_blue
  python create_map_poster.py --city Paris --country France --theme noir --distance 15000
  python create_map_poster.py --list-themes
        """
    )
    
    parser.add_argument('--city', '-c', type=str, help='City name')
    parser.add_argument('--country', '-C', type=str, help='Country name')
    parser.add_argument('--theme', '-t', type=str, default='feature_based', help='Theme name (default: feature_based)')
    parser.add_argument('--distance', '-d', type=int, default=29000, help='Map radius in meters (default: 29000)')
    parser.add_argument('--list-themes', action='store_true', help='List all available themes')
    parser.add_argument('--suburbs', '-s', action='store_true', help='Enable suburb boundaries with labels')
    parser.add_argument('--suburb-labels-only', action='store_true', help='Show suburb labels without border lines')
    parser.add_argument('--admin-level', type=int, default=None, help='Override OSM admin_level for suburb boundaries')
    parser.add_argument('--min-suburb-area', type=float, default=0.0, help='Minimum area in km² for suburb labels (default: 0)')
    
    args = parser.parse_args()
    
    # If no arguments provided, show examples
    if len(os.sys.argv) == 1:
        print_examples()
        os.sys.exit(0)
    
    # List themes if requested
    if args.list_themes:
        list_themes()
        os.sys.exit(0)
    
    # Validate required arguments
    if not args.city or not args.country:
        print("Error: --city and --country are required.\n")
        print_examples()
        os.sys.exit(1)
    
    # Validate theme exists
    available_themes = get_available_themes()
    if args.theme not in available_themes:
        print(f"Error: Theme '{args.theme}' not found.")
        print(f"Available themes: {', '.join(available_themes)}")
        os.sys.exit(1)
    
    print("=" * 50)
    print("City Map Poster Generator")
    print("=" * 50)
    
    # Load theme
    THEME = load_theme(args.theme)
    
    # Get coordinates and generate poster
    try:
        coords = get_coordinates(args.city, args.country)
        output_file = generate_output_filename(args.city, args.theme)
        create_poster(
            args.city, args.country, coords, args.distance, output_file,
            show_suburbs=args.suburbs,
            admin_level=args.admin_level,
            min_suburb_area=args.min_suburb_area,
            suburb_labels_only=args.suburb_labels_only
        )
        
        print("\n" + "=" * 50)
        print("✓ Poster generation complete!")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        os.sys.exit(1)
