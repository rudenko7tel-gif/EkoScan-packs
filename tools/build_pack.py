#!/usr/bin/env python3
"""Готовит офлайн-наборы товаров по странам из CSV-выгрузки Open Food Facts (лицензия ODbL).

  gzip -dc en.openfoodfacts.org.products.csv.gz | python3 build_pack.py <папка> de=en:germany hr=en:croatia

Файл набора (читает приложение, без сторонних библиотек):
  'ORPK', int32 версия=1, int32 длина, JSON-заголовок,
  int32 число блоков, на блок: int64 первый штрихкод, int64 смещение от начала данных, int32 длина,
  блоки: zlib от строк «штрихкод<TAB>JSON товара\\n», по возрастанию штрихкода.
Ключи JSON — те же, что в ответе базы по штрихкоду. Числа — big-endian.
"""
import csv, datetime, html, json, os, re, struct, sys, zlib

MAGIC, VERSION, BLOCK = b'ORPK', 1, 64 * 1024
MAX_TEXT, MAX_INGREDIENTS = 4000, 20000
TEXT = ('product_name', 'generic_name', 'brands', 'quantity', 'ingredients_text', 'nutrition_data_per')
NUMBERS = ('energy-kcal_100g', 'energy-kj_100g', 'energy_100g', 'sugars_100g', 'fat_100g',
           'saturated-fat_100g', 'carbohydrates_100g', 'proteins_100g', 'salt_100g', 'fiber_100g')
# из списков берётся только то, что приложение показывает
ANALYSIS = ('en:vegan', 'en:vegetarian', 'en:non-vegan', 'en:non-vegetarian', 'en:palm-oil', 'en:palm-oil-free')
ORGANIC = ('en:organic', 'en:eu-organic')
DRINKS = ('en:beverages',)
ADDITIVE = re.compile(r'en:e\d{3,4}[a-z]{0,3}$')
EXTRA = ('nutriscore_grade', 'nova_group', 'additives_tags', 'ingredients_analysis_tags', 'labels_tags', 'categories_tags')


def code_of(s):
    s = (s or '').strip()
    if not (s.isascii() and s.isdigit() and 8 <= len(s) <= 14):
        return 0
    return int(s)


def tags(row, *names):
    for n in names:
        v = (row.get(n) or '').strip()
        if v:
            return [t.strip() for t in v.split(',') if ':' in t]
    return []


def listed(row, name, keep):
    have = {t.strip() for t in (row.get(name) or '').split(',')}
    return [t for t in keep if t in have]


def extra(row):
    """Оценки, добавки и отметки — только известные значения."""
    p = {}
    score = (row.get('nutriscore_grade') or '').strip().lower()
    if score in ('a', 'b', 'c', 'd', 'e'):
        p['nutriscore_grade'] = score
    try:
        nova = int(float(row.get('nova_group') or ''))
    except (ValueError, OverflowError):
        nova = 0
    if 1 <= nova <= 4:
        p['nova_group'] = nova
    add = [t.strip() for t in (row.get('additives_tags') or '').split(',') if ADDITIVE.match(t.strip())]
    if add:
        p['additives_tags'] = add[:30]
    for name, keep in (('ingredients_analysis_tags', ANALYSIS), ('labels_tags', ORGANIC), ('categories_tags', DRINKS)):
        v = listed(row, name, keep)
        if v:
            p[name] = v
    return p


def record(row):
    """Товар в виде ответа базы или None, если показать без интернета нечего."""
    p = {}
    for k in TEXT:
        v = ' '.join(html.unescape(html.unescape(row.get(k) or '')).split())
        if k == 'ingredients_text':
            if len(v) > MAX_INGREDIENTS:   # обрезанный состав выглядел бы полным и терял аллергены: лучше без состава
                v = ''
        else:
            v = v[:MAX_TEXT]
        if v:
            p[k] = v
    n = {}
    for k in NUMBERS:
        try:
            x = float(row.get(k) or '')
        except ValueError:
            continue
        if 0 <= x < 100000:
            n[k] = round(x, 3 if k == 'salt_100g' else 2)
    a, t = tags(row, 'allergens_tags', 'allergens'), tags(row, 'traces_tags', 'traces')
    if not (p.get('product_name') or p.get('generic_name')):
        return None
    if not (p.get('ingredients_text') or n or a or t):
        return None
    if n:
        p['nutriments'] = n
    if a:
        p['allergens_tags'] = a
    if t:
        p['traces_tags'] = t
    p.update(extra(row))
    return p


