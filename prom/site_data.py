"""Читання товарів із sapsan.net.ua (спільне з update.py у корені, окремою копією)."""
import gzip, json, re, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

SITE = 'https://sapsan.net.ua/product/'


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


