# Сторонние материалы

## code-review-and-quality

При переносе [навыка](skills/vendor/code-review-and-quality/) копируйте весь
каталог вместе со справочниками и обоими уведомлениями MIT.

| Источник | Уведомление в каталоге навыка |
| --- | --- |
| [Addy Osmani, Agent Skills](https://github.com/addyosmani/agent-skills/blob/301b02b12bff98e4688e6984af6556802322bbde/LICENSE) | [Copyright (c) 2025 Addy Osmani](skills/vendor/code-review-and-quality/LICENSE) |
| Engineering Suite 1.1.1 | [Copyright (c) 2026 Engineering Suite contributors](skills/vendor/code-review-and-quality/ENGINEERING-SUITE-LICENSE.txt) |

Сохранённая копия отличается от ревизии Addy Osmani. В справочниках указана
Engineering Suite 1.1.1 как источник поставки. Авторство отдельных изменений
не установлено. [Манифест](skills/snapshot.json) фиксирует различия, источники
уведомлений и контрольные суммы файлов.

Условия MIT относятся к указанным сторонним материалам. Общая лицензия
на собственный код, правила и workflow репозитория этим документом не предоставляется.

## Go

С каждым [профилем Go](skills/snapshot.json) передавайте этот раздел,
[Apache 2.0](skills/licenses/go-Apache-2.0.txt) и [уведомления](skills/licenses/go-THIRD_PARTY_NOTICES.md).
[Реестр из уведомлений](https://github.com/ashwingopalsamy/golangskills.com/blob/acadc48f8ede49d9889a7e02da70fa1bfbd61b3d/research/corpus-lock.json).

Уточнения Plainfin имеют приоритет над исходными справочниками.

- До `ReverseProxy.Rewrite` очищаются `Forwarded` и `X-Forwarded-{For,Host,Proto}`. Остальные доверенные поля очищайте и формируйте сами.
- В `encoding/json` v1 исключите повторную запись в критичное поле структуры с учётом нечувствительности к регистру.
- После присваивания map таблица общая. `maps.Clone` копирует её поверхностно.
- Для `gopkg.in` обязателен `.vN` вместо `/vN`.
- Если профиль недоступен, выполните проверки базового AGENTS.md и укажите, что проверить не удалось.
