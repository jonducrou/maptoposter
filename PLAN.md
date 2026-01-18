# Map to Poster - Implementation Plan

## Current Status
Feature complete: Suburb borders with labels implemented.

## Completed Features

### Suburb Boundaries Feature (Jan 2026)
Added ability to display suburb/administrative boundary outlines and optional labels on map posters.

**CLI Arguments:**
- `--suburbs` / `-s`: Enable suburb boundaries with labels (flag)
- `--admin-level`: Override OSM admin_level (int, default auto-detect by country)
- `--min-suburb-area`: Minimum area in km² for labels (float, default 0)

**Implementation:**
- `get_country_admin_levels(country)`: Returns appropriate OSM admin_level values per country
- `fetch_admin_boundaries(point, dist, admin_levels)`: Fetches boundaries via osmnx
- `get_suburb_theme_defaults(theme)`: Returns styling with sensible defaults
- `plot_suburb_boundaries(ax, boundaries, theme, min_area_km2, xlim, ylim)`: Renders borders and labels

**Z-Order Layer Hierarchy:**
| Z-Order | Layer           | Notes                              |
|---------|-----------------|-----------------------------------|
| 1       | Water           |                                   |
| 2       | Parks           |                                   |
| 2.5     | Suburb borders  | Rendered after roads for xlim/ylim |
| 3       | Roads (default) | ox.plot_graph sets axis limits    |
| 4       | Suburb labels   |                                   |
| 10      | Gradient fade   |                                   |
| 11      | Main text/title |                                   |

**Theme Integration:**
New optional theme properties (with sensible defaults derived from theme['text']):
- `suburb_border`: Border colour
- `suburb_border_width`: Line width (default 0.8)
- `suburb_border_alpha`: Opacity (default 0.5)
- `suburb_label`: Label colour
- `suburb_label_size`: Font size (default 8)
- `suburb_label_alpha`: Label opacity (default 0.6)

## Usage Examples

```bash
# Basic suburb borders
python create_map_poster.py -c "Brisbane" -C "Australia" -t ocean -d 15000 --suburbs

# Filter small suburbs from labels
python create_map_poster.py -c "Brisbane" -C "Australia" -t ocean -d 15000 --suburbs --min-suburb-area 1.0

# Override admin level
python create_map_poster.py -c "London" -C "UK" -t noir -d 12000 --suburbs --admin-level 10
```

## Future Enhancements
- [ ] Add suburb fill colours (currently outline only)
- [ ] Support for custom label positioning
- [ ] Label collision detection
