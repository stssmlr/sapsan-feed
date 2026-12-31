"""Оновлює docs/deerhunter.xml: ціни й наявність беруться з відкритих сторінок sapsan.net.ua,
решта (назви, фото, описи, характеристики) з template.xml. Якщо дані із сайту неповні,
файл не змінюється, щоб товари випадково не зникли з продажу."""
import gzip, json, os, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

SITE = 'https://sapsan.net.ua/product/'
OUT = 'docs/deerhunter.xml'
MIN_FOUND = 0.85      # менше знайдених розмірів = збій, файл не чіпаємо
MIN_AVAILABLE = 0.60  # різке падіння наявності = теж схоже на збій


def product(model):
    """Дані моделі зі сторінки товару, або None, якщо сторінки вже немає."""
    url = SITE + model
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'sapsan-feed/1.0', 'Accept-Encoding': 'gzip'})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    raw = gzip.decompress(raw)
            html = raw.decode('utf-8', 'replace')
            m = re.search(r'GNS\.product\s*=\s*', html)
            return json.JSONDecoder().raw_decode(html, m.end())[0]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except Exception as e:
            err = e
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'{url}: {err}')


def site_stock(models):
    stock = {}
    with ThreadPoolExecutor(4) as pool:
        for p in pool.map(product, models):
            if not p:
                continue
            old = float(p.get('old_price') or 0)
            if p.get('sizes'):
                rows = [(s.get('vendor_code'), s.get('price'), s.get('count'), s.get('in_stock')) for s in p['sizes']]
            else:
                rows = [(p.get('vendor_code'), p.get('price'),
                         sum(s.get('count') or 0 for s in p.get('stocks') or []), p.get('in_stock'))]
            for code, price, count, in_stock in rows:
                code = re.sub(r'\s', '', str(code or ''))
                if code:
                    stock[code] = (float(price or p.get('price') or 0), old, max(0, int(count or 0)) if in_stock else 0)
    return stock


def sold_in_1c():
    """sold_out.txt: код і кількість, яку сайт показує помилково. Діє, доки сайт не оновить це число."""
    rows = [l.split('#')[0].split() for l in open('sold_out.txt', encoding='utf-8')]
    return {r[0]: int(r[1]) for r in rows if len(r) == 2}


def main():
    tpl = open('template.xml', encoding='utf-8').read()
    models = list(dict.fromkeys(re.findall(r'<url>[^<]*/product/(\w+)</url>', tpl)))
    stock = site_stock(models)
    for code, wrong in sold_in_1c().items():
        if code in stock and stock[code][2] == wrong:
            stock[code] = stock[code][:2] + (0,)
    n = {'all': 0, 'found': 0, 'available': 0}
    missing = []

    def offer(m):
        body, code = m.group(0), m.group(1)
        n['all'] += 1
        price, old, qty = stock.get(code, (0, 0, 0))
        if code in stock:
            n['found'] += 1
        else:
            missing.append(code)
        ok = qty > 0 and price > 0
        n['available'] += ok
        body = re.sub(r'available="\w+"', f'available="{"true" if ok else "false"}"', body, count=1)
        body = re.sub(r'<stock_quantity>\d+<', f'<stock_quantity>{qty if ok else 0}<', body, count=1)
        if price > 0:
            tags = f'<price>{price:g}</price>' + (f'<price_old>{old:g}</price_old>' if old > price else '')
            body = re.sub(r'<price>[^<]*</price>(<price_old>[^<]*</price_old>)?', tags, body, count=1)
        return body

    xml = re.sub(r'<offer id="(\w+)".*?</offer>', offer, tpl, flags=re.S)
    print(f'Моделей {len(models)}, розмірів у файлі {n["all"]}, '
          f'знайдено {n["found"]}, у наявності {n["available"]}, немає на сайті: {missing}')
    if n['found'] < n['all'] * MIN_FOUND or n['available'] < n['all'] * MIN_AVAILABLE:
        sys.exit('Забагато товарів зникло, схоже на збій. Файл не змінено.')
    now = datetime.now(ZoneInfo('Europe/Kyiv')).strftime('%Y-%m-%d %H:%M')
    xml = re.sub(r'<yml_catalog date="[^"]*"', f'<yml_catalog date="{now}"', xml, count=1)
    os.makedirs('docs', exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(xml)


main()
