# Plainfin Agent Tooling

Общий workflow статического ревью для приватных репозиториев fin-assist.
[FIN-747](https://finassist.youtrack.cloud/issue/FIN-747) продолжает пилот
[локального раннера](https://github.com/fin-assist/codex-review-runner).

[Лицензии сторонних материалов и правила копирования навыка](THIRD_PARTY_NOTICES.md)

## Подключение

1. Убедитесь, что обе ветки main защищены, а GitHub Actions разрешает приватным
   репозиториям организации использовать этот репозиторий. Проверьте ID потребителя
   в условиях допуска и группировки в [review.yml](.github/workflows/review.yml).
   Пилот допускает plainfin-cli, go-ci и сам agent-tooling.
2. В группе Mac разрешите только выбранные репозитории и точный путь
   `fin-assist/agent-tooling/.github/workflows/review.yml@refs/heads/main`
   для нового задания. На период перехода сохраните существующие разрешения.
   Проверьте, что запуск с другой ветки и из неподключённого репозитория запрещён.
3. Оставьте [точку входа](.github/workflows/codex-cli-review.yml) у потребителя
   по пути `.github/workflows/codex-cli-review.yml`. В другом репозитории укажите
   `uses: fin-assist/agent-tooling/.github/workflows/review.yml@main`.
   Передавать секреты или загружать ветку PR не требуется.
4. После слияния в main владелец оставляет в открытом PR отдельный комментарий
   `@openai-review` с необязательным многострочным фокусом до 2000 символов.
   Для штатного GitHub Codex используется отдельный комментарий `@codex review`.

## Источники и публикация

Ссылка [`$/actions/review`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepsuses)
разрешается в коммите вызываемого workflow. Обработчик читает [шаблон](prompts/review.md)
и [общие правила](rules/AGENTS.md) из этой версии. В журнале фиксируются
[`job.workflow_sha`](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context),
base и head. GitHub API поставляет полный AGENTS.md базового коммита, при наличии
docs/releasing.md и diff. Предложенные в PR инструкции остаются данными.
Отсутствие обязательного источника, неполный текстовый diff или превышение лимита
в 80 000 символов для списка изменений останавливает проверку.

Задание review на Mac получает права чтения. Только установленный раннер
выбирает модель и параметры CLI. CLI использует доверенные локальные навыки.
Процесс раннера получает JSON с prompt и schema через stdin, возвращает model
и review через stdout. Токен GitHub отсутствует в его окружении. Для публикации
GitHub запускает отдельное задание publish с правом pull-requests write. Оно
повторно проверяет команду, автора, ревизии, номер PR и координаты замечаний.
Одинаковые версии общего workflow, base, head и фокус дают одну публикацию.

## Проверка и откат

Для локальной проверки нужны Python 3.11+ и PyYAML 6.0.3.

```sh
python3 -B -m unittest discover -s tests
```

Тесты подменяют GitHub и CLI. CI запускает их на GitHub-hosted Ubuntu.
Для живого пилота проверьте оба вызова с фокусом и без него, SHA и сводки
на открытых PR в plainfin-cli и go-ci. Сверьте строки замечаний с diff.
При обновлении общего правила повторите запрос на том же PR. Проверьте, что
новый SHA дошёл до потребителя без изменений его точки входа.

Для общего отката верните проверенные файлы одним PR в main agent-tooling.
При проблеме отдельного потребителя верните его прежний workflow и обработчик
из последней рабочей версии отдельным PR. До проверки перехода сохраните доступ
прежнего workflow к группе Mac. Откат раннера выполняется отдельно на Mac.

Для GitHub Codex локальные обязательные правила и каталоги docs/review-skills
сохраняются до проверки доступа к внешним источникам. Для проверки ссылки
попросите применить [контрольное правило](rules/codex-pilot.md) из базового
AGENTS.md потребителя. Не включайте ожидаемый ответ в запрос или в потребителя.

## Инструкции репозиториев

[Общие и индивидуальные правила AGENTS.md](rules/README.md) собраны для сверки.
Потребители пока используют свои локальные инструкции.

## Навыки

[Общие исходники и лицензии](skills/README.md) для проверки доступа штатного GitHub Codex.

## Claude Code

[Общий workflow Claude](.github/workflows/claude.yml) для приватных репозиториев
fin-assist запускается через workflow_call на GitHub-hosted Ubuntu. Локальный
раннер и настройки Codex CLI в нём не участвуют. Для подключения нужны
установленное в репозитории приложение Claude и секрет CLAUDE_CODE_OAUTH_TOKEN
у потребителя. Не передавайте остальные секреты через inherit.

Вызов из `.github/workflows/claude.yml` потребителя для профиля с правом записи
в содержимое репозитория приведён ниже. Перед переключением сравните права
и правила выбора базовой ревизии. Этот профиль не подходит для go-bff-template
с правом чтения и отдельными правилами базовой ветки.

```yaml
name: Claude Code
on:
  issue_comment:
    types: [created]
  pull_request_review_comment:
    types: [created]
  pull_request_review:
    types: [submitted]

permissions: {}
jobs:
  review:
    if: contains(github.event.comment.body || github.event.review.body, '@claude')
    permissions:
      contents: write
      pull-requests: write
      issues: write
      id-token: write
      actions: read
    uses: fin-assist/agent-tooling/.github/workflows/claude.yml@main
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
```

[Очередь GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency)
сохраняет до 100 ожидающих заданий на PR после проверки допуска.
Первая задача проверяет событие,
упоминание Claude, пользователя и право записи автора и инициатора перезапуска.
Она проверяет актуальный PR через GitHub API без checkout и доступа к секрету
Claude. Профиль предназначен только для PR в защищённую `main`.
До подключения убедитесь, что для неё действует защита ветки.
Для закрытого PR, отдельной issue, форка, отсутствующего репозитория,
расхождения SHA с событием ревью или ошибки API задача с записью не запускается.
Для повтора перезапускайте весь workflow. Отдельный перезапуск задания Claude
пропускается, если проверка допуска выполнялась в предыдущей попытке.
После ожидания в очереди то же действие повторяет проверку. Если изменились
права или ревизии, checkout и вызов Claude пропускаются.
При успехе checkout берёт точный base SHA. Как и в пилотах,
для последующей загрузки приватной ветки сохраняются учётные данные checkout
до завершения задания. Не добавляйте шаги выполнения кода PR или публикации
содержимого рабочей папки. Применяются исходные настройки Claude Opus 5.5,
high и встроенного инструмента inline-комментариев.

Workflow передаёт проверенный head SHA в инструкцию для inline и требует
повторно проверить ревизии. Во время сессии за публикацию отвечает сам
[Claude Action](https://github.com/anthropics/claude-code-action/blob/d305b0f28abc435c6c13fb5a49abec683fbfc74f/src/mcp/github-inline-comment-server.ts#L148-L184).
Его инструмент принимает явные commit_id и сторону diff. При пропуске этих
параметров он использует текущий head и RIGHT. Если ветка обновилась после
допуска, инструкция модели не гарантирует блокировку устаревшего комментария.
Сверяйте ревизию опубликованных замечаний после изменений PR.

В доверенной локальной копии проверьте контракт без выполнения JavaScript
из YAML командой `python3 -B -m unittest discover -s tests -p test_claude_workflow.py -k ClaudeContractTests`.
Не запускайте код непроверенного PR на Mac. Исполнение скрипта допуска с
подменным GitHub API оставлено для одноразового GitHub-hosted runner в CI.
Тесты не используют секрет Claude. Доступность приложения и OAuth проверяется отдельно.
При ошибке авторизации проверьте установку приложения и доступ к секрету
в репозитории-потребителе без вывода его значения. Для отката восстановите
предыдущие workflow и тесты потребителя одним PR. Если требуется откатить
только общую реализацию, временно замените `@main` на проверенный полный
SHA (40 символов). После исправления верните ссылку на защищённую ветку
`main`, чтобы снова получать общие обновления.
