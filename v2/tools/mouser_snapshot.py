#!/usr/bin/env python3
"""Guarda precio y existencias de Mouser de todo el catálogo de design.py.

La clave solo se lee de MOUSER_SEARCH_API_KEY y nunca se imprime. Se consulta por código de Mouser:
un mismo MPN puede existir en varios fabricantes y aquí importa cuál se compra.
"""
import datetime
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'PCB/BOM/mouser_snapshot.json'
CAMPOS = ('ManufacturerPartNumber Manufacturer MouserPartNumber Description Category Availability AvailabilityInStock LifecycleStatus '
          'IsDiscontinued Min Mult DataSheetUrl ProductDetailUrl PriceBreaks').split()


def main():
    import design as D
    key = os.environ.get('MOUSER_SEARCH_API_KEY')
    if not key:
        raise SystemExit('Falta MOUSER_SEARCH_API_KEY')
    salida = {'parts': {}}
    for i, (mpn, codigo) in enumerate(sorted(D.CATALOGO.items())):
        if i:
            time.sleep(2.3)      # la API limita las llamadas por minuto
        body = {'SearchByPartRequest': {'mouserPartNumber': codigo, 'partSearchOptions': 'Exact'}}
        req = urllib.request.Request('https://api.mouser.com/api/v1/search/partnumber?apiKey=' + key, json.dumps(body).encode(), {'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=35) as r:
                datos = json.load(r)
        except urllib.error.HTTPError as e:
            raise SystemExit(f'Mouser HTTP {e.code}')
        except urllib.error.URLError:
            raise SystemExit('Mouser: fallo de conexión')
        partes = [p for p in ((datos.get('SearchResults') or {}).get('Parts') or []) if p.get('MouserPartNumber') == codigo]
        if not partes:
            raise SystemExit(f'Sin coincidencia exacta: {mpn} ({codigo})')
        p = partes[0]
        v = {k: p.get(k) for k in CAMPOS}
        v['timestamp_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        salida['parts'][mpn] = v
        print(mpn, p.get('AvailabilityInStock'), (p.get('PriceBreaks') or [{}])[0].get('Price'), flush=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
