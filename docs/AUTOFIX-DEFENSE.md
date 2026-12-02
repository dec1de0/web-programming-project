# Защита BitRate AutoFix и Live Website Review

## Что добавили

В разделе **Start a review** доступны три сценария. **Code Review** сохраняет ручную проверку кода и ссылку на ручную проверку дизайна. **Live Website Review** принимает до трёх публичных страниц одного сайта и сравнивает их на desktop и mobile. **Repository AutoFix** проверяет выбранные файлы GitHub, предлагает исправления и создаёт Pull Request для одобренных файлов.

Мы добавили исправления и публикацию, чтобы замечание в отчёте можно было проверить на конкретном изменении. Для сайта можно связать визуальные замечания с исходниками после явного подтверждения связи сайта и репозитория. После деплоя исправления запускаем новый визуальный отчёт, если хотим проверить результат.

## Файлы

| Путь | Назначение |
| --- | --- |
| `app/api/routes/autofix.py` | Подключение GitHub, история проекта, отчёт, создание и чтение предложения, публикация |
| `app/services/github.py` | GitHub REST через HTTPX, проверка URL и PAT, чтение дерева и файлов, создание Git-объектов и PR |
| `app/services/autofix.py` | Выбор инструкций, вызов AI, валидация, diff, проверка владения и одобрения |
| `app/schemas/autofix.py` | Лимиты и контракты Pydantic, подтверждения и чувствительное поле PAT |
| `app/services/review_instructions/{security,quality,design}.txt` | Короткие инструкции по безопасности, качеству и дизайну |
| `app/api/routes/website.py` | Запуск и чтение сохранённого визуального отчёта |
| `app/schemas/website.py` | Формат списка страниц, захвата и визуальных замечаний |
| `app/services/website.py` | URL и DNS, запрос в Browserless, визуальный запрос в DeepSeek, сохранение отчёта |
| `app/services/website_capture.mjs` | Заранее написанный Puppeteer-сценарий Browserless для снимков и DOM |
| `app/services/ai.py` | Общий вызов DeepSeek с проверкой JSON и общий лимит AI-операций |
| `app/models.py`, `alembic/versions/0004_repository_reviews.py` | ORM и миграция двух таблиц |
| `app/api/router.py`, `app/web.py` | Регистрация новых JSON- и HTML-маршрутов |
| `app/api/routes/readiness.py`, `app/main.py`, `app/api/error_handlers.py` | Проверка версии БД, ограничения тела запросов, исключение входных данных из ошибок |
| `app/web/assets/autofix.js` | Формы GitHub и сайта, состояние PAT, отчёты, diff и одобрение |
| `app/web/assets/{app,api}.js`, `app/web/assets/style.css` | Навигация, история, таймаут Live Review и стили новых экранов |
| `tests/test_autofix.py` | Проверки API и защитных условий с имитацией внешних сервисов |
| `.env.example`, `README.md`, `docs/deployment.md` | Настройки и запуск |

