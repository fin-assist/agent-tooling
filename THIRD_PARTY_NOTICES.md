# Сторонние материалы

## Engineering Suite 1.1.1

Сохраняйте руководства и справочники без изменений вместе с обоими
уведомлениями MIT. Таблица иллюстрирует первый профиль.
Поле `intermediary_ref` указывает на поставщика в том же манифесте.

- [code-review-and-quality](skills/vendor/code-review-and-quality/)
- [security-and-hardening](skills/vendor/security-and-hardening/)
- [observability-and-instrumentation](skills/vendor/observability-and-instrumentation/)

| Источник | Уведомление в каталоге навыка |
| --- | --- |
| [Addy Osmani, Agent Skills](https://github.com/addyosmani/agent-skills/blob/301b02b12bff98e4688e6984af6556802322bbde/LICENSE) | [Copyright (c) 2025 Addy Osmani](skills/vendor/code-review-and-quality/LICENSE) |
| Engineering Suite 1.1.1 | [Copyright (c) 2026 Engineering Suite contributors](skills/vendor/code-review-and-quality/ENGINEERING-SUITE-LICENSE.txt) |

Сохранённые копии отличаются от соответствующих ревизий Addy Osmani. Поставщик
Engineering Suite 1.1.1 назван в `security-checklist.md` и `observability-checklist.md`.
Для `hardening-patterns.md` см. манифест. Авторство отдельных изменений
не установлено. [Манифест](skills/snapshot.json) фиксирует различия, источники
уведомлений и контрольные суммы файлов.

Условия MIT относятся к указанным сторонним материалам. Общая лицензия
на собственный код, правила и workflow репозитория этим документом не предоставляется.

## Go

С каждым профилем `source: go` передавайте запись [go](skills/snapshot.json),
[Apache 2.0](skills/licenses/go-Apache-2.0.txt) и [уведомления](skills/licenses/go-THIRD_PARTY_NOTICES.md).
Относительная ссылка в неизменённом уведомлении ведёт к [реестру исходного проекта](https://github.com/ashwingopalsamy/golangskills.com/blob/acadc48f8ede49d9889a7e02da70fa1bfbd61b3d/research/corpus-lock.json).

## Остальные профили

[Манифест](skills/snapshot.json) связывает материалы с исходными проектами,
ревизиями сравнения и текстами лицензий. Для копирования профиля нужны
все его `materials` и `licenses`, включая файлы из [общего каталога](skills/licenses/).
Поле `additional_sources` перечисляет отдельные источники и лицензии
для конкретных файлов.

- Для 12 профилей [Codex Skills](https://codexskills.dev/about/#licensing)
  сохранены декларации MIT из исходных файлов и [текст разрешения](skills/licenses/codexskills-MIT.txt).
  Поставщик не указал неизменяемую ревизию. Версия от 4 ноября 2026 года
  зафиксирована по контрольным суммам.
- Для [yandex-cloud-cli](skills/vendor/yandex-cloud-cli/references/) источник
  указывает MIT в [README](https://github.com/elsvv/yandex-cloud-cli-skill/blob/a3a357eba07ae4c3ca678ccdba685a08c47f9986/README.md#license).
- Адаптации Plainfin предшествуют переносу. Среди них материалы QA, два профиля
  Timescale, сводки VictoriaMetrics и вариант `plainfin-read-only` для
  `github-actions-validator`. Для профилей Timescale сохранены LICENSE и NOTICE.
  [Справочник Kustomize](skills/vendor/kubernetes-skill/references/kustomize-patterns.md)
  сопровождает также [уведомление Toby Miller](skills/licenses/bagelhole-MIT.txt).
- [terraform-test](skills/vendor/terraform-test/) и [дополнение о переносе состояния](skills/vendor/terraform-validator/references/state-refactoring.md)
  адаптированы из HashiCorp Agent Skills, Copyright IBM Corp. 2026.
  Исходные тексты этих материалов доступны здесь на условиях
  [Mozilla Public License 2.0](skills/licenses/hashicorp-MPL-2.0.txt).
  Для остальных файлов `terraform-validator` действует
  [Apache 2.0](skills/licenses/akin-ozer-Apache-2.0.txt).
