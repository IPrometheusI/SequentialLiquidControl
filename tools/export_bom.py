#!/usr/bin/env python3
"""Lista de compra de una placa: Mouser para la PCB y CRCibernética para las cargas y sensores.

Para cada pieza elige la cantidad a comprar que da el menor costo total: a veces 10 unidades salen
más baratas que 6, porque el escalón de precio cae mucho. Nunca hace un pedido.
"""
import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import design as D

ROOT = Path(__file__).resolve().parents[1]
IVA = 0.13


def mejor_compra(necesarias, s):
    """Devuelve (comprar, unitario, escalón) con el menor total entre la cantidad justa y los escalones superiores."""
    tramos = sorted(s['PriceBreaks'], key=lambda t: t['Quantity'])
    assert all(t['Currency'] == 'CRC' for t in tramos), s['ManufacturerPartNumber']

    def precio(q):
        return float(next(t for t in reversed(tramos) if t['Quantity'] <= q)['RawPrice'])

    minimo = max(necesarias, int(s.get('Min') or 1))
    candidatos = [minimo] + [t['Quantity'] for t in tramos if t['Quantity'] > minimo]
    comprar = min(candidatos, key=lambda q: (q * precio(q), q))
    return comprar, precio(comprar)


def main():
    grupos = defaultdict(list)
    for p in D.PIEZAS:
        if p['mpn']:
            grupos[p['mpn']].append(p)
    filas = []
    total = 0.0
    for mpn, pp in sorted(grupos.items()):
        s = D.SNAPSHOT[mpn]
        stock = int(s['AvailabilityInStock'] or 0)
        qty = len(pp)
        comprar, unit = mejor_compra(qty, s)
        assert stock >= comprar, (mpn, 'stock insuficiente')
        sub = round(unit * comprar, 2)
        total += sub
        filas.append(dict(Referencias=', '.join(sorted((p['ref'] for p in pp), key=lambda r: (r[0], int(''.join(c for c in r if c.isdigit()) or 0)))),
                          Valor=' / '.join(sorted({p['valor'] for p in pp})), MPN=mpn, Fabricante=s['Manufacturer'], Codigo=s['MouserPartNumber'], Cantidad=qty,
                          Comprar=comprar, Stock=stock, Unitario_CRC=unit, Subtotal_CRC=sub, Huella=' / '.join(sorted({p['fp'] for p in pp})),
                          URL=s['ProductDetailUrl'], Consulta_UTC=s['timestamp_utc']))
    filas.sort(key=lambda r: -r['Subtotal_CRC'])
    locales = []
    usd = 0.0
    for L in D.LOCALES:
        sub = round(L['usd'] * L['cant'], 2)
        usd += sub
        locales.append(dict(L, subtotal=sub))
    usd = round(usd, 2)
    usd_iva = round(usd * (1 + IVA), 2)
    stock_min = min(filas, key=lambda r: r['Stock'])
    # Hora de Costa Rica: la marca de la API está en UTC
    consultado = (datetime.fromisoformat(max(r['Consulta_UTC'] for r in filas)) - timedelta(hours=6)).strftime('%Y-%m-%d')

    campos = ['Proveedor', 'Referencias', 'Valor', 'MPN', 'Fabricante', 'Código del proveedor', 'Necesarias', 'Comprar', 'Existencias', 'Unitario', 'Subtotal', 'Moneda', 'Enlace', 'Nota']
    with (ROOT / 'bom/SequentialLiquidControl_bom.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for r in filas:
            w.writerow({'Proveedor': 'Mouser', 'Referencias': r['Referencias'], 'Valor': r['Valor'], 'MPN': r['MPN'], 'Fabricante': r['Fabricante'],
                        'Código del proveedor': r['Codigo'], 'Necesarias': r['Cantidad'], 'Comprar': r['Comprar'], 'Existencias': r['Stock'],
                        'Unitario': f"{r['Unitario_CRC']:.2f}", 'Subtotal': f"{r['Subtotal_CRC']:.2f}", 'Moneda': 'CRC', 'Enlace': r['URL'], 'Nota': ''})
        w.writerow({'Proveedor': 'TOTAL Mouser (una placa, sin envío ni impuestos)', 'Subtotal': f'{total:.2f}', 'Moneda': 'CRC'})
        for L in locales:
            w.writerow({'Proveedor': 'CRCibernética', 'Referencias': L['uso'], 'Valor': L['nombre'], 'MPN': L['nombre'], 'Fabricante': '',
                        'Código del proveedor': L['sku'], 'Necesarias': L['cant'], 'Comprar': L['cant'], 'Existencias': L['stock'],
                        'Unitario': f"{L['usd']:.2f}", 'Subtotal': f"{L['subtotal']:.2f}", 'Moneda': 'USD', 'Enlace': L['url'], 'Nota': L['nota'] + '. Precio sin IVA'})
        w.writerow({'Proveedor': 'TOTAL CRCibernética (sin IVA ni envío)', 'Subtotal': f'{usd:.2f}', 'Moneda': 'USD'})
        w.writerow({'Proveedor': 'TOTAL CRCibernética (con 13 % de IVA, sin envío)', 'Subtotal': f'{usd_iva:.2f}', 'Moneda': 'USD'})
    resumen = dict(placas=1, moneda='CRC', total_crc=round(total, 2), mpn=len(filas), unidades=sum(r['Comprar'] for r in filas),
                   stock_minimo=dict(mpn=stock_min['MPN'], stock=stock_min['Stock']), total_usd_sin_iva=usd, total_usd_con_iva=usd_iva, filas=filas, locales=locales)
    (ROOT / 'build').mkdir(exist_ok=True)
    (ROOT / 'build/resumen_bom.json').write_text(json.dumps(resumen, ensure_ascii=False, indent=2) + '\n')

    def crc(v):
        return f'{v:,.2f}'.replace(',', ' ').replace('.', ',')

    tabla = '\n'.join(f"| {r['Referencias']} | [{r['MPN']}]({r['URL']}) | {r['Cantidad']} | {r['Comprar']} | {r['Stock']} | {crc(r['Unitario_CRC'])} | {crc(r['Subtotal_CRC'])} |" for r in filas)
    tabla_l = '\n'.join(f"| {L['uso']} | [{L['nombre']}]({L['url']}) `{L['sku']}` | {L['cant']} | {L['stock']} | {L['usd']:.2f} | {L['subtotal']:.2f} |" for L in locales)
    (ROOT / 'bom/COMPRAS.md').write_text(f'''# Compras para una placa — revisión {D.REVISION}

Precios y existencias consultados el {consultado}; cambian, así que conviene revisarlos antes de comprar.
No se ha hecho ningún pedido. La PCB y el envío no están incluidos.

| Proveedor | Qué se compra | Total |
|---|---|---:|
| Mouser Costa Rica | Componentes de la PCB: {len(filas)} referencias | **₡{crc(total)}** sin envío ni impuestos |
| CRCibernética | Batería, adaptador, display, OLED, motor, bombas y sensores | **US$ {usd:.2f}** sin IVA · **US$ {usd_iva:.2f}** con 13 % de IVA |

## CRCibernética (Costa Rica)

Precios en dólares sin IVA, según la página de cada producto.

| Uso | Producto | Cant. | Existencias | Unit. USD | Subtotal USD |
|---|---|---:|---:|---:|---:|
{tabla_l}

La batería se carga con un cable USB C, que no viene incluido.

## Mouser (componentes de la PCB)

Ordenado de mayor a menor costo. *Comprar* es la cantidad que da el menor total: en algunas líneas diez unidades
salen más baratas que las necesarias, por el escalón de precio. El menor stock es {stock_min['MPN']}, con {stock_min['Stock']} unidades.

| Referencias | MPN / enlace | Necesarias | Comprar | Stock | Unit. CRC | Subtotal CRC |
|---|---|---:|---:|---:|---:|---:|
{tabla}

## Notas de compra

- Borneras TB0011-350-02GR: paso de 3,50 mm, tornillo M2, cable 24–18 AWG. Dos bloques a 7 mm encajan entre sí.
- MCP1702-5002E/TO: TO-92 con patas a 1,27 mm; abrirlas a 2,54 mm antes de soldar. 1 = GND, 2 = entrada, 3 = salida.
- FG18X5R1E475KRT06: **confirmar la separación de patas al comprar.** No se pudo leer su hoja de datos; la huella asume 5 mm por el sufijo T06, igual que el FG24X7R1H105KRT06 de MUX7.
- RN1, RN2, RN3 y RN4 tienen elementos de más: esas redes son más baratas o tienen más stock que una del tamaño justo.
- CD74HCT4051E: en Mouser no se vende `SN74HC4051N`. Esta versión HCT cuesta lo mismo que la CD74HC4051E, tiene el mismo pinout y sus selectores aceptan los 3,3 V de la ESP32.
- La ESP32 DevKit V1 de 30 pines no está incluida. CRCibernética vende la [DEV-CB0204](https://crcibernetica.com/esp32-wifi-and-bluetooth-dev-board/) ($14,95), pero no publica cuántos pines tiene ni la separación entre filas: hay que confirmarlo antes de comprarla.
- Zócalos SSK02-FPH-254-A15: se suelda uno en la columna de J11 que corresponda a la separación de la ESP32, 25,4 o 22,86 mm, y el otro en J12.
- Para unir el OLED con J13 hacen falta cuatro cables hembra-hembra, que no están en la lista.
- CD4511BE: deja el display en blanco con los códigos de 10 a 15.
- Sensores: CRCibernética indica que el contacto soporta 500 mA y 100 V; aquí solo conmuta unos 0,5 mA.
- La página de CRCibernética no publica cuántos motores, baterías y adaptadores quedan, solo que hay existencias.
- Los zócalos DIP son opcionales y no están cotizados.
''', encoding='utf8')
    print(f"BOM: {len(filas)} MPN, {resumen['unidades']} piezas, ₡{total:,.2f}; CRCibernética US$ {usd:.2f} sin IVA; menor stock {stock_min['MPN']} = {stock_min['Stock']}")


if __name__ == '__main__':
    main()
