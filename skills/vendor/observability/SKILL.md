---
name: observability
description: >
  Ревью изменений наблюдаемости `fin-assist/infra`: правила алертинга и записи метрик
  (VictoriaMetrics/vmalert), сбор и доставка логов (Vector/VictoriaLogs), запросы и источники
  данных Grafana. Сверка MetricsQL/LogsQL с закреплённой версией, срабатывание/восстановление
  алертов по alerts.test.yaml, поля LogsQL со схемой Vector, изоляция приёмников.
---

# Наблюдаемость: VictoriaMetrics, vmalert, VictoriaLogs, Vector

Профиль ревью для `platform/observability/**` и `overlays/prod/observability/**`.
Адаптирован из навыков VictoriaMetrics (`victoriametrics-docs`, `victoriametrics-query`,
`victorialogs-query`), ревизия `68cb608323e07e690dae1990a067568783adc13d`, Apache-2.0.
Правила применения — в `docs/review-skills/README.md`.

## Когда применять

- Изменения `platform/observability/alerts.yaml`, `alerts.test.yaml`, `alerting.yaml`,
  `scrape.yaml`, `metrics.yaml`, `logs.yaml`, `policies.yaml`, `kustomization.yaml`.
- Изменения `platform/observability/log-agent/vector.yaml` (и связанных манифестов).
- Изменения `platform/grafana/*` (datasources, dashboards, запросы).
- Изменения оверлеев `overlays/prod/observability/**`.

## Зафиксированные версии и общий контекст

- VictoriaMetrics **1.156.0** (две реплики A/B, `podAntiAffinity`), vmalert **1.156.0**,
  Alertmanager **0.32.0**, VictoriaLogs **1.53.0** (две реплики), Vector **0.52.0**.
- `vmalert` читает `alerts.yaml` (ConfigMap `vmalert-rules`), датасорс
  `http://victoria-metrics:8428`, notifier `http://alertmanager:9093`.
- VictoriaLogs пишутся Vector'ом по `/_stream_fields=app,level`, `_msg_field=message`,
  `_time_field=timestamp`; потоки — `app` и `level`.
- Grafana: datasource `VictoriaMetrics` (prometheus type) и `VictoriaLogs`
  (`victoriametrics-logs-datasource`).

Результаты проверок берите из штатного CI ([prod.yml](../../../../.github/workflows/prod.yml)):
`vmalert-tool-prod unittest --files alerts.test.yaml`, `partition_smoke.py`, `kustomize build`
(через `scripts/prod-check-manifests.sh`). `vector validate` в штатном CI **не выполняется**:
изменения `vector.yaml` проверяйте статически и не считайте отсутствующий прогон успехом.
В среде ревьюера команды навыков, `vmalert-tool`, `vector` и подключение к кластеру не
запускаются — статический разбор, синтетические данные и результаты CI.

## 1. VictoriaMetrics и vmalert

Сверяйте семантику MetricsQL для закреплённой версии **1.156.0** (не для latest-доков):
метки, окна агрегации и поведение при пропаже ряда или отказе scrape. Подробности —
[references/victoriametrics.md](references/victoriametrics.md).

Для каждого изменённого алерта в `alerts.yaml` проверьте:

- **Выражение и метки.** `expr` использует фактически существующие метки из `scrape.yaml`
  (`job`, `app`, `instance`, `node`, `peer`, `operation`, `status`, `reason`, `period` …).
  Метка в `labels`/`annotations` (например, `{{ $labels.provider }}`) берётся из результата
  выражения, а не из воображаемого набора. `sum by (...)`/`label_set`/`label_copy` формируют
  ровно те метки, которые использует `summary`/`dashboard_url`/`runbook_url`.
- **Окна и пороги.** `[5m]`, `[10m]`, `for: 5m`, `keep_firing_for: 6m`, порог (`> 3600`,
  `>= 0.70`) согласованы с заявленной в README логикой (`platform/observability/README.md`).
- **Пропажа ряда и отказ scrape.** `absent(...)` и условия с `up{...} == 1`/`== 0` разделяют
  «нет данных» и «отказ scrape»; правило не срабатывает ложно при отсутствии метрики, если
  это не предусмотрено (`absent` — осознанный сигнал о пропаже).
