# GAP-010. В профиле нет текста ответа local-rc

Статус: открыт [BL-090](../backlog/README.md). Чтение текста —
[BL-091](../backlog/README.md), оно ждёт эту запись.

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
`composerData` может быть. Команда ответа для него не обещана, пока
BL-090 не разделит черновик и bc-id.
