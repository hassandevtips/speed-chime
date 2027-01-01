#!/usr/bin/env python3
"""Finds petrol pumps, hospitals and restaurants that OpenStreetMap does not have, for any country.

    pip install duckdb
    python3 find_places.py PK             one country, by its two letters
    python3 find_places.py PK IN SA       several
    python3 find_places.py all            every country in the world (hours)
    python3 find_places.py PK --all-places   also those OpenStreetMap has (quicker: it is not asked)

Writes for each country, in the folder given with --to (this one when left out):
    places-PK.txt   for the app: type latitude longitude gone name
    places-PK.csv   for people: opens in Excel, with a link to each place

The places come from the Overture Maps Foundation (https://docs.overturemaps.org/attribution/), new once a month.
OpenStreetMap is asked through Overpass. Both are free and may be used in an app, with credit.
"""
import argparse, csv, json, math, os, re, sys, time, urllib.parse, urllib.request

# The app's number: (name, word in Overture's taxonomy, how sure Overture must be that it exists, at most, the same in OpenStreetMap)
KINDS = {
    13: ('Petrol pump', 'gas_station', 0.6, 20000, {'fuel'}),
    14: ('Hospital', 'hospital', 0.8, 5000, {'hospital', 'clinic'}),
    17: ('Restaurant', 'restaurant', 0.93, 12000, {'restaurant', 'fast_food', 'cafe'}),
}
SAME_PLACE = 100  # metres
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter']
BUCKET = 'overturemaps-us-west-2'
AGENT = {'User-Agent': 'SpeedChime-find-places/1 (+https://github.com/hassandevtips/speed-chime)'}


def newest_release():
    url = f'https://{BUCKET}.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/'
    page = urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60).read().decode()
    return sorted(re.findall(r'<Prefix>release/([\d.-]+)/</Prefix>', page))[-1]


def open_overture():
    import duckdb
    db = duckdb.connect()
    db.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'")
    release = newest_release()
    print('Overture', release, flush=True)
    return db, f's3://{BUCKET}/release/{release}'


def country_boxes(db, release):
    """{code: (west, south, east, north)} of every country in the world, and of places like Hong Kong or Greenland."""
    rows = db.execute(f"""SELECT country, MIN(bbox.xmin), MIN(bbox.ymin), MAX(bbox.xmax), MAX(bbox.ymax)
        FROM read_parquet('{release}/theme=divisions/type=division_area/*') WHERE subtype IN ('country', 'dependency') GROUP BY country""").fetchall()
    return {r[0]: r[1:] for r in rows if r[0] and re.fullmatch('[A-Z]{2}', r[0])}


def overture_places(db, release, country, box):
    west, south, east, north = (float(x) for x in box)
    db.execute(f"""CREATE OR REPLACE TEMP TABLE p AS SELECT bbox.ymin AS lat, bbox.xmin AS lng, names.primary AS name, confidence, taxonomy.hierarchy AS kinds
        FROM read_parquet('{release}/theme=places/type=place/*')
        WHERE bbox.xmin BETWEEN {west} AND {east} AND bbox.ymin BETWEEN {south} AND {north} AND addresses[1].country = ?""", [country])
    found = {}
    for number, (_, word, sure, most, _) in KINDS.items():
        found[number] = [(lat, lng, ' '.join((name or '').split())[:60]) for lat, lng, name in db.execute(
            'SELECT lat, lng, name FROM p WHERE list_contains(kinds, ?) AND confidence >= ? ORDER BY confidence DESC, lat, lng LIMIT ?', [word, sure, most]).fetchall()]
    return found


