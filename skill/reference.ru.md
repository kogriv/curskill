# Отказы, sqlite, калибровка

Английский — источник правды: [reference.md](reference.md).

Читать при сбое. Координаты — снимок скрипта, не второй источник правды:
менять в `cursor-stand.sh`, не «подкрутить xdotool в чате».

## Три механизма

| | мозг | тулы | как плодить |
|---|---|---|---|
| Cloud Agents | облако | чужая VM | API / MCP `cursor-cloud` |
| CLI `agent` | терминал | этот хост | `agent`, `store.db` |
| Agents Window + RC | облако | private worker этой машины | glass / этот стенд |

`/rename` CLI ≠ Rename сайдбара glass. CLI history ≠ resume в glass.

## sqlite

Профиль стенда: `$CURSOR_STAND_PROFILE/User/globalStorage/state.vscdb`
(дефолт `$XDG_DATA_HOME/cursor-stand` или `~/.local/share/cursor-stand`).
`glass_agents.py` читает `CURSOR_STAND_PROFILE`.

```bash
scripts/glass.sh selected          # selectedAgent, lastRealAgent
scripts/glass.sh resolve --id bc-…
scripts/glass.sh show bc-…         # class + поля пикера
scripts/glass.sh created-since <epoch_ms>
scripts/glass.sh handoff-ok /ABS/WS [since_ms [uuid]]   # с uuid — эта сессия; без него новейшая с since
scripts/glass.sh newest /ABS/WS [since_ms]      # только class=local-rc
scripts/glass.sh mine "$(hostname)"  # id name ws kind working; local-rc + local
scripts/glass.sh busy "$(hostname)"  # работающие; + локальный selected без записи
scripts/glass.sh convert-ok UUID /ABS/WS  # 0 local-rc папки; 2 ещё environment
scripts/glass.sh overlay-scan SHOT   # expensive-dismiss / move-working (код 0/3/1)
```

Ключи: `cloudAgentRepository.agents*`, `cursor/glass.selectedAgent`,
`cursorAuth/cachedEmail`. Писать в vscdb руками нельзя.

`glass_agents.py classify`: `local-rc` | `environment` | `private-incomplete`
| `other`.

| class | как узнаём |
|---|---|
| `environment` | `workspaceRootPath=/workspace`, либо `cloudTargetKey` начинается с `logicalEnvironment:` и `privateWorkerType` не `my_machine` |
| `local-rc` | `usePrivateWorker`, непустой `privateWorkerDisplayName` и настоящий `workspaceRootPath`. Ключ `logicalEnvironment` всё равно local-rc, когда `privateWorkerType` равен `my_machine` и путь — каталог на диске (замер 01.12.2026: воркер этой машины забрал сессию) |
| `private-incomplete` | `usePrivateWorker`, но нет имени воркера или пути |
| `other` | остальное (Cloud без private worker) |

Поля для разбора (команда `show`): `bcId`, `name`, `class`,
`workspaceRootPath`, `localFsPath` (из `privateWorkspaceIdentifier.uri.fsPath`),
`privateWorkerDisplayName`, `cloudTargetKey`, `usePrivateWorker`,
`hasStartedVm`, `environmentPublicId`, `repoUrl`.

`localFsPath` на диске при `workspaceRootPath=/workspace` — это
Environment, привязанная к GitHub-репо на этой машине, **не** local-rc.
`newest` такие сессии не возвращает. `handoff-ok` с uuid проверяет эту
сессию. Без uuid смотрит новейшую с `since_ms` любого class и отказывает,
если это не local-rc запрошенной папки.

Успех новой сессии: `handoff-ok` код 0, не `usePrivateWorker` в одиночку.

## Worker not ready

Текст: `Selected private worker is not available` + Request ID.
Эта фраза — не диалог Worker Disconnected. У диалога заголовок Worker
сразу перед Disconnected, и он останавливает ожидание. Фраза — нет.

Перед кликом convert кладёт сборку CLI в кэш профиля через прокси стенда.
Fetch расширения этот прокси не берёт. 01.12.2026 без кэша тост висел всё
ожидание, и воркер новой папки не регистрировался.

Ждать процесс из профиля стенда с `--worker-dir` = папка handoff.
Не ждать worker из `~/.config/Cursor` (это стол / эта RC-сессия оркестратора).

