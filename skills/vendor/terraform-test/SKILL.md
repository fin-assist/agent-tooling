---
name: terraform-test
description: >
  Ревью изменений `.tftest.hcl` и поведения Terraform-модулей: сопоставление сценариев с
  `assert`/`expect_failures`, значения моков и привязки провайдеров в каждом `run`, покрытие
  регрессий сети/топологии/сторожевых функций production-корня. Результаты прогонов — из штатного CI.
---

# Terraform Test (ревью `.tftest.hcl`)

Адаптация навыка `terraform-test` HashiCorp Agent Skills под репозиторий `fin-assist/infra`.
Оригинал описывает написание тестов; здесь — проверка изменений тестов и поведения модулей
во время PR-ревью. Правила применения заданы в `docs/review-skills/README.md`, обязательные
проходы — в корневом `AGENTS.md`.

## Когда применять

- PR меняет файлы `*.tftest.hcl` (в `terraform/prod/tests/`, `terraform/prod-state/tests/`).
- PR меняет `*.tf` так, что существующий тест должен измениться (переименование ресурса,
  изменение `for_each`/`count`, новая output, смена формы правила SG, NLB-слушателя, healthcheck).
- PR добавляет новую проверяемую ветку поведения модуля `terraform/modules/worker-rules`.

Не применяется к самому HCL-валидированию, провайдерам или backend — это `terraform-validator`.

## Где лежат тесты

- `terraform/prod/tests/*.tftest.hcl` — поведение production-корня и модулей:
  `network.tftest.hcl`, `topology.tftest.hcl`, `watchdog.tftest.hcl`, `statement-storage.tftest.hcl`,
  `guest-audit.tftest.hcl`, `assistant-model.tftest.hcl`, `audit-signal.tftest.hcl`,
  `audit-dlq-alert.tftest.hcl`, `watchdog-audit-dlq.tftest.hcl`.
- `terraform/prod-state/tests/state.tftest.hcl` — поведение `apply-plan`/`check-plan` на локальном state.

Штатный CI ([prod.yml](../../../../.github/workflows/prod.yml)) для каждого корня
`terraform/prod-state`, `terraform/prod`, `terraform/antivirus-schedule` выполняет:

```text
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
```

Версия Terraform закреплена в CI (1.17.2). Результат прогона `terraform test` для проверяемого
коммита — из штатного CI; в среде ревьюера тесты не запускаются.

## Что проверять

### 1. Сопоставление `run` → инвариант

Каждый `run` проверяет один сценарий. Убедитесь, что имя `run` и набор `assert` действительно
доказывают заявленный инвариант, а не совпадающую по форме, но другую проверку. Для
`network.tftest.hcl` примерами инвариантов служат:

- форма правила SG (только `port` без `from_port`/`to_port`, либо диапазон etcd) — чтобы refresh
  не менял форму и не провоцировал замену;
- набор слушателей NLB `protocol/port/target_port` и порты healthcheck;
- приватность узлов, платформа `standard-v3`, домашний `/32` для административного входа;
- публичные NodePort только `30080`/`30443`, в режиме поездки — дополнительно `2222`.

`assert.condition` должен ссылаться на фактические ресурсы/data, а не на входные переменные
(иначе проверка тавтологична). Примеры сложных условий — `alltrue([... for ...])`,
`toset(flatten([...])) == toset([...])`, `one(...)`, `coalesce(rule.port, -1)` — принимаются,
если они точно выражают инвариант и понятно, какую регрессию ловят.

### 2. `expect_failures`

Каждый `expect_failures` перечисляет переменные/условия, которые должны быть отклонены.
Проверьте, что:
- перечислено именно то значение, которое должно падать, а не побочная переменная;
- отрицательный сценарий осмыслен (например, `bank_bff_requires_traefik_phase` в
  `network.tftest.hcl` требует `command = plan` с `traefik_ready_check=false`,
  `bank_bff_ready_check=true` и ожидает отказ `var.bank_bff_ready_check`);
