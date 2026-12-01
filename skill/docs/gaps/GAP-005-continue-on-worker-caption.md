# GAP-005. Клик Worker в подписи футера уводит конвертацию в среду

Статус: закрыт [BL-084](../backlog/README.md).

## Факты

01.12.2026, k-99, Cursor 3.30.14. Handoff `-w /data/pro/replan -n rp99`.
Папка в чипе нового чата была `/data/pro/replan`, первое сообщение READY
ушло, футер открылся.

Снимок `h-continue-on-104644.png`, 10:46 (+07). Меню Continue on:

- This Computer, под ней `~/projects/replan` (это `/home/k/projects/replan`, другой клон, коммит `86d4c944`);
- Cloud `kogriv/replan`.

Отдельной строки Self-Hosted Worker в меню нет. Слово Worker стоит в подписи футера «This Computer (Self-Hosted Worker)», OCR-центр (896, 1025). Якорь `convert-self-hosted` кликал туда.

Дальше по снимкам: `h-exclude-104648.png` — футер стал «Self-Hosted Worker»; `h-wait-10-104700.png` — «Setting up environment» и кнопка Set up Environment; `h-wait-20-104713.png` и `handoff-fail-convert-104843.png` — «Worker Disconnected», кнопка Retry. Воркера `--worker-dir /data/pro/replan` не появилось.

90 секунд sqlite: `bc-6095228a-5ccf-4461-a741-f27012557ac6`, класс `environment`, `workspaceRootPath=/workspace`, `cloudTargetKey=gitRepo:github.com/kogriv/replan`, `privateWorkerDisplayName` пустой. Имя `rp99` не ставилось. Повтор тех же кликов по этой строке не делался.

## Догадка

Клик по подписи футера переключил цель с этого компьютера на пул, который Cursor считает офлайн, и параллельно стартовал подготовку среды репозитория. Это не «меню не открылось».

## Не это

Промах по чипу папки этим прогоном не подтверждён: чип нового чата показывал `/data/pro/replan`. Слэш `/remote-control` скрипт не нажимал.

## Итог

01.12.2026, 11:43 (+07). Новый чат, не повтор по `bc-6095228a`. Клик (665, 1025) — слова This Computer в единственной строке меню, не Worker. Через 9 с `bc-d338f7ce-2aac-4df1-9a39-cc6be336b554`: класс `local-rc`, папка `/tmp/curskill-bl084-20261201`, воркер `/tmp/curskill-bl084-20261201 @ k-99`. Имя `bl084` записано в 11:46 (+07).

Тост «Selected private worker is not available. It may have disconnected.» — не диалог Worker Disconnected. Между worker и disconnected в тосте ещё несколько слов, кнопки Retry нет. Ожидание из-за этой фразы не обрывается.

Пока сборки CLI не было в кэше профиля, расширение качало её своим fetch. Этот fetch не берёт прокси стенда, имя скачивания упиралось в локальную заглушку, воркер новой папки не регистрировался, тост висел все 90 с. Convert перед кликом кладёт сборку из публичного install-скрипта в `versions/<build>/cursor-agent` через прокси. После этого тот же клик дошёл до local-rc.