```bash
scripts/wait-worker.sh /ABS/PROJECT
scripts/stand.sh composer-send --id bc-… --dry-run   # где поле ввода, ничего не жмёт
scripts/stand.sh composer-send --id bc-…             # resend в эту вкладку
```

`composer-send` ищет поле ввода по снимку: новый чат — над кнопкой «Plan New Idea»,
переписка — над футером `/path @ <hostname>`. Вид не узнан — не кликает. С `--id`
отказывает, если открыта другая вкладка (иначе текст уходит в чужую сессию).

Успех команды — более поздний `lastMessageActivityAtMs` этого id. Уже
стоявший `status` 1 этим успехом не является. Нет `--id` и нет
`--current` — выход 2 до клика. Защита archive и занятый
`privateWorkerId` отказывают до Search Agents. После попытки окно
возвращается на прежнюю вкладку, если не передан `--stay`. Текст ответа
читает отдельная команда: `scripts/glass.sh reply --id` печатает
последний кусок `assistant:` из индекса, а если тела нет — выходит 3.
`scripts/stand.sh send-reply --id` отправляет и ждёт реплику под этим
текстом на открытой вкладке. Считаются два одинаковых чтения. Прежний
кусок не печатается. Ожидание — `CURSOR_STAND_REPLY_WAIT_SEC` (по
умолчанию 180); потолок даёт код 4.
03.12.2026 `composer-send` в `rp99` сдвинул штамп через 37 с после
старта, а команда вернулась через 59 с: после штампа она открывает
прежнюю вкладку. `send-reply` в тот же день занял 62,9 с. Это отправка
и чтение экрана. Другая вкладка может вызвать тот же `stand.sh` по
полному пути. В папке `rp99` ссылки скилла не было, слэш-команды там
нет. Цель со `status` 1 получает отказ, пока ход не кончится. Обратное
сообщение записалось здесь в 15:59 (+07), через 2 мин 4 с после штампа
в `rp99`. [BL-098](docs/backlog/README.md).
Замер токенов того же дня — байты UTF-8 / 4, кэш промпта не вычитался.
Счёта в профиле нет: у локальных реплик `tokenCount` нулевой. Свежий
вызов несёт `description` и тело английского `SKILL.md`, вместе 8 749.
Один `handoff` — 9 575: команда и создаёт вкладку, и проводит remote
control. `rename` с нуля — 9 091. Цикл из пяти вызовов (опись,
`handoff`, `rename`, проверка) — 57 144. Один `composer-send` — 9 823.
Тот же `handoff` из трёх вызовов в конце этого длинного чата переслал
на вход около 7,2 миллиона вместе с историей.
[AUDIT-005](docs/audits/AUDIT-005-2026-12-03.md),
[BL-099](docs/backlog/README.md).
Имя вкладки адресом не является: у `rp99` на 03.12.2026
было три строки одной папки, живая одна.
[AUDIT-004](docs/audits/AUDIT-004-2026-12-03.md).

Не New Chat, не второй `handoff` параллельно, не печатать `--api-key`.

Первый convert на Home/No Repo — отдельный отказ (worker not ready и
Request ID). Папка обязательна.

## IBus и палитра

`xdotool type` молчит из-за IBus. Везде `clip_paste`: clipboard **этого**
`$DISP` + ctrl+v, и только если `xclip -o` вернул тот же текст.

Search Agents (Ctrl+Alt+P): id вставляется только после проверки, что палитра
открыта (`palette-open`, до 3 попыток), — 07.10.2026 непроверенная вставка
уронила bc-id в поле ввода открытой сессии.
OCR рвёт короткое имя, кириллица каша. `palette-ok`
должен найти имя **или** bc-id / 12+ символов uuid без дефисов. Не нашёл —
Escape.

## Ловушка Environment и конвертация RC (снято 07.10.2026 на 3.23)

Три жеста, замер на Cursor 3.23. Handoff на пакете 3.30.14 снова дошёл до `local-rc` 26.11.2026. Один из жестов — RC:

| жест | что получается |
|---|---|
| Return в поиске папки, пока виден Recents | Environment, `/workspace` |
| слэш `/remote-control` | Environment даже при чипе This Computer (`bc-…`) |
| чип «Run on» → Self-Hosted Worker | выбирает Worker в *новом* чате, кнопка Set up Environment |
| футер This Computer → Continue on → строка This Computer с этой папкой | **local-rc** (`bc-…`). Слово Worker в подписи футера — не эта строка (01.12.2026, клик 896,1025) |