- положительный путь той же проверки покрыт отдельным `run` (парный `bank_bff_readiness`).

### 3. Моки и привязки провайдеров

Для каждого `run` сверьте, какой провайдер действует и откуда берутся значения. В
`network.tftest.hcl`:

```hcl
mock_provider "yandex" {
  mock_resource "yandex_vpc_security_group_rule" {
    defaults = { port = -1, from_port = -1, to_port = -1 }
  }
}
```

Мок объявлен на уровне файла и заменяет провайдер модуля по умолчанию целиком: ни один
ресурс этого провайдера не обращается к Yandex Cloud — ни при `plan`, ни при `apply`. Это
допустимое отклонение от общей рекомендации «моки работают только в `command = plan`»:
`command = apply` с `mock_provider` проходит, потому что мокированный провайдер вообще не
вызывает API, а для ресурсов без `mock_resource` Terraform сам генерирует значения
computed-атрибутов. `mock_resource` не обязателен.

Проверьте:
- computed-атрибуты, которые читают `assert`, заданы явно через `defaults` (`mock_resource`/
  `mock_data`) или `override_resource`/`override_data` внутри `run`, а не генерируются
  случайно (например, `port`, `from_port`, `to_port` у `yandex_vpc_security_group_rule`).
  Атрибуты из конфигурации (`platform_id`, `v4_cidr_blocks`, `description`) берутся из HCL
  и мока не требуют;
- при нескольких `run` привязка провайдера не «протекает» между сценариями (объявленный
  `mock_provider` без `alias` применяется ко всем `run` файла);
- если тест использует `variables { folder_id = "…", image_id = "…" }` — это синтетические
  плейсхолдеры, не реальные идентификаторы production (реальные `folder_id`/`image_id`
  передаются через `TF_VAR_*` при операторском запуске, а не хранятся в тестах).

См. `references/MOCK_PROVIDERS.md` для синтаксиса моков и ограничений.

### 4. Переменные и порядок применения

Значения `variables` внутри `run` перекрывают переменные уровня файла, а те — внешние
источники (`TF_VAR_*`/var-file). Проверьте, что:
- переопределение в `run` действительно меняет проверяемый путь (например,
  `travel_mode=true` включает правило `travel_admin` и проверяется отдельным `run`);
- значения по умолчанию в `run` не скрывают регрессию, если production-запуск подаёт их
  через var-file (тест должен задавать те же значения, что и операторский запуск).

### 5. Покрытие регрессий

Изменение ресурса или модуля, у которого уже есть тест, должно обновить соответствующий
`assert` или добавить `run`. Если PR меняет форму правила SG, список слушателей NLB,
healthcheck или адрес узла — проверьте, что затронутый тест это отражает. Отсутствие
обновления теста — замечание (недостающее покрытие сценария использования), а не синтаксис.

### 6. Безопасность и изоляция

- В тестах не должно быть реальных credentials, токенов, `folder_id`/`image_id` production
  или путей операторских каталогов.
- `command = apply` в production-корне не должен создавать/удалять реальные ресурсы: при
  наличии моков и синтетических переменных тест остаётся изолированным. Проверьте, что ни
  один `run` не выполняет `plan`/`apply` против облака.

## Результат ревью

В сводке укажите `terraform-test`, если применяли его. Результаты прогонов подтверждайте
ссылкой на штатный CI проверяемого коммита (`terraform test` в job `prod_checks`), не запуская
тесты локально. Замечания — на русском, inline на изменённых строках.

## Источник

Адаптировано из `terraform-test` HashiCorp Agent Skills, ревизия
`5e30fa5c867ba6777c37e4206babfd08049c396f` (`plugins/terraform/skills/terraform-test`), лицензия
MPL-2.0. Детали происхождения и лицензий — в [PROVENANCE.md](../../PROVENANCE.md).
