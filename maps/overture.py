"""Pumps, hospitals and restaurants from Overture Maps for each country, as lines the app reads: type latitude longitude gone name.
Only sure ones: a wrong pump is worse than a missing one. Sources: see https://docs.overturemaps.org/attribution/"""
import re, sys, urllib.request
import duckdb

HOME = 'https://overturemaps-us-west-2.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/'
newest = sorted(re.findall(r'<Prefix>release/([\d.-]+)/</Prefix>', urllib.request.urlopen(HOME, timeout=60).read().decode()))[-1]
print('Overture', newest)
COUNTRIES = {'PK': (60.8, 23.6, 77.9, 37.2), 'IN': (68.0, 6.5, 97.5, 35.7), 'SA': (34.4, 16.2, 55.8, 32.3), 'AE': (51.4, 22.5, 56.5, 26.2),
             'QA': (50.7, 24.4, 51.7, 26.3), 'OM': (51.9, 16.5, 60.0, 26.5), 'BH': (50.3, 25.5, 50.9, 26.4), 'KW': (46.5, 28.5, 48.6, 30.2)}
# RoadSigns number: (word in the taxonomy, how sure Overture must be, at most)
WANTED = {13: ('gas_station', 0.6, 20000), 14: ('hospital', 0.8, 5000), 17: ('restaurant', 0.93, 12000)}

db = duckdb.connect()
db.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'")
source = f"read_parquet('s3://overturemaps-us-west-2/release/{newest}/theme=places/type=place/*')"
print(db.execute(f"DESCRIBE SELECT * FROM {source} LIMIT 1").fetchall())
for code, (west, south, east, north) in COUNTRIES.items():
    db.execute(f"""CREATE OR REPLACE TABLE p AS SELECT bbox.xmin AS lng, bbox.ymin AS lat, confidence, names.primary AS name, taxonomy.primary AS kind, taxonomy.hierarchy AS above
        FROM {source} WHERE bbox.xmin BETWEEN {west} AND {east} AND bbox.ymin BETWEEN {south} AND {north} AND addresses[1].country = '{code}'""")
    lines = []
    for number, (word, sure, most) in WANTED.items():
        rows = db.execute("SELECT lat, lng, name FROM p WHERE list_contains(above, ?) AND confidence >= ? ORDER BY confidence DESC, lat LIMIT ?", [word, sure, most]).fetchall()
        everything = db.execute("SELECT COUNT(*) FROM p WHERE list_contains(above, ?)", [word]).fetchone()[0]
        print(code, word, len(rows), 'of', everything)
        lines += [f"{number} {lat:.5f} {lng:.5f} 0 {' '.join((name or '').split())[:60]}" for lat, lng, name in rows]
    if not lines: sys.exit(f'nothing for {code}')
    open(f'/tmp/places-{code}.txt', 'w').write('\n'.join(lines) + '\n')
