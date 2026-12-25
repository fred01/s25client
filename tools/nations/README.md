# Как добавить новую нацию

Пошаговая инструкция по опыту добавления славян (`Slavs`). Все скрипты лежат здесь и не зависят от нации:
то, что относится к конкретной нации, хранится в `tools/nations/<нация>/`.

## 0. Что нужно

- Python 3 с `pillow`, `numpy`, `scipy`; Blender 4 (проверено на 4.0.2, хватает CPU).
- Codex CLI, вошедший через подписку ChatGPT: картинки рисует встроенный `image_gen`, API-ключ не нужен.
- `lstpacker` из `external/libsiedler2`, сборка с `-DRTTR_BUILD_LIBSIEDLER2_EXAMPLES=ON`.
  Рядом с местом запуска должен лежать `pal5.act`; в конце программа ждёт Enter.
- Оригинальные данные S2 для референсов. Распакованные оригиналы и референс-листы **не коммитить**.

## 1. Номера, которые нация занимает

| Что | Славяне | Следующая нация |
|---|---|---|
| индекс в `enum Nation` (`nation_index`) | 5 | 6 |
| `jobs.bob`, id профессий: `93 + (индекс - 4) * 6` (5 рангов + разведчик) | 99..104 | 105..110 |
| `jobs.bob`, картинки (`first_overlay_id`), 288 штук | 3000..3287 | 3300 |
| `rom_bobs`, бой 320 + попадания 10 (`first_fight_id`) | 2140..2469 | 2470 |
| `charburner.lst`: `индекс * 8 + 1..8` | 41..48 | 49..56 |

Имена архивов — первые три буквы названия строчными: `sla_z.lst`, `wsla_z.lst` (зима), `sla_icon.lst`.
Три буквы не должны совпадать с другой нацией.

## 2. Описание нации

Скопировать `slavs/nation.json` и `slavs/soldiers.json`, поменять:

- `name`, `nation_index`, `first_fight_id`, `first_overlay_id`;
- `style` — общее описание архитектуры, оно попадает в каждый запрос;
- `sheets` — 5 листов по 8 построек; порядок построек не менять, тексты переписать;
- `purple` — постройки, где лиловый цвет настоящий (виноград), там не убирается отсвет фона;
- `placement`, `mill_hub` — сначала удалить, вернуть по результатам шага 5;
- `soldiers.json` — вид пяти рангов и разведчика.

### Место для окон

В этих постройках игра рисует работника **внутри проёма**. Проём должен быть чёрным, пустым и примерно
такого размера (в пикселях игры). Больше — выглядит дырой, меньше — анимация перекроет раму:

| Постройка | Анимация | Проём |
|---|---|---|
| Mint | 13x13 | окно |
| Winery, Tannery, Slaughterhouse | 11x12 | небольшое окно, ~0.8 ширины двери |
| Temple | 11x14 | небольшое окно |
| LeatherWorks | 9x15 | проём до земли |
| Metalworks | 12x19 | проём до земли |
| Sawmill | 14x17 | проём до земли |
| Armory | 20x18 | широкая арка |
| Ironsmelter | 13x21 | устье печи |
| шахты | 7x13 | открытый вход без двери |

Well: колодец без ведра и верёвки, шахта чёрная; ворот, ведро и рабочий справа — из анимации.
Bakery, Brewery, Mill: рабочий стоит снаружи, перед стеной нужно пустое место.
Catapult: круглая площадка без катапульты. DonkeyBreeder и PigFarm: пустой двор.

## 3. Рисование построек

```sh
python3 make_refs.py <нация> <refs> <charburner> <ROM_Z> <ROM_Z аддонов>...   # распакованные архивы
python3 gen_sheets.py <нация> <refs>                      # все листы и варианты
python3 gen_sheets.py <нация> <refs> --fix s5 "Winery: ..."  # правка листа, варианты пересоздаются
```

Листы (`<нация>/sheets/`, ~40 МБ) не хранятся в git, см. `.gitignore`. Без них постройки нельзя поправить, не рисуя
заново, поэтому держать копию отдельно.

