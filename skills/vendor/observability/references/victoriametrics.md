# VictoriaMetrics и vmalert: справочные проверки

Сводка применимых проверок из `victoriametrics-query` и `victoriametrics-docs` для
PR-ревью `fin-assist/infra`. Версия — **VictoriaMetrics/vmalert 1.156.0** (из манифестов).
Команды ниже — справочные примеры из навыка; в среде ревьюера они не запускаются.

## Семантика MetricsQL для закреплённой версии

Сверяйте каждую конструкцию `expr` с версией 1.156.0 (не с latest-доками):

- **Функции с диапазоном** — `increase(counter[10m])`, `rate(…[5m])`,
  `max_over_time(…[1d])`, `histogram_quantile(0.99, rate(bucket[5m]))`. Окно `[N]`
  согласовано с `interval`/`for` группы и логикой README.
- **`increase_pure`** (расширение VictoriaMetrics): отличается от `increase` одним граничным
  случаем — для нового ряда считает, что счётчик начинается с 0, тогда как `increase`
  может отбросить первое значение, если оно слишком велико. Для счётчиков ошибок это
  важно: первая ошибка после появления ряда (`0 → 1`) не теряется. Применяется в
  `alerts.yaml`; не подменяйте его на `increase` без сверки с заявленной семантикой.
- **`WITH (...)` / CTE**: `WITH (name = expr, …) (result)` определяет локальные выражения;
  проверьте, что имена (`zvonok`, `status_failure`, `other_failures` …) используются
  согласованно и CTE не затеняет метки.
- **Метки и агрегация**: `sum by (operation, outcome)`, `label_set`, `label_copy`,
  `max by (node)`. Проверьте, что результирующий набор меток содержит всё, что нужно
  `summary`/`dashboard_url`, и не теряет метку, по которой фильтрует `labels`/`annotations`.
- **Сопоставление меток между рядами**: `… and on(instance) …`, `… and on() …`,
  `unless`. Проверьте, что `on(...)`/`ignoring(...)` перечисляют именно те метки, по
  которым ряды должны сопоставляться (например, `cnpg_pg_replication_lag{job=…} > 30
  and on(instance) cnpg_pg_replication_is_wal_receiver_up{job=…} == 1`).
- **`absent(...)`**: возвращает ряд при отсутствии результата. В `PlainfinPostgresMetricsMissing`
  `absent((cnpg_pg_replication_in_recovery == 0) and on(instance) (up == 1))` сигналит об
  отсутствии успешно собранных primary-метрик — это включает и отказ scrape primary
  (`up == 0`, тогда выражение внутри `absent` пусто и алерт срабатывает). Такое поведение
  закреплено сценарием `standby stays healthy while the primary scrape fails` в
  `alerts.test.yaml`.
- **`keep_firing_for`** (VictoriaMetrics): удерживает алерт после выхода условия из окна
  (в `alerts.yaml` — 6m у `PlainfinExternalProviderErrors`), чтобы перекрыть
  `group_interval` Alertmanager. Проверьте, что значение согласовано с интервалом
  группировки Alertmanager.
- **Поведение при отказе scrape**: `up{job=…} == 0`/`== 1` используется как гейт свежести;
  правила, зависящие от измерений, должны учитывать `up`, чтобы не давать ложный сигнал
  при пропаже target.

## Справочные проверки `victoriametrics-query`

Применимы для сверки запросов/дат дашбордов и отладки конфигурации (не для запуска в ревью):

- Instant/range запросы: `/api/v1/query`, `/api/v1/query_range`. `time`/`start`/`end` —
  временные метки (RFC3339 или Unix-секунды); `step` — длительность интервала (например,
  `1m`, `5m`), а не временная метка. Range требует `start`; `step` можно опустить
  (по умолчанию `5m`).
- Обнаружение: `/api/v1/labels`, `/api/v1/label/{name}/values`, `/api/v1/series`.
- Алерты/правила: у `vmalert` — `/api/v1/alerts`, `/api/v1/rules` (не у VM без
  `-vmalert.proxyURL`, которая вернёт пустой список, а не «алертов нет»).
- `/api/v1/status/tsdb`, `/api/v1/status/buildinfo` — для сверки версии/кардинальности.
- `/flags` показывает только нестандартные флаги работающего инстанса — это не список
  доступных флагов (правило `victoriametrics-docs`).

## vmalert-tool unittest

Штатный CI: `vmalert-tool-prod unittest --files alerts.test.yaml` из
`platform/observability`. Структура `alerts.test.yaml`:

- `rule_files: [alerts.yaml]`, `evaluation_interval: 30s`.
- `tests[].input_series[]` — синтетические ряды (`series`, `values` с нотацией
  `'_ 1x29'`, `'0+1x5'`, `'stale'`).
- `tests[].alert_rule_test[]` — `eval_time`, `groupname`, `alertname`, `exp_alerts`
  (пустой список = алертов нет), `exp_labels`, `exp_annotations`.

Проверки на ревью:

- у изменённого алерта есть тест, покрывающий: нормальную работу (firing при пороге),
  отсутствие ложного сигнала (пустой `exp_alerts` при значениях ниже порога), пропажу
  метрики или отказ scrape, и восстановление (пустой список после разрешения);
- `exp_labels`/`exp_annotations` совпадают с тем, что реально генерирует правило
  (включая `summary`, `dashboard_url`, `runbook_url`, `severity`);
- временные метки `eval_time` согласованы с `for`/`keep_firing_for`/окнами.

## Сверка флагов/API по `victoriametrics-docs`

Подход: прежде чем назвать флаг, endpoint или конструкцию, проверьте её. В ревью —
статически по [MetricsQL](https://docs.victoriametrics.com/metricsql/) и официальным
страницам флагов/API, сопоставляя с версией 1.156.0. Флаг/функция, отсутствующая в
документации закреплённой версии, — замечание, а не молчаливое допущение. `NOT FOUND`
в доке — ответ «не задокументировано», а не подтверждение существования.