01.12.2026 меню Continue on показало `This Computer ~/projects/replan` и `Cloud kogriv/replan`. Скрипт кликнул Worker в подписи футера, и экран ушёл в Setting up environment, затем Worker Disconnected. Эти две надписи останавливают ожидание сразу. Retry и Set up Environment не нажимаются. Строка This Computer с другим клоном тоже не нажимается. Путь, которого нет на диске, этим клоном не считается: convert просит это окно снять его (`cursor --remove`) и открывает меню ещё раз. Живое окно может записать этот путь обратно, поэтому handoff сначала выбирает This Computer (Self-Hosted Worker) в Run on и не жмёт Set up Environment. [GAP-005](docs/gaps/GAP-005-continue-on-worker-caption.md). [GAP-006](docs/gaps/GAP-006-continue-on-deleted-checkout.md).

Промежуточный environment, пока `convert-ok` ещё ждёт, — не отказ.
Ожидание до 90 с: `class=local-rc` плюс папка плюс воркер. 25.11.2026,
k-99, `/data/pro/mqlab` (`cloudTargetKey=gitRepo:github.com/kogriv/mqlab`)
была `environment` с `workspaceRootPath=/workspace` на 10, 20, 30, 40 и
50-й секундах и `local-rc` на `/data/pro/mqlab` на 60-й
(`bc-0686f1ab`). В тот же день `/tmp/curskill-e2e-20261125` без
GitHub-remote стала `local-rc` на 8-й секунде. Судить по строке после
возврата команды. Если на 90-й секунде всё ещё environment — это отказ.

Не делать: rename сессии Environment в запрошенное имя; слэш; Include Changes;
считать успехом запись с `workspaceRootPath=/workspace`. Строка Run on «This Computer (Self-Hosted Worker)» при чипе-каталоге — выбор воркера этой машины: клик по This Computer, не по слову Worker и не по Set up Environment.

Локальный черновик сайдбара (нет `bc-`): если **не** работает — ПКМ →
**Discard**. Работающий локальный uuid (13.10: handoff упал на convert, агент
шёл 50 мин) — **не** Discard/Archive: `mine`/`busy` печатают `kind=local`;
дождаться конца хода → `convert --id`. Не Archive All Below.
`archive --id` только для записей `cloudAgentRepository`.

## Оверлеи, ломающие якоря (13.10.2026)

| UI | симптом | действие скрипта |
|---|---|---|
| Toast «Agent starting expensive processes» (правый низ, крестик ~1882,970) | `doctor`/handoff: нет `env-this-computer`; `composer-send`: «не узнал экран» | `overlay-scan` → клик крестика; **не** Manage Processes / Don't show again |
| «Move agent while it's working?» Cancel / Stop and Move | handoff ждал Exclude 90 с, «не стал local-rc»; агент продолжал локально | Cancel или Escape, **отказ**; **никогда** Stop and Move |

`stand_dismiss_overlays` вызывается перед якорями в handoff, convert,
composer-send (и тем самым в doctor dry-run). Снимки замера:
`var/shots/handoff-fail-convert-211747.png`, `20261013T2225*.png`.

Первый ход не закончен, пока на снимке «Planning next moves», даже если
футер и поле follow-up уже есть (25.11.2026,
`move-working-cancel-155123.png`). Handoff продолжает ждать.

## Якоря UI (glass 1920×1080 @ 0,0; список слов калиброван на 3.23.23, handoff проверен на пакете 3.30.14 26.11.2026)

Таблица в `glass_agents.py` (`ANCHORS`). `anchor SHOT имя` → `x y` или код 1.
Зона — где искать, не точка клика.

