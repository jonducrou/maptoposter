# Decisions Log

This document tracks architectural decisions and approaches that were tried, including what worked and what didn't.

## Suburb Boundaries Implementation (Jan 2026)

### Decision: Use OSM admin_level for boundaries
**Context:** Need to fetch suburb/neighbourhood boundaries from OSM.

**Approach:** Use `ox.features_from_point()` with `tags={'boundary': 'administrative', 'admin_level': str(level)}` to fetch administrative boundaries.

**Outcome:** Works well. Different countries use different admin_level values:
- Australia: 9, 10
- UK: 10, 11
- USA: 8, 9
- Germany: 9, 10
- Japan: 7, 8

### Decision: Derive suburb colours from theme['text']
**Context:** Existing themes don't have suburb-specific colours.

**Approach:** Calculate a lighter version of theme['text'] by moving 50% towards white, then use that as the default for suburb borders and labels.

**Outcome:** Works well - all existing themes get sensible suburb styling without modification.

### Decision: Filter labels by area, not borders
**Context:** Many small suburbs can clutter the map with overlapping labels.

**Approach:** Always show borders for all suburbs, but only show labels for suburbs above a minimum area threshold (controlled by `--min-suburb-area`).

**Outcome:** Provides good visual hierarchy. Users can adjust the threshold to balance detail vs clarity.

### Decision: Use z-order 2.5 for borders, 4 for labels
**Context:** Need suburb boundaries visible but not overwhelming.

**Approach:**
- Borders at z=2.5 (between parks z=2 and roads z=3) - visible but roads on top
- Labels at z=4 (above roads) - readable
- Render suburbs after ox.plot_graph (which sets axis limits) - z-order still positions correctly

**Outcome:** Creates clear visual hierarchy where suburb names are readable over roads. Rendering after roads ensures axis limits are properly set for centroid bounds checking.

### Decision: Use local cache directory for all OSM data
**Context:** OSMnx fetches data from Overpass API which can be slow. Need to cache suburb boundary data along with other map data.

**Approach:** Configure osmnx to use local `cache/` directory:
```python
ox.settings.cache_folder = CACHE_DIR
ox.settings.use_cache = True
```

**Outcome:** All OSM data (streets, water, parks, suburbs) is cached locally. Second runs are ~30 seconds faster.

### Decision: Calculate area in km² using latitude-adjusted conversion
**Context:** OSM geometries are in WGS84 degrees, need real-world area for filtering.

**Approach:** Convert degrees² to km² using latitude-adjusted conversion factor:
```python
km_per_deg_lat = 111.0
km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
area_km2 = area_deg2 * km_per_deg_lat * km_per_deg_lon
```

**Outcome:** Reasonably accurate for filtering purposes. Not geodetically precise but sufficient for label filtering.
