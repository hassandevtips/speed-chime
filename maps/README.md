# The maps of Speed Chime

Every week GitHub builds them from the newest OpenStreetMap data of [Geofabrik](https://download.geofabrik.de/), with [mapsforge-creator](https://github.com/mapsforge/mapsforge-creator), and puts them in the release "maps". The app gets them there by itself on Wi-Fi.

Map data © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright). Something missing? Add it on openstreetmap.org: it is in the next map.

`signs.xml` lists what our maps have and ordinary ones do not: speed cameras, check posts and speed breakers.

`places-PK.txt` and the like: petrol pumps, hospitals and restaurants that OpenStreetMap may not have, from the [Overture Maps Foundation](https://overturemaps.org) ([sources and licences](https://docs.overturemaps.org/attribution/)). Renewed every week; Overture itself brings new data once a month.

`find_places.py` makes these lists for any country: `pip install duckdb`, then `python3 find_places.py PK` or `python3 find_places.py all`.