| имя | токены | зона (x0,y0,x1,y1) |
|---|---|---|
| `new-chat` | New, Chat | 0,0,260,130 |
| `folder-chip` | main (клик левее). Если main нет — имя папки слева от This Computer в чипе нового чата | 700,450,1100,520 |
| `folder-search` | repos | 740,490,1100,545 |
| `folder-result` | видимая строка результата под чипом. Нет строки — нет клика | только если нет Recents |
| `env-this-computer` | This, Computer | 880,450,1200,530 |
| `env-self-hosted` | Worker (чип — стоп) | 880,450,1300,530 |
| `composer-pos` | футер или follow-up, если это переписка; Idea только в новом чате | по снимку |
| `footer-this-computer` | This, Computer | 400,1035,1100,1080 |
| `send-follow-up` | follow | 400,990,1100,1045 |
| `convert-self-hosted` | Worker (меню Continue on) | 500,990,1300,1065 |
| `exclude-changes` | Exclude, Changes | 850,540,1100,650 |
| `move-working` | Move, working | 650,450,1250,700 |
| `move-cancel` | Cancel | 900,550,1200,680 |
| `expensive-processes` | expensive, processes | 1450,920,1920,1080 |
| `customize` | Customize | 0,140,260,220 |
| `customize-mcps` | MCPs (запас McpPs) | 850,210,1200,290 |
| `customize-search` | Search | 700,170,1100,230 |
| `mcp-done` | Done (или синяя кнопка) | 1000,640,1250,740 |

Крестик toast: `find_expensive_dismiss` (OCR `x` у 1840–1915,945–995 или
fallback 1882,970). `convert` / handoff после первого READY зовут
`glass_convert_to_rc` (общий код). Локальный uuid до convert часто **нет** в
Search Agents — `convert --id` работает, если вкладка уже открыта (сразу после
`handoff --no-convert`); иначе отказ с подсказкой, не New agent.

MCP: `mcp list|find|enable|disable|add` → Customize → MCPs → Configure →
тоггл источника (зелёный = on). OCR имён короткие (`mt5`↔`mts`, `n8n`↔`nan`
или `gn` из-за иконки); повторный OCR вырезки имени, затем сверка с
mcp.json. Подстрока короче 3 символов именем не считается: «-» и «e»
раньше совпадали с любым известным сервером. Статус строки — `enabled`,
`disabled` или `error` (Needs Attention, «Error Show Output»).
`mcp-toggle` по пикселям дорожки. Не путать с Cloud Agents MCP dashboard.
Поиск Customize (`customize-search`) не кликать — ломает вкладки панели.

## Settings → Agents (22.11.2026, Cursor 3.30.14)

`settings agents` — только чтение. Клик ищет надпись и отказывается, если
точка ближе 42 px к Unregister, Log Out, Docs, Build, Manage или если
строка Agents — это Cloud Agents.

| шаг | что ищем | куда не кликать |
|---|---|---|
| `file` | File в строке меню | |
| `settings-item` | Settings, и рядом Exit | меню проекта (Log Out / Manage Environment) |
| `agents-nav` | Agents или «gents», если иконка съела букву | Cloud Agents, карточка Build on App |
| `back` | Back | поиск Settings |

Тумблер: зелёная дорожка x≈1386–1417 = on, серая ≈213,213,213 = off.
Выпадающий список читается вырезкой справа от подписи, не абзацем под ней.
Низ страницы — «Allowlist Options» или «always-allowed», не слово
Allowlists в абзаце Run Mode. На 22.11 ниже ещё Legacy Terminal Tool.

**UI ≠ lease RC.** `mcp find` / «N tools
enabled» — только Customize. Агент local-rc видит MCP, когда private worker
положил канон в
`$PROFILE/…/cursor-agent-worker/worker-data/<id>/projects/<slug>/mcps/<NAME>/`
(`SERVER_METADATA.json` + `tools/`). Воркер пишет этот канон из
`~/.cursor/mcp.json` в момент старта. Проектный `.cursor/mcp.json` остаётся
у окна Agents. Уже запущенный воркер пользовательский файл не перечитывает,
новая вкладка той же папки второй воркер не поднимает. Проверка —
`mcp ready NAME --id`. Команда отказывается, если имени нет в
пользовательском файле или в кэше этой папки, и затем спрашивает открытую
вкладку. Считается токен `probe-ok-` или ответ `MCP-SEEN`. `MCP-MISSING`
внутри пузыря просьбы не считается. Дубли кэша `project-0-<NAME>`,
`user-<NAME>` — побочный эффект смены идентификатора источника; после
`ready` канон `<NAME>` оставить, дубли можно снести. Ручная подкладка
tool-файлов в кэш — не делать (stale lease). Успех для пользователя
«сессия увидела MCP» = ответ агента или токен инструмента, не строка в
`mcp list`.

