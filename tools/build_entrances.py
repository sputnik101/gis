"""Сборка среза входов в дома из OSM-выгрузки Москвы (BBBike).

Скачивает Moscow.osm.pbf во временную папку, вытаскивает узлы с тегом entrance
и пишет data/entrances.json: [lon, lat, код] — 87 тысяч входов в границах карты.

Нужны: pip install osmium requests
Запуск:  python tools/build_entrances.py
"""
import json
import os
import tempfile
import time

import requests
import osmium

URL = 'https://download.bbbike.org/osm/bbbike/Moscow/Moscow.osm.pbf'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'data', 'entrances.json')
PBF = os.path.join(tempfile.gettempdir(), 'Moscow.osm.pbf')
# Границы своей карты: от Химок до Люберец, от Внукова до Балашихи
LON0, LAT0, LON1, LAT1 = 36.8, 55.1, 38.2, 56.05
CODE = {'main':0,'yes':1,'staircase':2,'service':3,'shop':4,'home':5,'garage':6,'entrance':7,'secondary':8,'office':9,'gate':10,'parking':11}
SKIP = {'emergency', 'exit', 'basement'}


def download():
    if os.path.exists(PBF) and os.path.getsize(PBF) > 50_000_000:
        print('PBF уже есть:', PBF, os.path.getsize(PBF))
        return
    print('качаю', URL)
    t0 = time.time()
    with requests.get(URL, stream=True, timeout=120) as r, open(PBF, 'wb') as f:
        r.raise_for_status()
        got = 0
        for chunk in r.iter_content(1024 * 256):
            f.write(chunk)
            got += len(chunk)
            if got % (10 * 1024 * 1024) < 262144:
                print(f'  {got/1024/1024:.0f} МБ')
    print(f'скачано {got/1024/1024:.1f} МБ за {time.time()-t0:.0f} с')


class Entrances(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.types = {}

    def node(self, n):
        t = n.tags.get('entrance')
        if not t or t in SKIP:
            return
        lon, lat = n.location.lon, n.location.lat
        if not (LON0 <= lon <= LON1 and LAT0 <= lat <= LAT1):
            return
        self.rows.append([round(lon, 5), round(lat, 5), CODE.get(t, 99)])
        self.types[t] = self.types.get(t, 0) + 1


def main():
    download()
    print('разбираю PBF…')
    t0 = time.time()
    h = Entrances()
    h.apply_file(PBF, locations=False)
    print(f'входов в границах карты: {len(h.rows)}, за {time.time()-t0:.0f} с')
    print('типы:', sorted(h.types.items(), key=lambda x: -x[1])[:15])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(h.rows, f, ensure_ascii=False, separators=(',', ':'))
    print('записано', OUT, os.path.getsize(OUT), 'байт')


if __name__ == '__main__':
    main()
