# GAP-006. Continue on держит удалённый клон

Статус: закрыт [BL-085](../backlog/README.md).

## Факты

01.12.2026, k-99, Cursor 3.30.14. Клон `/home/k/projects/replan` удалён.
Остался `/data/pro/replan` (`adaa631`, `main` совпадает с `origin/main`).
Воркер `/data/pro/replan @ k-99` запущен.

Handoff `-w /data/pro/replan` в 12:03, 12:05, 12:07 и 12:10 (+07). Чип
нового чата был `/data/pro/replan`, READY ушёл. Меню Continue on каждый
раз: This Computer `~/projects/replan`, Cloud `kogriv/replan`. Скрипт
строку не нажал: путь не равен запрошенной папке. Слово Worker в подписи
футера не нажималось.

Запись `workspaceMetadata.entries` на диске к 12:05 уже без
`/home/k/projects/replan`. Окно Agents к этому моменту работало с 26.11
и меню строило из своего кэша, поэтому снимок в 12:10 всё ещё показывал
удалённый путь. `cursor --user-data-dir <профиль стенда> --remove
/home/k/projects/replan` в 12:27 (+07) вернулся 0 и второй процесс Cursor
не открыл. В 13:30 (+07) правка той же записи в sqlite проживала
меньше минуты: живой процесс записал путь удалённого клона обратно.
Правая панель Changes сдвигает меню влево (This около x=418), и порог
x>500 эту строку не видел.

## Как закрыто

Handoff больше не зависит от снятия этой строки. После чипа-каталога
он открывает Run on и кликает слова This Computer в строке «This
Computer (Self-Hosted Worker)». Слово Worker и пилю Set up Environment
не нажимаются. «Setting up environment» — ожидание. Запись с
`logicalEnvironment` считается local-rc, когда `privateWorkerType` равен
`my_machine` и путь — каталог на диске.

01.12.2026, 13:45 (+07), k-99. `scripts/stand.sh handoff -w
/data/pro/replan -n rp99` вернул 0. Сессия
`bc-06cd5a92-588f-43a1-a658-58be98727e23`, class `local-rc`,
`workspaceRootPath=/data/pro/replan`, воркер `/data/pro/replan @ k-99`,
имя `rp99`. Воркер этой папки забрал ход.

## Не это

Клик по живому другому клону по-прежнему запрещён (BL-084). Cloud не
нажимается. Retry и Set up Environment не нажимаются.