Rename/archive: X=120, Y=яркая полоса сайдбара; Y<130 = New Chat, отказ.
Если `shot` после шага — не тот UI: стоп, не крутить числа с голоса.

`up` без пути проекта. Если IDE — палитра «Open Agents Window» (скрипт).
IME в `up`: `GTK_IM_MODULE=xim`, `XMODIFIERS=""`.

dbus: не экспортировать мёртвый адрес из `state.env` (`dbus_addr_alive`).
Не писать `DBUS_SESSION_BUS_ADDRESS=...` словом перед бинарём (bash ищет
файл). `--password-store=basic` (gnome-keyring на стенде ломал логин).

## Тема, плейсхолдеры, правая панель (10.10.2026)

- **Тема меняется по времени суток.** В профиле стенда
  `window.autoDetectColorScheme: true`, поэтому днём glass светлый, ночью тёмный.
  Всё, что смотрит на яркость, обязано работать в обе стороны: выделенная строка
  сайдбара в тёмной теме светлее фона, в светлой — темнее (`sidebar_selected_y`
  берёт отклонение от базового фона). Якоря OCR от темы не зависят.
- **Надписи плывут без смены версии пакета.** 3.23.23 тот же, а плейсхолдер
  пикера папки стал «Search repos, cloud environments…», модель в чипе — другой.
  Серый плейсхолдер tesseract читает нестабильно («repos,» → «re» + «5,»;
  «environments.» / «environment:»). У якоря может быть запасной набор слов —
  ключ `alt` в `ANCHORS`; сравнение — подстрока от 3 символов.
- **Правая панель** сдвигает чат влево и ломает зоны якорей. `close_right_panel`
  находит её границу на снимке и закрывает переключателем в правом верхнем углу.
- **Выделенным может быть локальный черновик** без записи в профиле (после
  `archive` или Discard остаётся пустой New Chat) — `selected` вернёт uuid,
  которого нет в списке агентов; это не ошибка.
- **Ключ воркера.** `workers` патчит установленные `cursor-agent`, чтобы
  `--api-key` уходил в `CURSOR_API_KEY`; в `ps` ключа больше нет. Проверять
  счётчиком по `/proc/PID/cmdline`, значение не печатать.

## Обновление до 3.30

- **Палитра Search Agents → «Search chats…»** (вкладки All/Chats/Files). Ctrl+Alt+P
  тот же; `palette-open` узнаёт оба вида. Поиск по bc-id работает.
- **Правая панель Changes открывается после выбора папки-репо**, не сразу после
  New Chat. `handoff` закрывает её второй раз перед проверкой чипа среды.
- **Новый Cursor тянет новый agent CLI** (`Downloading Cursor Agent <ver>`), таймаут
  загрузки в расширении 120 с. На канале LTE (~170 МБ при ~1 МБ/с) он не успевает:
  `Activation failed: AbortError`, воркеры не поднимаются, `ensure` крутит
  перезапуски Cursor. Лечение: версию из лога расширения
  (`logs/*/window*/exthost/anysphere.cursor-agent-worker/`) скачать руками без
  таймаута — `https://downloads.cursor.com/lab/<ver>/linux/x64/agent-cli-package.tar.gz` —
  и распаковать `--strip-components=1` в
  `$PROFILE/User/globalStorage/anysphere.cursor-agent-worker/agent-cli/.local/share/cursor-agent/versions/<ver>/`
  (через `.tmp-…` и `mv`). Затем `stand.sh workers`: он сначала патчит launcher
  (ключ вне argv), потом открывает вкладки. Таймер на время ручной работы — `stop`, не `disable`.

## park / ensure

`park` убивает PID, у которых cmdline содержит профиль стенда + worker
start оттуда. Оркестратор с worker-dir в `~/.config/Cursor` не цель, но
копия infra-worker **стенда** на том же сокете — цель: park оборвёт её
тулы (замер park→up). Не park себя без просьбы.

`ensure`: если экран/Cursor не целые — `up`; потом `workers` (открыть
вкладку каждой папки `@ hostname`). Если воркеры мертвы при живом Cursor —
перезапуск GUI не чаще раза в 30 мин (`var/last-restart`), без `hold`, и только
если нет работающего агента (`glass.sh busy`): перезапуск обрывает его ход.
`ensure` читает `busy` ещё раз по новому снимку сразу перед сигналом.
Поднятый воркер возобновляет агента с незавершённым ходом (07.10.2026 так ожил
«Greeting conversation») — после `workers` проверь `busy`.