Для каждого листа создаются варианты `winter`, `skeleton` (стройка), `door` (дверь голубым — по ней
считается порог) и `window` (проём жёлтым — по нему считается место анимации). Одна картинка ~1 минута.
Каждый лист обязательно посмотреть глазами: одна дверь справа, постройка целиком в своей ячейке, нет
чужих деталей. В правке писать «keep everything else exactly unchanged» и называть ячейку по ряду и номеру.
Размеры лучше задавать относительно двери; первая попытка обычно промахивается, поэтому сверяться с шагом 5.

## 4. Солдаты

```sh
blender -b --factory-startup -P render_soldiers.py -- <нация> <renders>   # 608 кадров, ~1 минута
```

Одежда цвета игрока рисуется маской. Фигуры полные, поэтому в `HAS_COMPLETE_SOLDIER_SPRITES`
(`NationConsts.h`) для нации нужно `true`: иначе игра нарисует под солдатом общее тело рабочего.

## 5. Сборка архивов

```sh
python3 build_nation.py <нация> <renders> <work> <lstpacker> <распакованный bab_z>
```

Пишет `data/RTTR/assets/nations/<Name>/`, а в `<work>`:

- `consts.txt` — готовые строки `DOOR_CONSTS`, `BUILDING_SIGN_CONSTS` и смещения рабочих в проёмах;
- `preview_grid.png` — постройки с сеткой 20 px, отсюда снимаются остальные координаты.

В выводе строка `opening of ...: ШxВ, animation ШxВ` показывает, подходит ли окно. У лесопилки в размер
анимации входят летящие опилки: к смещению по x прибавить около 4.
После любой правки листов заново перенести `consts.txt` в код.

## 6. Код

**Осторожно:** `EnumArray` без значения для новой нации компилируется молча и даёт нули.
Часть таблиц проверяет тест `NationTablesAreComplete`, смещения рабочих — только глаза.

В `libs/s25main`:

- `gameTypes/Nation.h` — enum и `maxEnumValue`;
- `gameData/NationConsts.h` — `NationNames`, `NATION_RTTR_TO_S2`, `HAS_COMPLETE_SOLDIER_SPRITES`;
- `gameData/DoorConsts.h`, `gameData/BuildingConsts.h` — строки из `consts.txt`;
- `gameData/BuildingConsts.cpp` — дым из труб, знак «без доспехов»;
- `gameData/MilitaryConsts.h` — `NUM_TROOPS`, `NUM_GOLDS`, `NUM_ARMOR`, флаги гарнизона, штаба и границы;
- `gameData/MilitaryConsts.cpp` — `makeConsecutiveFightAnimations(first_fight_id)` и `HIT_SOLDIERS`;
- `gameData/ShieldConsts.h`, `gameData/ShipNames.h` (55 имён);
- `buildings/nobUsual.cpp` — ослики и свиньи; `buildings/nobHarborBuilding.cpp` — 5 таблиц и ветка огня;
- `figures/`: Armorer (ещё `switch` со щитом), Baker (3 таблицы), Brewer, Butcher, Carpenter,
  Donkeybreeder (2), Ironfounder, LeatherWorker, Metalworker, Miller (2), Miner, Minter, Pigbreeder (2),
  Tanner, TempleServant, Vintner, Wellguy (3);
- `lua/LuaPlayerBase.cpp` — `NAT_...`; `desktops/dskGameLobby.cpp` — порядок в лобби.

Ещё: `doc/lua/functions.md`, `tests/s25Main/simple/testGameData.cpp`, перевод названия в подмодуле
`external/languages`. Поселенец идёт от флага по диагонали, поэтому порог двери обязан быть в точке (d, d).

## 7. Проверка

1. Собрать с ассертами (`-DRTTR_ENABLE_ASSERTS=ON`) и прогнать тесты.
2. `ai-battle --map ... --ai aijh --ai aijh --wares alot --settings <ini с аддонами> --maxGF 90000
   --replay a.rpl` — партия двух ИИ с новой нацией (нация задаётся в `HeadlessGame.cpp`, временно поменять).
   Включить аддоны вина, кожи и углежога, иначе их построек не будет.
3. Открыть реплей в `s25client --map a.rpl`, `J` — перемотка, `D` — убрать туман. Посмотреть каждую постройку
   за работой, стройку, бой, зимнюю карту. Гавань ИИ строит не всегда, проверить отдельно.
4. Выбрать нацию в лобби.
