"""Prints every ready-made map of the mapsforge mirror: size in bytes, a tab, its path. For the table of countries in the app."""
import re, urllib.request
HOME = 'http://ftp-stud.hs-esslingen.de/pub/Mirrors/download.mapsforge.org/maps/v5/'

def look(path):
    page = urllib.request.urlopen(HOME + path, timeout=60).read().decode('utf-8', 'replace')
    for name in sorted(set(re.findall(r'href="([^"?/][^"?]*)"', page))):
        if name.endswith('/') and not name.startswith('.'):
            look(path + name)
        elif name.endswith('.map'):
            head = urllib.request.urlopen(urllib.request.Request(HOME + path + name, method='HEAD'), timeout=60)
            print('MAP', head.headers['Content-Length'], path + name, flush=True)

look('')
