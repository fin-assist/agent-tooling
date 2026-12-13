# Mock Providers (Terraform 1.7+)

Моки симулируют поведение провайдера без обращения к реальному облаку. В `fin-assist/infra`
они используются в `terraform/prod/tests/*.tftest.hcl`, чтобы проверить логику модулей без
credentials и без изменения production-ресурсов.

## Базовый мок

```hcl
mock_provider "yandex" {
  mock_resource "yandex_vpc_security_group_rule" {
    defaults = {
      port      = -1
      from_port = -1
      to_port   = -1
    }
  }
}
```

Объявленный на уровне файла `mock_provider` без `alias` действует как провайдер модуля по
умолчанию для всех `run` этого файла. Значения `defaults` задают форму, которую читают
`assert` — например, отсутствие `from_port`/`to_port` у одиночного правила порта.

## Мок с alias

```hcl
mock_provider "yandex" {
  alias = "mocked"

  mock_resource "yandex_vpc_security_group_rule" {
    defaults = { port = 9101, from_port = -1, to_port = -1 }
  }
}

run "example" {
  command = plan
  providers = { yandex = provider.yandex.mocked }
}
```

`providers` внутри `run` переопределяет привязку провайдера для этого сценария.

## command = apply с моками

Общая рекомендация upstream («моки работают только в `command = plan`») к этому репозиторию
не применяется. `terraform/prod/tests/network.tftest.hcl` использует `command = apply` с
`mock_provider "yandex"`, и это корректно: мокированный провайдер не вызывает API ни для
одного своего ресурса — ни при `plan`, ни при `apply`. Для ресурсов без `mock_resource`
Terraform сам генерирует значения computed-атрибутов; `mock_resource` не обязателен.

## Переопределение значений внутри run

`override_resource`/`override_data` задают значения конкретного `run`, не меняя файловый мок.
`override_resource` используется в `audit-signal.tftest.hcl` и `guest-audit.tftest.hcl`,
`override_data` — в `watchdog-audit-dlq.tftest.hcl`:

```hcl
override_resource {
  target = yandex_iam_service_account.audit_signal["runtime"]
  values = { id = "runtime1234567890123" }
}

override_data {
  target = data.yandex_resourcemanager_folder.watchdog_audit_dlq[0]
  values = { name = "plainfin-prod-audit-dlq", cloud_id = "cloud123456789012345" }
}
```

`target` указывает фактический адрес ресурса/data из модуля (`data.<тип>.<имя>[ключ]` для
data с `count`/`for_each`). На ревью сверяйте, что значения computed-атрибутов, которые
читает `assert`, приходят либо из `defaults` (`mock_resource`/`mock_data`), либо из
`override_resource`/`override_data` нужного `run`, а не случайно сгенерированы моком.

## Когда моки подходят

- Проверка логики, условных выражений, `for_each`/`count`, валидации переменных, формы
  правил SG, слушателей NLB и healthcheck.
- Быстрый локальный/CI-прогон без credentials.

## Когда моки не подходят

- Проверка фактического поведения API провайдера или побочных эффектов создания ресурсов.
- End-to-end интеграция с облаком.

## Ограничения

- `defaults` мока могут не совпадать с реальными вычисляемыми значениями атрибутов.
- Моки нужно обновлять вручную при смене схемы провайдера.
- Нельзя проверить реальные зависимости ресурсов или тайминги.

## Что сверять на ревью

1. computed-атрибуты, которые читают `assert`, заданы явно через `defaults` или
   `override_resource`/`override_data`, а не генерируются случайно. Атрибуты из конфигурации
   берутся из HCL и мока не требуют.
2. Привязка провайдера (default или `alias`/`providers`) соответствует заявленному сценарию.
3. `mock_provider` заменяет провайдер целиком: ни один ресурс этого провайдера не обращается
   к облаку, и при `plan`, и при `apply`; отсутствие `mock_resource` у ресурса — не дефект.
4. В тестах нет реальных `folder_id`/`image_id`/credentials — только синтетические плейсхолдеры.