- **Срабатывание, отсутствие ложного сигнала и восстановление** — по `alerts.test.yaml`
  (тест `vmalert-tool unittest`): у изменённого правила есть входные ряды для нормальной
  работы, для пропажи метрики/отказа scrape и для восстановления; `exp_alerts` фиксируют
  firing, пустой список в нужный `eval_time` — отсутствие ложного срабатывания и resolved.
  Результат `vmalert-tool` — из штатного CI на проверяемом коммите; изменённое правило без
  теста в `alerts.test.yaml` — замечание.
- **Конфигурация.** `alerting.yaml` (`vmalert`, `alertmanager`) сохраняет
  `readOnlyRootFilesystem`, `runAsNonRoot`, отсутствие `automountServiceAccountToken` там, где
  он не нужен, и не меняет привязки `-rule`/`-datasource.url`/`-notifier.url` без причины.

## 2. VictoriaLogs и Vector

Сверяйте поля LogsQL с фактической схемой Vector и проверяйте, что запрос ограничивает
интервал поиска. Подробности — [references/victorialogs.md](references/victorialogs.md).

### Изменения сбора (Vector transform)

- Состав потоков — только `app` и `level` (`_stream_fields=app,level`); `app` из пути
  CRI-лога (`plainfin-apps_<app>-…`), `level` из завершённого JSON, незнакомый уровень
  → `unknown`. Новые поля не добавляются в поток без согласования.
- `request_id` валидируется (`^[a-f0-9]{32}$` или UUID) до включения в запись; невалидный —
  не пересылается.
- Сырые сообщения (`message` заменяется на `"application log event"`), тела запросов и
  токены исключаются; не-JSON и CRI-фрагменты `P` отбрасываются (`abort`).
- Изменения не добавляют в пересылаемые поля пользовательские данные или credentials.

### Изменения доставки (Vector sinks)

- Два независимых приёмника (`victoria_logs_0`, `victoria_logs_1`) остаются независимыми
  (отдельные URI, отдельные буферы); оба пишут в приватные DNS-адреса `victoria-logs-0/1`.
- Реакция буфера на отказ одного приёмника: `buffer: {type: disk, max_size, when_full:
  drop_newest}` — после заполнения теряются только новые сообщения отказавшей копии, вторая
  копия продолжает получать. Проверьте, что `when_full` и размер буфера согласованы с
  README (`~256 МиБ`), а изменение доставки не связывает приёмники общей судьбой.
- `healthcheck`, `compression: gzip`, `request.timeout_secs` не ослаблены без причины.

### Запросы Grafana и VictoriaLogs

- Запрос LogsQL/дашборд использует **итоговые** поля, видимые в LogsQL (`_time`, `_msg`,
  `app`, `level`, `request_id`), а не входные `timestamp`/`message` или несуществующие.
- Запрос ограничивает интервал поиска (`start` обязателен на `select/logsql/*`; см.
  references). Запрос без ограничения интервала сканирует все данные — замечание.
- Datasource `VictoriaLogs` указывает на `victoria-logs.plainfin-observability.svc:9428`
  (одну копию через Service), `VictoriaMetrics` — на
  `victoria-metrics.plainfin-observability.svc:8428`.

## 3. Сверка флагов, API и запросов с версией

Основу задаёт `victoriametrics-docs`: не называйте флаг, endpoint или конструкцию
MetricsQL/LogsQL, не сверив её. В PR-ревью сверяйте **статически** по официальным
справочникам [MetricsQL](https://docs.victoriametrics.com/metricsql/) и
[LogsQL](https://docs.victoriametrics.com/victorialogs/logsql/), сопоставляя с версией из
манифестов (VM 1.156.0, VL 1.53.0). Официальные доки описывают latest: если флаг/функция
появились позже закреплённой версии, это замечание. Скрипт `victoriametrics-docs` (vmdocs.py)
в среде ревьюера не запускается.

## Результат ревью

В сводке укажите `observability`, если применяли его. Замечания — на русском, inline.
Результаты подтверждайте ссылкой на штатный CI проверяемого коммита (`vmalert-tool`,
`partition_smoke`), не запуская инструменты локально. Для `vector.yaml` прогона в CI нет —
указывайте, что ревью статическое, и не считайте отсутствие прогона успехом.
