# VictoriaLogs и Vector: справочные проверки

Сводка применимых проверок из `victorialogs-query` для PR-ревью `fin-assist/infra`.
Версия — **VictoriaLogs 1.53.0**, Vector **0.52.0**. Команды ниже — справочные примеры
навыка; в среде ревьюера они не запускаются.

## Схема потока Vector (источник правды для полей)

`platform/observability/log-agent/vector.yaml` определяет, какие поля реально пишутся:

- Источник `application_files` — CRI-логи `/var/log/pods/plainfin-apps_*/app/*.log`,
  `read_from: end`, `max_line_bytes: 65536`.
- Transform `application_metadata` (remap, `drop_on_abort: true`) разбирает путь
  (`app` из `plainfin-apps_(?P<app>bank-bff|user|bank-statement-data|analytics|assistant)-…`),
  строку CRI (`timestamp`, `body`), JSON (`entry`), уровень (`level`, незнакомый → `unknown`),
  и строит запись `{"timestamp", "app", "level", "message": "application log event"}`,
  добавляя `request_id` только если он валиден (`^[a-f0-9]{32}$` или UUID).
- Параметры вставки: `_stream_fields=app,level`, `_msg_field=message`, `_time_field=timestamp`.
  Это **преобразование** входных полей в специальные поля VictoriaLogs, а не создание
  алиасов: в итоге в LogsQL видны `_time` (из `timestamp`) и `_msg` (из `message`), а полей
  `timestamp` и `message` под своими именами нет.

На ревью сверяйте поле в LogsQL-запросе/дашборде с **итоговыми** именами: `_time`, `_msg`,
`app`, `level`, `request_id`. Входные `timestamp`/`message` после вставки недоступны под
своими именами — ссылка на них или на несуществующее поле (исходное тело сообщения,
`namespace`, `pod`) — замечание.

## LogsQL

LogsQL разделяет пробелами (по умолчанию AND), пайпы — `|`. Быстрая справка:

```logsql
{app="user"} error                    # stream-фильтр + слово
{app="user"} level:error              # поле уровня
{app="user"} _time:1h error           # фильтр по времени
{app="user"} (error OR warning)       # OR
{app="user"} error -"expected error"  # отрицание
{app="user"} _time:1h | stats by (level) count() as total
```

Важное:

- Фильтр по времени задаётся API-параметрами `start`/`end` или `_time:…`; их сочетание —
  не ошибка (итоговый интервал — пересечение), но ограничить нужно хотя бы одним способом.
- `| grep` не существует; `| filter` — обычный pipe, допустим в любом месте конвейера,
  после `| stats` он чаще нужен для пост-фильтрации агрегатов.
- Имена stream-полей зависят от схемы ingestion — здесь это `app`/`level` (см. выше).

## Обязательный интервал поиска

`victorialogs-query` требует `start` на всех endpoint'ах `select/logsql/*`; пропуск `start`
сканирует все данные (крайне дорого). На ревью: любой запрос к VictoriaLogs в дашборде
или скрипте должен ограничивать интервал (`start`, либо `_time:`). Запрос без ограничения —
замечание.

Endpoint'ы (справочно): `/select/logsql/query` (JSON Lines, не массив),
`/select/logsql/stats_query` (мгновенный, `time`), `/select/logsql/stats_query_range`
(`start`/`end`/`step`), `/select/logsql/hits` (обязателен `step`),
`/select/logsql/facets`, `/select/logsql/field_names`, `/select/logsql/field_values`,
`/select/logsql/stream_field_names`, `/select/logsql/stream_field_values`,
`/select/logsql/streams`, `/select/logsql/stream_ids`. Аргументы `start`/`end`/`time`
принимают RFC3339 и Unix-время (секунды, миллисекунды, микросекунды, наносекунды —
точность определяется длиной значения).

## Проверки сбора (Vector transform)

Сверяйте по `vector.yaml`:

- состав потоков — `app`, `level`; без добавления новых полей в поток без согласования;
- `request_id` валидируется (32 hex или UUID) и отсутствует в записи, если невалиден;
- сырые сообщения, тела запросов и токены исключены: `message` заменяется на константу
  `"application log event"`, `abort` отбрасывает не-JSON и CRI-фрагменты `P`;
- `parse_json`/`parse_regex`/`parse_timestamp` обрабатывают ошибку (путь `*_error` → `abort`)
  — некорректная строка не падает и не пересылается частично.

## Проверки доставки (Vector sinks)

- Два независимых приёмника `victoria_logs_0`/`victoria_logs_1` с отдельными URI
  (`victoria-logs-0/1.…svc:9428`) и отдельными буферами; отказ одного не влияет на второй.
- `buffer: {type: disk, max_size: 268435488, when_full: drop_newest}` — при заполнении
  теряются только новые сообщения этой копии. Сверьте `max_size` с README (~256 МиБ) и
  проверьте, что изменение доставки не делает приёмники общими (общий буфер/URI).
- `healthcheck: {enabled: false}`, `compression: gzip`, `request: {timeout_secs: 5}`,
  `encoding: {codec: json}`, `framing: {method: newline_delimited}` — без ослабления
  согласованных значений.
- `max_line_bytes: 65536` у источника ограничивает размер строки — снижение/снятие без
  причины не принимается.

## Изоляция и безопасность

- Vector не использует Kubernetes API, host network, privilege escalation или capabilities;
  `hostPath` — только для `/var/log/pods` и локальных checkpoint/буферов. Не выдавайте
  прав на создание workload в `plainfin-apps`.
- В конфигурации нет токенов/credentials; VictoriaLogs пишутся по приватным DNS-адресам.

## Сверка по `victorialogs-query` / `victoriametrics-docs`

Подход: прежде чем назвать pipe/фильтр LogsQL или endpoint, сверьте его по
[LogsQL](https://docs.victoriametrics.com/victorialogs/logsql/) с версией 1.53.0. Поле или
pipe, отсутствующий в закреплённой версии, — замечание. Для проверки логов применяйте
синтетические данные (пример — `platform/observability/tests/partition_smoke.py` для
алертов); в ревью данные не пишутся.
