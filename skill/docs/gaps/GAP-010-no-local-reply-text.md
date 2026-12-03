# GAP-010. В профиле нет текста ответа local-rc

Статус: закрыт [BL-090](../backlog/README.md),
[BL-091](../backlog/README.md).

## Факты

03.12.2026, 13:12 (+07), база `/data/cursor-stand/User/globalStorage/state.vscdb`,
только чтение. Коммит кода `6d779d7`.

Строка `bc-2a154065-8d7c-4ca6-a739-c44c0bcc7156` есть в
`cloudAgentRepository`. У неё есть `status`, `updatedAt`,
`lastMessageActivityAtMs`, `lastReadAtMs`, `isUnread`,
`hasPendingInteraction`. Текста реплики среди полей нет.

`cursorDiskKV`: ноль ключей, в которых есть `2a154065`.
`remoteAgentHeaders`: ноль строк. `composerData` и `bubbleId` есть у
локальных composer uuid. Ключ `bubbleId` имеет вид
`bubbleId:<composer-uuid>:<bubble-uuid>`. Эти uuid не равны bc-id
проверенной вкладки.

`mcp ready` после `composer-send` ищет на снимке `MCP-SEEN`,
`MCP-MISSING` или токен `probe-ok-`. Другой текст ответа команда не
печатает.

## Догадка

Текст хода local-rc остаётся у сервера Cursor и на стекле окна. Пока
место в профиле не названо, печатать «ответ» из OCR абзаца нельзя:
снимок режет строки и путает просьбу с ответом.

## Не это

Локальный черновик без bc-id этим гэпом не закрыт. У такого черновика
`composerData` может быть. Команда `reply` такой черновик не читает.

## Как закрыто

03.12.2026, 13:31 (+07), то же чтение без клика. По uuid
`2a154065`: ноль ключей `cursorDiskKV`, ноль строк `remoteAgentHeaders`,
ноль строк `composerHeaders`, чей `composerId` содержит этот uuid.
Колонки этих таблиц — key/value, sessionId/hostKey/updatedAtMs/value и
composerId/workspaceId/createdAt/lastUpdatedAt/isArchived/isSubagent/
recency/checkpointAt/subagentTypeName/value. Значения не читались.
`status`, `lastMessageActivityAtMs`, `updatedAt` и `rowUpdatedAtMs` у
неархивных строк — целые числа. Поля реплики среди них нет.

Текста ответа local-rc в `state.vscdb` нет. Индекс рядом с этой базой
разобран в [GAP-011](GAP-011-reply-in-search-index.md): оттуда `reply`
печатает последний кусок `assistant:`. Если строки индекса нет, команда
печатает «Текста ответа этой вкладки в базе профиля нет.» и выходит 3.
Если в имени ключа `state.vscdb` встретится этот id, а тела в индексе
нет, команда печатает, что поле реплики не названо, и значение не
показывает. OCR абзаца и API не используются.
