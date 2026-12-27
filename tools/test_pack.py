#!/usr/bin/env python3
"""Проверка build_pack.py на пробных строках: отбор, поля, порядок и чтение файла."""
import json, os, struct, tempfile, zlib
import build_pack as b

H = ['code', 'product_name', 'countries_tags', 'ingredients_text', 'brands', 'allergens', 'traces_tags', 'energy-kcal_100g']
R = [
    ['4000000000013', 'Keks', 'en:germany', 'Weizenmehl, Zucker', 'A', 'en:gluten', 'en:nuts,en:milk', '480'],
    ['0000040000017', 'Saft', 'en:germany,en:croatia', '', '', '', '', '45'],
    ['4000000000020', '', 'en:germany', 'Wasser', '', '', '', ''],          # без названия
    ['4000000000037', 'Leer', 'en:germany', '', '', '', '', ''],            # нечего показать
    ['abc', 'Bad', 'en:germany', 'Salz', '', '', '', ''],                   # не штрихкод
    ['4000000000044', 'Autre', 'en:france', 'Sel', '', '', '', ''],         # другая страна
]


def read(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'ORPK' and struct.unpack('>i', d[4:8])[0] == 1
    n = struct.unpack('>i', d[8:12])[0]
    meta = json.loads(d[12:12 + n])
    at = 12 + n
    blocks = struct.unpack('>i', d[at:at + 4])[0]
    at += 4
    start = at + 20 * blocks
    items = {}
    for i in range(blocks):
        first, off, size = struct.unpack('>qqi', d[at + 20 * i:at + 20 * i + 20])
        lines = zlib.decompress(d[start + off:start + off + size]).decode('utf-8').splitlines()
        assert int(lines[0].split('\t')[0]) == first
        for line in lines:
            code, js = line.split('\t', 1)
            items[int(code)] = json.loads(js)
    return meta, items, blocks


with tempfile.TemporaryDirectory() as t:
    b.main([t, 'de=en:germany', 'hr=en:croatia'], ['\t'.join(H)] + ['\t'.join(r) for r in R])
    meta, items, _ = read(os.path.join(t, 'de.orpk'))
    assert meta['count'] == 2 and list(items) == [40000017, 4000000000013]
    index = json.load(open(os.path.join(t, 'index.json'), encoding='utf-8'))
    assert index['format'] == 1 and sorted(index['packs']) == ['de', 'hr']
    assert meta['built'].startswith(meta['date'] + 'T')
    assert index['packs']['de'] == {'date': meta['date'], 'built': meta['built'], 'count': 2, 'size': os.path.getsize(os.path.join(t, 'de.orpk')),
                                  'with_text': sum('ingredients_text' in p for p in items.values())}
    k = items[4000000000013]
    assert k['allergens_tags'] == ['en:gluten'] and k['traces_tags'] == ['en:nuts', 'en:milk']
    assert k['nutriments'] == {'energy-kcal_100g': 480.0} and k['ingredients_text'] == 'Weizenmehl, Zucker'
    assert read(os.path.join(t, 'hr.orpk'))[0]['count'] == 1
    long = 'water, ' * 700 + 'milk'   # длиннее 4000 знаков: конец состава не теряется
    assert b.record({'product_name': 'L', 'ingredients_text': long})['ingredients_text'] == long
    huge = b.record({'product_name': 'H', 'ingredients_text': 'x' * 30000, 'allergens': 'en:milk'})
    assert 'ingredients_text' not in huge and huge['allergens_tags'] == ['en:milk']
    assert b.record({'product_name': 'H', 'ingredients_text': 'x' * 30000}) is None
    many = {4000000000000 + i: json.dumps({'product_name': 'x' * 200}) for i in range(2000)}
    p = os.path.join(t, 'big.orpk')
    b.write(p, {}, many)
    meta, items, blocks = read(p)
    assert meta['count'] == len(items) == 2000 and blocks > 1
e = b.record({'product_name': 'E', 'ingredients_text': 'x', 'nutriscore_grade': 'D', 'nova_group': '4.0', 'salt_100g': '0.0047',
              'additives_tags': 'en:e330,en:e150d,fr:x', 'ingredients_analysis_tags': 'en:palm-oil,en:maybe-vegan,en:vegetarian',
              'labels_tags': 'en:organic,en:fair-trade', 'categories_tags': 'en:plant-based-foods,en:beverages'})
assert e['nutriscore_grade'] == 'd' and e['nova_group'] == 4 and e['nutriments'] == {'salt_100g': 0.005}
assert e['additives_tags'] == ['en:e330', 'en:e150d'] and e['ingredients_analysis_tags'] == ['en:vegetarian', 'en:palm-oil']
assert e['labels_tags'] == ['en:organic'] and e['categories_tags'] == ['en:beverages']
none = b.record({'product_name': 'N', 'ingredients_text': 'x', 'nutriscore_grade': 'unknown', 'nova_group': '', 'labels_tags': 'en:x'})
assert set(none) == {'product_name', 'ingredients_text'}
ent = b.record({'product_name': 'M&amp;M', 'ingredients_text': '&quot;Sucre&amp;quot; &#39;sel&#39;'})
assert ent['product_name'] == 'M&M' and ent['ingredients_text'] == '"Sucre" \'sel\''
print('PASS: pack builder')
