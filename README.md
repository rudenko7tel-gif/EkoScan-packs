# EkoScan-packs

Наборы товаров по странам для приложения **EkoScan ORO** (поиск по штрихкоду без интернета).
Country product sets for the **EkoScan ORO** app (offline barcode lookup).

Файлы лежат в разделе [Releases](../../releases/latest): `de.orpk` (Германия), `at.orpk` (Австрия), `ch.orpk` (Швейцария), `fr.orpk` (Франция), `it.orpk` (Италия),
`es.orpk` (Испания), `pl.orpk` (Польша), `ua.orpk` (Украина), `ru.orpk` (Россия), `hr.orpk` (Хорватия), `tr.orpk` (Турция),
`gb.orpk` (Великобритания),
`pt.orpk` (Португалия), `br.orpk` (Бразилия), `jp.orpk` (Япония), `id.orpk` (Индонезия), `kr.orpk` (Южная Корея),
`tw.orpk` (Тайвань), `cn.orpk` (Китай).

## Источник и лицензия / Source and licence

Данные: [Open Food Facts](https://world.openfoodfacts.org) и его участники. База распространяется по лицензии
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/), отдельные записи — по
[Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). Наборы здесь — производная база
и распространяются по той же ODbL 1.0.

Data: [Open Food Facts](https://world.openfoodfacts.org) contributors, ODbL 1.0 (database) and DbCL 1.0 (contents).
The sets published here are a derived database and are available under the same ODbL 1.0.

Что изменено: отобраны товары одной страны, оставлены штрихкод, название, марка, количество, состав, аллергены,
следы, значения пищевой ценности, Nutri-Score, NOVA, добавки и отметки (веган, пальмовое масло, био). Формат описан в `tools/build_pack.py`.

Данные вносят добровольцы: они могут быть неполными или ошибочными. Проверяйте упаковку, особенно при аллергии.
The data is crowd-sourced and may be incomplete or wrong. Always check the package, especially if you have allergies.

## Обновление наборов

Сами пересобираются 1-го числа каждого месяца. Вручную: Actions → «Собрать и опубликовать наборы» → Run workflow.
Приложение узнаёт о новой версии по `index.json` из последнего выпуска.

Установленные приложения читают формат 1: новый формат публикуется только под новыми именами файлов.
