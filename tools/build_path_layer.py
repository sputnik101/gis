"""Слой пути: переходы, фонари и неосвещённые пешеходные участки из OSM.

Пишет в data/:
  crossings.json  [lon, lat, kind]  kind: 0 светофор, 1 размеченный, 2 без разметки, 3 неформальный, 4 неизвестно
  lamps.json      [lon, lat]        фонари (highway=street_lamp)
  unlit.json      [[[lon,lat],…]]   пешеходные пути с lit=no
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'pylibs'))
import requests
import osmium

URL = 'https://download.bbbike.org/osm/bbbike/Moscow/Moscow.osm.pbf'
HERE = os.path.dirname(os.path.abspath(__file__))
PBF = os.path.join(HERE, 'Moscow.osm.pbf')
OUT = os.path.join(HERE, '..', 'data')
LON0, LAT0, LON1, LAT1 = 36.8, 55.1, 38.2, 56.05
WALK_WAYS = {'footway', 'path', 'pedestrian', 'steps'}
KIND_RANK = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4}


def download():
    if os.path.exists(PBF) and os.path.getsize(PBF) > 50_000_000:
        print('PBF уже есть:', os.path.getsize(PBF))
        return
    print('качаю', URL)
    t0 = time.time()
    with requests.get(URL, stream=True, timeout=180) as r, open(PBF, 'wb') as f:
        r.raise_for_status()
        got = 0
        for chunk in r.iter_content(1024 * 256):
            f.write(chunk)
            got += len(chunk)
    print('скачано %.1f МБ за %.0f с' % (got / 1024 / 1024, time.time() - t0))


def cross_kind(t):
    if t.get('crossing') == 'traffic_signals' or t.get('crossing:signals') == 'yes' or t.get('highway') == 'traffic_signals':
        return 0
    c = (t.get('crossing') or '').strip().lower()
    if c in ('marked', 'zebra', 'uncontrolled'):
        return 1
    if c == 'unmarked':
        return 2
    if c in ('informal', 'no'):
        return 3
    if t.get('highway') == 'crossing' or c:
        return 4
    return None


class Layer(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.cross = {}
        self.lamps = {}
        self.unlit = []
        self.lit_no = 0

    def add_cross(self, lon, lat, kind):
        if not (LON0 <= lon <= LON1 and LAT0 <= lat <= LAT1):
            return
        key = (round(lon, 5), round(lat, 5))
        old = self.cross.get(key)
        if old is None or KIND_RANK[kind] < KIND_RANK[old]:
            self.cross[key] = kind

    def node(self, n):
        t = n.tags
        lon, lat = n.location.lon, n.location.lat
        if t.get('highway') == 'street_lamp' and (LON0 <= lon <= LON1 and LAT0 <= lat <= LAT1):
            self.lamps[(round(lon, 5), round(lat, 5))] = 1
        k = cross_kind(t)
        if k is not None:
            self.add_cross(lon, lat, k)

    def way(self, w):
        t = w.tags
        k = cross_kind(t)
        if k is not None and w.nodes:
            n0 = w.nodes[0]
            self.add_cross(n0.lon, n0.lat, k)
        if t.get('lit') == 'no' and t.get('highway') in WALK_WAYS:
            pts = []
            for n in w.nodes:
                if n.location and n.location.valid():
                    pts.append([round(n.location.lon, 5), round(n.location.lat, 5)])
            if len(pts) >= 2:
                self.unlit.append(pts)
                self.lit_no += 1


def main():
    download()
    print('разбираю…')
    t0 = time.time()
    h = Layer()
    h.apply_file(PBF, locations=True)
    print('переходов:', len(h.cross), 'фонарей:', len(h.lamps), 'неосвещённых путей:', len(h.unlit), 'за %.0f с' % (time.time() - t0))
    os.makedirs(OUT, exist_ok=True)
    crossings = [[lon, lat, kind] for (lon, lat), kind in sorted(h.cross.items())]
    lamps = [[lon, lat] for (lon, lat) in sorted(h.lamps)]
    with open(os.path.join(OUT, 'crossings.json'), 'w', encoding='utf-8') as f:
        json.dump(crossings, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(OUT, 'lamps.json'), 'w', encoding='utf-8') as f:
        json.dump(lamps, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(OUT, 'unlit.json'), 'w', encoding='utf-8') as f:
        json.dump(h.unlit, f, ensure_ascii=False, separators=(',', ':'))
    for name in ('crossings.json', 'lamps.json', 'unlit.json'):
        p = os.path.join(OUT, name)
        print(name, os.path.getsize(p), 'байт')


if __name__ == '__main__':
    main()