def write(path, meta, items):
    index, blocks, buf, first, off = [], [], [], None, 0

    def flush():
        nonlocal buf, first, off
        if not buf:
            return
        z = zlib.compress(b''.join(buf), 9)
        index.append((first, off, len(z)))
        blocks.append(z)
        off += len(z)
        buf, first = [], None

    size = 0
    for code in sorted(items):
        line = ('%d\t%s\n' % (code, items[code])).encode('utf-8')
        if first is None:
            first, size = code, 0
        buf.append(line)
        size += len(line)
        if size >= BLOCK:
            flush()
    flush()
    head = json.dumps(dict(meta, count=len(items)), ensure_ascii=False).encode('utf-8')
    with open(path, 'wb') as f:
        f.write(MAGIC + struct.pack('>ii', VERSION, len(head)) + head + struct.pack('>i', len(index)))
        for e in index:
            f.write(struct.pack('>qqi', *e))
        for z in blocks:
            f.write(z)
    return os.path.getsize(path)


def main(argv, lines):
    out, wanted = argv[0], dict(a.split('=', 1) for a in argv[1:])
    csv.field_size_limit(1 << 30)
    rd = csv.reader(lines, delimiter='\t', quoting=csv.QUOTE_NONE)
    header = next(rd)
    for need in ('code', 'product_name', 'countries_tags', 'ingredients_text'):
        if need not in header:
            sys.exit('нет столбца ' + need)
    used = TEXT + NUMBERS + EXTRA + ('allergens', 'allergens_tags', 'traces', 'traces_tags', 'code', 'countries_tags')
    print('нет столбцов:', [k for k in used if k not in header])
    packs = {c: {} for c in wanted}
    seen = {c: {'всего': 0, 'с составом': 0, 'с калориями': 0, 'с аллергенами или следами': 0} for c in wanted}
    ci = header.index('countries_tags')
    for cells in rd:
        if len(cells) <= ci:
            continue
        countries = set(cells[ci].split(','))
        here = [c for c, tag in wanted.items() if tag in countries]
        if not here:
            continue
        row = dict(zip(header, cells))
        code, p = code_of(row.get('code')), record(row)
        for c in here:
            seen[c]['всего'] += 1
            if not code or p is None:
                continue
            packs[c][code] = json.dumps(p, ensure_ascii=False, separators=(',', ':'))
            seen[c]['с составом'] += 'ingredients_text' in p
            seen[c]['с калориями'] += any(k.startswith('energy') for k in p.get('nutriments', {}))
            seen[c]['с аллергенами или следами'] += 'allergens_tags' in p or 'traces_tags' in p
    os.makedirs(out, exist_ok=True)
    built = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    today = built[:10]
    index = {}
    for c in wanted:
        meta = {'country': c, 'date': today, 'built': built, 'source': 'Open Food Facts', 'license': 'ODbL 1.0'}
        size = write(os.path.join(out, c + '.orpk'), meta, packs[c])
        with_text = sum('"ingredients_text":' in v for v in packs[c].values())  # приложение говорит об этом до скачивания
        index[c] = {'date': today, 'built': built, 'count': len(packs[c]), 'size': size, 'with_text': with_text}
        print(c, 'в наборе %d, файл %.1f МБ;' % (len(packs[c]), size / 1e6), seen[c])
        for code in sorted(packs[c])[len(packs[c]) // 2:][:2]:
            print('  пример', code, packs[c][code][:400])

    # по этому списку приложение видит, есть ли обновление (не скачивая сами наборы)
    with open(os.path.join(out, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump({'format': VERSION, 'packs': index}, f, sort_keys=True)


if __name__ == '__main__':
    sys.stdin.reconfigure(encoding='utf-8', errors='replace', newline='\n')
    main(sys.argv[1:], sys.stdin)
