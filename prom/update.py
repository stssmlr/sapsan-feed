"""Файл товарів DeerHunter для Prom.ua (YML). Моделі, описи й фото з models.json,
ціни та наявність розмірів щоразу зі сторінок sapsan.net.ua. Розміри, що знову з'явились
на сайті, додаються самі. Якщо дані із сайту неповні, файл не змінюється."""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.dirname(HERE))
from site_data import product, sold_in_1c

OUT = 'docs/prom.xml'
RAW = 'https://raw.githubusercontent.com/stssmlr/sapsan-feed/'
MIN_FOUND = 0.85
MIN_AVAILABLE = 0.60


def esc(s):
    return escape(str(s), {'"': '&quot;', "'": '&apos;'})


def code(c):
    return re.sub(r'\s', '', str(c or ''))


def size(z):
    z = re.sub(r'\s+', ' ', z.replace('М', 'M').replace('Х', 'X').replace('cm', 'см')).strip()
    return 'Універсальний' if z.lower() == 'one size' else z


def site(p):
    """{код: (розмір, ціна, кількість)}, стара ціна"""
    if not p:
        return {}, 0
    price = float(p.get('price') or 0)
    if p.get('sizes'):
        rows = [(s.get('vendor_code'), size(s['name']), s.get('price'), s.get('count'), s.get('in_stock')) for s in p['sizes']]
    else:
        rows = [(p.get('vendor_code'), 'Універсальний', price,
                 sum(s.get('count') or 0 for s in p.get('stocks') or []), p.get('in_stock'))]
    return ({code(c): (z, float(pr or price), max(0, int(q or 0)) if ok else 0) for c, z, pr, q, ok in rows if code(c)},
            float(p.get('old_price') or 0))


def previous():
    """Розміри з попереднього файлу: проданий розмір лишається у файлі як «немає в наявності»."""
    try:
        with urllib.request.urlopen(RAW + 'prom/prom.xml', timeout=60) as r:
            xml = r.read().decode()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}
        raise
    old = {}
    for c, g, z in re.findall(r'<offer id="(\w+)"[^>]*group_id="(\d+)".*?<param name="Розмір">([^<]*)<', xml, re.S):
        old.setdefault(g, []).append((z, c))
    return old


def old_cards(cards, live, wrong, n):
    """Картки, створені вручну до цього файлу. Prom упізнає їх за id. Фото, опис, категорію й українську
    назву не передаємо, тоді Prom лишає свої. Ключові слова й характеристики передавати треба всі: відсутні він стирає."""
    offers = []
    for m, (rows, _) in zip(cards, live):
        fallback = next((p for _, p, _ in rows.values() if p > 0), 0) or m['price']
        for k, (c, z, i) in enumerate(m['sizes']):
            _, price, qty = rows.get(c, (z, 0, 0))
            if c in wrong and qty == wrong[c]:
                qty = 0
            n['all'] += 1
            n['found'] += c in rows
            n['available'] += qty > 0
            params = m['params'] + ([[m['size_param'], z]] if m['size_param'] else [])
            group = f' group_id="{m["sizes"][0][0]}"' if len(m['sizes']) > 1 else ''
            offers.append(
                f'<offer id="{i}" available="{"true" if qty > 0 else ""}" selling_type="r"{group}>'
                f'<price>{price or fallback:g}</price><currencyId>UAH</currencyId>'
                + ('<vendor>Deerhunter</vendor>' if m['vendor'] else '') + f'<vendorCode>{c}</vendorCode>'
                + (f'<country>{esc(m["country"])}</country>' if m['country'] else '')
                + f'<quantity_in_stock>{qty}</quantity_in_stock><name>{esc(m["name"] + (" " + z if k and z else ""))}</name>'
                f'<keywords>{esc(m["kwru"])}</keywords>' + (f'<keywords_ua>{esc(m["kw"])}</keywords_ua>' if m['kw'] else '')
                + ''.join(f'<param name="{esc(a)}">{esc(b)}</param>' for a, b in params) + '</offer>')
    return offers