Инструкции по дизайну сформулированы для BitRate. Использованы принципы ясной иерархии, общей системы, содержательного текста и проверки в браузере. Репозиторий [taste-skill](https://github.com/Leonxlnx/taste-skill) распространяется под [MIT](https://github.com/Leonxlnx/taste-skill/blob/main/LICENSE). Файлы и текст оригинальной инструкции в проект не переносились.

## Как проходит запрос

1. **Подключение.** Браузер отправляет JWT BitRate и PAT в POST `/api/v1/github/connect`. FastAPI проверяет JWT. GitHub получает PAT в заголовке Authorization. Проверяем аккаунт, репозиторий, доступ к ветке и чтение списка PR. Интерфейс показывает владельца, ветку, SHA и список файлов. Возможность записи подтверждается GitHub на этапе публикации.
2. **Анализ.** FastAPI проверяет владельца проекта, лимит, SHA и список файлов. Через дерево читаем выбранные blob по SHA. Файлы с признаками секретов отклоняются до запроса к AI. После согласия пользователя DeepSeek получает допущенные исходники и инструкции. Проверяем JSON, путь и номер строки. Сохраняем оригиналы и результаты в PostgreSQL.
3. **Исправление.** Браузер отправляет ID замечаний. DeepSeek получает только связанные файлы и заметки. Pydantic проверяет форму ответа. Сервер сверяет путь, связь с выбранным замечанием, размер и признаки секретов. Для Python выполняется синтаксический разбор. Полное содержимое фиксируется в новом предложении.
4. **Ревью.** Браузер показывает diff, полные версии, смысл изменения и статус валидации. Пользователь выбирает файлы галочками, регенерирует предложение при необходимости и отдельно подтверждает публикацию.
5. **Публикация.** FastAPI проверяет владение отчётом, связь предложения с отчётом, список файлов, GitHub-доступ и SHA. Строка отчёта блокируется на время публикации. GitHub получает дерево одобренных изменений, один коммит с исходным SHA как родителем, новую ветку и запрос на PR. Повтор использует уже созданную ветку только при совпадении дерева и родительского коммита. Если PR уже сохранён для того же одобрения, возвращается его URL.
6. **Live Review.** FastAPI проверяет владельца, согласие, URL и DNS. Browserless запускает фиксированный скрипт в двух размерах экрана. DeepSeek получает снимки и ограниченные данные DOM. PostgreSQL сохраняет отчёт, а браузер показывает снимки, измеренные размеры документа и отдельно визуальные замечания. При привязке GitHub модель получает сохранённые визуальные замечания и выбранный код.

## Термины и данные

- **PAT** — персональный токен доступа GitHub с ограниченным сроком и правами. Для BitRate выбираем один репозиторий, Contents и Pull requests с записью, Metadata с чтением.
- **REST API** — HTTP-интерфейс ресурсов. Например, GET читает дерево, POST создаёт PR.
- **Branch** — именованная ссылка на коммит. BitRate создаёт ветку `bitrate/autofix-…`.
- **Commit** — снимок дерева файлов с родительской версией. SHA идентифицирует Git-объект.
- **Pull Request** — запрос на рассмотрение изменений из ветки перед слиянием владельцем.
- **Diff** — представление различий между версиями файла. Строки с `+` добавлены, с `-` удалены.
- **Human-in-the-loop** — человек видит предложение и решает, какие файлы разрешить опубликовать.
- **PostgreSQL**: `projects.owner_id → users.id`, `reviews.project_id → projects.id`, `fix_proposals.review_id → reviews.id`. Проект включает много отчётов. Репозиторный отчёт включает много предложений. Отчёт сайта хранит снимки и замечания. `reviews.publication` хранит ID предложения, пути, ветку и URL. При удалении проекта отчёты и предложения удаляются каскадно.

PAT находится в памяти страницы и отправляется по HTTPS при подключении, анализе и публикации. После обновления для GitHub нужна повторная авторизация. Хранилища браузера сохраняют токен BitRate по существующим правилам приложения. Ключи DeepSeek и Browserless загружаются на сервере из окружения. Хранение ключей во frontend делает их доступными пользователям и JavaScript на странице.

## Фрагменты реализации

Получаем разрешённые пути из сохранённых замечаний и проверяем синтаксис Python в `app/services/autofix.py`.

```python
originals = {f["path"]: review.data["sources"][f["path"]] for f in selected}
# Для каждого предложенного Python-файла:
ast.parse(change.content)
```

Diff строит стандартный Python `difflib`.

```python
diff = list(difflib.unified_diff(
    before.splitlines(keepends=True), change["content"].splitlines(keepends=True),
    fromfile=f"a/{path}", tofile=f"b/{path}",
))
```

В publish-запросе нет поля с новым кодом. Сервер выбирает содержимое из сохранённого предложения.

```python
proposal = session.get(FixProposal, data.proposal_id)
if not proposal or proposal.review_id != review.id:
    raise ResourceNotFound("Proposal not found in this review.")
changes = [change for change in proposal.changes if change["path"] in data.paths]
```

Код модели проходит через JSON-адаптер `complete_json`, у которого нет доступа к GitHub PAT и инструментам записи. Детерминированная функция `github.publish` получает только утверждённые изменения. У браузера отдельная политика переходов, у удалённого Browserless обязательна сетевая изоляция при соединении. Проверка DNS в FastAPI — предварительная проверка входного домена.

## Ошибки и ограничения

- `401` BitRate означает, что нужно войти. Недействительный или просроченный GitHub PAT возвращает отдельную ошибку GitHub в формате приложения. Чужие отчёты возвращают `404`.
- `409` означает изменившийся SHA, конфликт ветки или уже опубликованный набор изменений. При сдвиге исходной ветки нужен новый анализ.
- `422` означает неверный запрос, недопущенный файл или отсутствие согласия. `429` означает лимит. Ошибка внешнего сервиса или некорректный JSON отображаются без ответа провайдера и без ключей.
- После частичного сбоя интерфейс показывает имя созданной ветки, если это подтверждено. Повторите публикацию с тем же набором файлов. BitRate проверяет дерево и не перезаписывает чужую ветку.
- Лимит репозитория: 15 файлов, 40 000 UTF-8 байт суммарно, 12 000 байт на файл, дерево до 3 000 записей. Эвристика секретов может давать ложные срабатывания или пропуски.
- AI может ошибиться. Синтаксическая проверка Python не гарантирует корректность поведения. Правила репозитория, права токена и квоты провайдера могут остановить публикацию. Слияние делает команда в GitHub.
- Live Review принимает публичные страницы одного origin, без query, нестандартных портов, cookies и авторизации. Снимки ограничены двумя секциями на размер, DOM ограничен. Точные коэффициенты контраста и показатели скорости не вычисляются. Необходим выделенный Browserless с проверенной изоляцией всех исходящих соединений.
- Отчёт об исходниках не подтверждает вид сайта. Сравнение после нового деплоя выполняется повторным запуском Live Website Review.

## 20 вопросов для защиты

| # | Question | Short answer in English | Пояснение по-русски |
| --- | --- | --- | --- |
| 1 | What did you add? | Repository AutoFix and Live Website Review. | Один сценарий готовит PR, второй проверяет развёрнутые страницы. |
| 2 | What is a GitHub PAT? | A scoped credential for GitHub API requests. | Доступ ограничивается репозиторием, правами и сроком. |
| 3 | What permissions are required? | Contents and Pull requests need write access. Metadata is read-only. | Чтение нужно для анализа, запись — для отдельной ветки и PR. |
| 4 | Where do you keep the PAT? | In browser memory for the current page session. | Он пропадает при обновлении и не сохраняется в БД. |
| 5 | Where are AI and browser API keys kept? | In server-side environment variables. | Браузер их не получает. |
| 6 | What is a REST API? | It exposes resources through HTTP requests. | FastAPI и GitHub используют методы GET и POST. |
| 7 | Which repository files are reviewed? | Only selected eligible files from a pinned commit. | В отчёте можно открыть списки проверенных и пропущенных файлов. |
| 8 | What is a commit SHA? | An identifier for a specific Git commit. | SHA связывает отчёт с версией исходников. |
| 9 | What is a branch? | A named reference to a commit. | Отдельная ветка изолирует предложенный снимок. |
| 10 | What is a pull request? | A request to review and merge branch changes. | В GitHub можно прокомментировать изменения перед слиянием. |
| 11 | What does the diff show? | Added, removed, and surrounding lines. | Diff помогает быстро увидеть затронутые места. |
| 12 | What does human-in-the-loop mean? | A person reviews and approves selected edits. | Требуется отметить файлы и подтвердить действие. |
| 13 | How do you validate AI output? | Pydantic checks JSON, then Python checks paths, finding IDs, size and syntax. | Для Python вызывается `ast.parse`, код не запускается. |
| 14 | Can the AI publish code? | The model returns JSON. Server code publishes after approval. | В AI-запросе нет PAT и функций GitHub. |
| 15 | What binds approval to the diff? | The request names a stored proposal and exact file paths. | Содержимое подставляется из БД на сервере. |
| 16 | How do you prevent cross-account access? | JWT authentication and a project owner check. | Запрос отчёта выполняется с условием на владельца проекта. |
| 17 | Which database tables changed? | We added reviews and fix proposals. | Они связаны внешними ключами и удаляются вместе с проектом. |
| 18 | How do you recover from a partial publish? | Retry the same selection. BitRate verifies the branch and checks for a PR. | Коммит проверяется по дереву и родителю. |
| 19 | How do you render safely? | A verified remote browser captures public pages with bounded navigation. | URL и DNS проверяются локально, а соединения проверяет удалённая сеть. |
| 20 | What do website findings prove? | They describe the saved captures and available DOM evidence. | Изменения на сайте проверяются только после деплоя новым захватом. |

## Демо на 2–3 минуты

- **0:00–0:25.** Войти, открыть тестовый проект, показать три сценария и ссылку на ручной дизайн-аудит.
- **0:25–0:50.** Подключить контролируемый учебный репозиторий короткоживущим PAT. Показать ветку, SHA и исключённые файлы. Выбрать два маленьких файла.
- **0:50–1:30.** Открыть подготовленный отчёт, показать конкретную строку и сгенерировать исправление. Показать сохранённый diff, «до/после» и статус разбора Python.
- **1:30–2:05.** Одобрить один файл и нажать **Approve & Create PR**. Открыть GitHub PR, показать одну ветку, один коммит и выбранный файл. Не сливать PR во время демо.
- **2:05–2:45.** Открыть сохранённый Live Website Review и сравнить desktop с mobile. Показать измеренную ширину документа, визуальное замечание и кнопку связи с GitHub. Для живого захвата заранее  проверить Browserless и DeepSeek.

Если провайдер недоступен во время защиты, покажите сохранённый отчёт и фактический статус сервиса. Не выдавайте имитацию из тестов за внешний PR.