def osm_places(country):
    """{number: [(lat, lng)]} or None when Overpass does not answer."""
    kinds = '|'.join(sorted(set().union(*(k[4] for k in KINDS.values()))))
    query = f'[out:json][timeout:900][maxsize:1073741824];area["ISO3166-1"="{country}"][admin_level=2]->.a;nwr(area.a)[amenity~"^({kinds})$"];out tags center qt;'
    for wait in (0, 60, 300):
        time.sleep(wait)
        for server in OVERPASS:
            try:
                body = urllib.parse.urlencode({'data': query}).encode()
                answer = json.load(urllib.request.urlopen(urllib.request.Request(server, body, AGENT), timeout=960))
                if answer.get('remark') or not answer['elements']:
                    raise ValueError(answer.get('remark') or 'nothing for this country')
                places = {number: [] for number in KINDS}
                for e in answer['elements']:
                    at = e.get('center', e)
                    for number, kind in KINDS.items():
                        if e.get('tags', {}).get('amenity') in kind[4] and 'lat' in at:
                            places[number].append((at['lat'], at['lon']))
                return places
            except Exception as problem:  # busy servers are normal: the next one, then later again
                print('  Overpass:', str(problem)[:120], flush=True)
    return None


def missing(wanted, known, metres=SAME_PLACE):
    """Those of wanted with no known one near them, and each of wanted once."""
    step = metres / 111195
    farthest = max((abs(p[0]) for p in list(wanted) + list(known)), default=0)
    wide = step / max(0.01, math.cos(math.radians(min(farthest + 1, 89))))  # one width for all, so that neighbours are always found
    grid = {}

    def cell(lat, lng):
        return int(lat // step), int(lng // wide)

    def near(lat, lng):
        y, x = cell(lat, lng)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for a, b in grid.get((y + dy, x + dx), ()):
                    if math.hypot(a - lat, (b - lng) * math.cos(math.radians(lat))) <= step:
                        return True
        return False

    for lat, lng in known:
        grid.setdefault(cell(lat, lng), []).append((lat, lng))
    left = []
    for place in wanted:
        if not near(place[0], place[1]):
            left.append(place)
            grid.setdefault(cell(place[0], place[1]), []).append(place[:2])
    return left


def write(folder, country, found):
    with open(os.path.join(folder, f'places-{country}.txt'), 'w', encoding='utf-8') as app:
        for number, places in found.items():
            for lat, lng, name in places:
                app.write(f'{number} {lat:.5f} {lng:.5f} 0 {name}\n')
    with open(os.path.join(folder, f'places-{country}.csv'), 'w', encoding='utf-8-sig', newline='') as people:
        table = csv.writer(people)
        table.writerow(['Kind', 'Name', 'Latitude', 'Longitude', 'See it'])
        for number, places in found.items():
            for lat, lng, name in places:
                safe = "'" + name if name[:1] in ('=', '+', '-', '@') else name  # Excel would take it for a formula
                table.writerow([KINDS[number][0], safe, f'{lat:.5f}', f'{lng:.5f}', f'https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lng:.5f}#map=18/{lat:.5f}/{lng:.5f}'])


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument('countries', nargs='+', help='two letters each, or "all"')
    ask.add_argument('--to', default='.', help='folder for the files')
    ask.add_argument('--all-places', action='store_true', help='also the ones OpenStreetMap has')
    said = ask.parse_args()
    os.makedirs(said.to, exist_ok=True)
    db, release = open_overture()
    boxes = country_boxes(db, release)
    wanted = sorted(boxes) if [c.lower() for c in said.countries] == ['all'] else [c.upper() for c in said.countries]
    unknown = [c for c in wanted if c not in boxes]
    if unknown:
        print('Overture does not know: ' + ', '.join(unknown), flush=True)
        wanted = [c for c in wanted if c in boxes]
    failed = []
    for country in wanted:
        try:
            found = overture_places(db, release, country, boxes[country])
            known = None if said.all_places else osm_places(country)
            for number, places in found.items():
                left = missing(places, known[number] if known else [])
                print(f'{country} {KINDS[number][0]}: {len(left)}' + (f' missing in OpenStreetMap, which has {len(known[number])}' if known else ' in Overture'), flush=True)
                found[number] = left
            if known is None and not said.all_places:
                print(f'{country}: OpenStreetMap did not answer, so the list also has places it may know. The app shows each only once.', flush=True)
            if any(found.values()):  # GitHub refuses empty files
                write(said.to, country, found)
            else:
                print(f'{country}: nothing sure enough, so no list')
        except Exception as problem:  # one country must not stop the others
            failed.append(country)
            print(f'{country}: {problem}', flush=True)
    if failed:
        sys.exit('Not done: ' + ', '.join(failed))


if __name__ == '__main__':
    main()