def main():
    models = json.load(open('prom/models.json', encoding='utf-8'))
    cards = json.load(open('prom/old_cards.json', encoding='utf-8'))
    with ThreadPoolExecutor(4) as pool:
        live = list(pool.map(lambda m: site(product(m['id'])), models + cards))
    wrong, old_file = sold_in_1c(), previous()
    groups, offers, n = {}, [], {'all': 0, 'found': 0, 'available': 0}
    for m, (rows, old) in zip(models, live):
        g = groups.setdefault(m['group'], 101 + len(groups))
        sizes = [tuple(s) for s in m['sizes']]
        seen, names = {c for _, c in sizes}, {z for z, _ in sizes}
        for z, c in old_file.get(m['id'], []) + [(z, c) for c, (z, _, q) in rows.items() if q > 0 and q != wrong.get(c)]:
            if c not in seen and z not in names:
                sizes.append((z, c)); seen.add(c); names.add(z)
        fallback = next((p for _, p, _ in rows.values() if p > 0), 0)
        for z, c in sizes:
            _, price, qty = rows.get(c, (z, 0, 0))
            if c in wrong and qty == wrong[c]:
                qty = 0
            n['all'] += 1
            n['found'] += c in rows
            price = price or fallback or m['price']
            ok = qty > 0
            n['available'] += ok
            offers.append(
                f'<offer id="{c}" available="{"true" if ok else ""}" selling_type="r" group_id="{m["id"]}">'
                f'<url>https://sapsan.net.ua/product/{m["id"]}</url><price>{price:g}</price>'
                + (f'<oldprice>{old:g}</oldprice>' if ok and old > price else '')
                + f'<currencyId>UAH</currencyId><categoryId>{g}</categoryId><portal_category_id>{m["portal"]}</portal_category_id>'
                + ''.join(f'<picture>{RAW}prom-img/{i}</picture>' for i in m['images'])
                + f'<vendor>Deerhunter</vendor><vendorCode>{c}</vendorCode><country>{esc(m["country"])}</country>'
                f'<quantity_in_stock>{qty}</quantity_in_stock><name>{esc(m["name"])}</name><name_ua>{esc(m["name"])}</name_ua>'
                f'<description><![CDATA[<p>{esc(m["desc"])}</p>]]></description><description_ua><![CDATA[<p>{esc(m["desc"])}</p>]]></description_ua>'
                f'<keywords>{esc(m["kwru"])}</keywords><keywords_ua>{esc(m["kw"])}</keywords_ua>'
                f'<param name="Розмір">{esc(z)}</param>'
                + ''.join(f'<param name="{esc(k)}">{esc(v)}</param>' for k, v in m['params']) + '</offer>')
    offers += old_cards(cards, live[len(models):], wrong, n)  # лише в кінці файлу: previous() читає його по порядку
    print(f'Моделей {len(models) + len(cards)}, розмірів {n["all"]}, знайдено {n["found"]}, у наявності {n["available"]}')
    if n['found'] < n['all'] * MIN_FOUND or n['available'] < n['all'] * MIN_AVAILABLE:
        sys.exit('Забагато товарів зникло, схоже на збій. Файл не змінено.')
    now = datetime.now(ZoneInfo('Europe/Kyiv')).strftime('%Y-%m-%d %H:%M')
    cats = '<category id="100">DeerHunter</category>' + ''.join(
        f'<category id="{i}" parentId="100">{esc(k)} DeerHunter</category>' for k, i in groups.items())
    os.makedirs('docs', exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE yml_catalog SYSTEM "shops.dtd">\n<yml_catalog date="{now}"><shop>'
                '<name>SAPSAN</name><company>SAPSAN</company><url>https://sapsan.net.ua</url>'
                '<currencies><currency id="UAH" rate="1"/></currencies>'
                f'<categories>{cats}</categories>\n<offers>\n' + '\n'.join(offers) + '\n</offers></shop></yml_catalog>\n')


main()