## Секреты

В cmdline worker есть `--api-key`. В ответах, git, скилле, снимках
чата — вырезать. Патч лаунчера переносит флаг в `CURSOR_API_KEY` и
убирает его из argv. Если `CURSOR_API_KEY` уже задан другим значением,
лаунчер выходит и ни одно значение не печатает. Уже запущенный воркер
хранит старый argv, пока Cursor не стартует его снова. Снимки сайдбара
содержат имена сессий; в репо не класть (`$PROFILE/var/shots/`). Креды
логина glass не в git. Лог `xdg-open` пишет факт вызова, не URL. Chrome
логина DevTools не открывает.

## Прокси

`CURSOR_STAND_PROXY` пустой — `up` прокси не требует, и `cursor-proxy`
стартует Cursor без `--proxy-server`. Если задан и хост localhost, `up`
проверяет, что порт слушает. Разбор — разбор URL: `user:pass@127.0.0.1`
остаётся localhost. Doctor печатает порт, не URL. Когда прокси задан,
URL остаётся в argv Cursor: иначе процесс его не получит. Это остаточный
риск, и в stdout его нет. Число порта — в `config/hosts/<host>.env`, не
в скрипте. Чужой порт не подставлять без `ss`.

`archive` отказывается до клика, если пусты и `ARCHIVE_PROTECTED_IDS`, и
`ARCHIVE_PROTECTED_NAMES`. Сессия со `status=1` отказывается раньше. VNC
остаётся на localhost. Пароль — файл `$PROFILE/var/vnc.pass`, права
`0600`, создаётся, когда `up` поднимает x11vnc. Пароль не печатается и в
git не кладётся. Уже слушающий x11vnc не трогается, пока порт занят.

## Снимок и база

Клик по-прежнему берётся со снимка. Факт, который уже есть в базе
профиля стенда, не отказывается из-за обрезанного OCR. Опись BL-070:

| ворота | зачем снимок | что уже есть в базе |
|---|---|---|
| строка сайдбара перед rename | выделенная строка — та сессия, чьё имя меняют | selected совпал с bc-id; текущее имя даёт `resolve` |
| строка сайдбара перед archive | выделенная строка — та сессия, которую архивируют | selected, имя, `status` (идущий ход отказывается до клика) |
| палитра Search Agents | перед Return палитра показывает эту сессию | вставленный bc-id. Сама палитра строкой базы не является, поэтому подтверждение остаётся на снимке |
| чип папки слева от This Computer | в какой чип кликать | нет. База не знает, где чип нарисован |
| Planning next moves | ход не кончился, convert ждёт | нет. `status` уже может быть 1, пока надпись на экране. Ждут слова |
| поле composer-send | куда кликать ввод | bc-id цели и её папка. Координаты поля есть только на снимке |
| тумблер источника MCP | включён ли этот сервер | определение сервера есть в `mcp.json`. Положение тумблера открытого окна — на снимке |
| страница Settings → Agents | значения тумблеров и списков | отдельного поля базы эти значения не читают. Команда печатает снимок и не кликает |

`f33f2fd` уже принимает обрезанный хвост слова в строке сайдбара, если от слова осталось не меньше половины. Замена остальных ворот в эту опись не входит.

## Поля доктора

Каждый прогон `scripts/doctor.sh` печатает: хост и пользователя; найденный скрипт и обязательные команды; скрипт экрана и `CURSOR_STAND_X`; бинарники; есть ли окно Cursor Agents на дисплее стенда (только поиск, окно не двигается); логин профиля словом `да` или `нет`, без адреса; строки `doctor_anchor_lines` (версия пакета, `ui-checked`, `CURSOR_STAND_UI_CALIBRATED`); занят ли стенд; прокси номером порта или «не задан», без URL; число воркеров, поднятых из профиля стенда, без командной строки; мышь стола координатой или `unavailable`.

Код 0 — кликать можно. Код не 0, когда в последней строке handoff есть `ЗАБЛОКИРОВАН` или нет обязательной части. Занятый стенд не получает `handoff --dry-run`. Расхождение калибровки (мажор.минор) и пакета — строка предупреждения, не координата из чата.

## куда смотреть

