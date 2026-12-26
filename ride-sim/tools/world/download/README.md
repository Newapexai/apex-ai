# Raw map data

These three scripts fetched the open data that the map is built from. They are working scripts, not a finished tool: they expect to be started from
a folder that contains `geo/` with a copy of `../common.py` and of the scripts, and they write their results into it.

| Script | Fetches | From |
|---|---|---|
| `scout.py` | Streets, buildings, land use, places | Overture Maps release 2026-12-16.0 (public S3 bucket) |
| `rasters.py dem` | Terrain height, 30 m | Copernicus DEM GLO-30 |
| `rasters.py wc` | Land cover, 10 m | ESA WorldCover 2021 |
| `rasters.py chm`, `chm2.py` | Tree height, 1 m | Meta and World Resources Institute |
| `rasters.py s2` | Aerial colour, 10 m | Copernicus Sentinel-2, 2025 |

They need `numpy`, `rasterio` and `pyarrow`, and no account. Overture removes old releases, so the release name in `scout.py` has to be changed to a
current one. A newer release gives a slightly different map.