Успешный handoff печатает один блок: bc-id, `https://cursor.com/agents/<bc-id>`, класс `local-rc`, папка, воркер, запрошенное имя если оно было, экран стенда, `vnc localhost` и `CURSOR_STAND_VNC`, мышь стола до и после, и что чужие вкладки не переименовывались. Пароля VNC, URL прокси и адреса почты в блоке нет. x11vnc остаётся на localhost.

`scripts/glass.sh inventory` печатает неархивные строки: id, имя, папка, класс (`local-rc`, `environment`, `private-incomplete`, `other`), ход, воркер. Выделенный uuid без строки `cloudAgentRepository` — `local-draft`. `discard --id` только для такого черновика. Строку, которую видит `resolve`, архивируют или конвертируют, не Discard. Discard отказывается, когда на экране слово Stop, когда id или имя в списке защиты, и когда в меню сайдбара нет пункта Discard. Соседнюю точку он не кликает и Archive All Below не вызывает.

`mcp ready NAME --id` проверяет открытую вкладку `local-rc`. Сервер должен быть в пользовательском `~/.cursor/mcp.json`, а кэш воркера этой папки уже должен его содержать. Панель MCPs не должна говорить disabled. Во вкладку уходит одно сообщение композера. Одного файла папки мало: команда отказывается до этого сообщения. Тумблеры Settings → Agents не кликаются.

<a id="skill-visibility"></a>

## Когда нет /curskill

Замер 01.12.2026 на k-99. Здесь два поведения Cursor сразу. `install/update.sh` обновляет домашнюю ссылку и ссылку Claude. Уже открытый чат Remote Control хранит список, который был у него на старте.

**Открытый чат хранит свой список.** Cursor фиксирует `<available_skills>` в момент старта чата, чтобы промпт по ходу не менялся. Новый чат получает новый список. Перечитать список внутри текущего чата — улучшение без срока. Сотрудник Cursor, 08.07.2026, 17:10 (+07): [новый скилл не появляется в уже открытом чате](https://forum.cursor.com/t/newly-added-agent-skills-do-not-appear-in-existing-chats-no-in-chat-skill-reload/165124). То же, 22.08.2026, 13:04 (+07): [скилл, добавленный во время чата, недоступен до нового чата](https://forum.cursor.com/t/skills-added-during-a-chat-are-unavailable-until-a-new-chat-is-created/169102). Во втором треде сотрудник пишет, что меню `/` должно показать новый скилл за несколько секунд и в старом чате. Меню, в котором пункта нет совсем, — отдельный баг меню, его ведут в первом треде.

**Self-hosted воркер на папке и личные скиллы.** В режиме Use as Mode на self-hosted воркере, открытом на папке, Cursor брал скиллы из репозитория этой папки. Личные `~/.cursor/skills` и скиллы плагинов оставались в стороне. Сотрудник назвал это нештатным 10.10.2026, 08:27 (+07), и написал, что команда это ведёт: [Use as mode issue](https://forum.cursor.com/t/use-as-mode-issue/174227). Продолжение 22.11.2026, 05:06 (+07): исправление входит в Cursor 3.32, синхронизированные личные скиллы и скиллы плагинов можно закрепить так же, как скиллы репозитория. Скилл, который есть только в папке воркера, без коммита и без синхронизации, применяется к одному сообщению и режимом не остаётся. Замечание этого скилла от 07.10.2026, что воркер Remote Control не видит `~/.cursor/skills`, того же класса. Публичного номера GitHub-ишью не нашлось; запись — эти треды.

**Эта машина, тот же день.** Сессия `infra-cur-k99`, `bc-53d4c849-97e7-4278-9179-b4ef8726d7d5`, папка `/data/infra`, воркер `--worker-dir /data/infra` (`cursor-agent-worker-620f5729cc`). `~/.cursor/skills/curskill` уже указывал на `/data/pro/curskill/skill`. В открытом чате команды `/curskill` не было. В папке лежал старый каталог `.cursor/skills/cursor-stand` (имя скилла `cursor-stand`, с 07.10.2026). В 10:19 (+07) туда добавили симлинк `.cursor/skills/curskill` → `/data/pro/curskill/skill`; `git status` в `/data/infra` показал его незаписанным. В 10:31 (+07) у того же чата команды по-прежнему не было. Команду из этой ссылки папки показывает новый чат в `/data/infra`. Cursor стенда не перезапускали.
