# Публикация BitRate: Vercel + Neon

Frontend и FastAPI публикуются одним Vercel-проектом. PostgreSQL работает отдельно в Neon.
Браузер отправляет запросы на тот же домен, поэтому отдельные CORS-настройки не нужны.
Публичный адрес приложения — [bitrate-chi.vercel.app](https://bitrate-chi.vercel.app/).

## 1. Создать PostgreSQL

В [Neon Console](https://console.neon.tech/) создайте проект `bitrate`, PostgreSQL 17,
базу `bitrate`. Выберите доступный бесплатный план, если он подходит вашему аккаунту;
платный тариф для проекта автоматически подключать не нужно. Регион БД и Vercel желательно выбрать близкими.

В Connect скопируйте PostgreSQL connection string. Для приложения используйте pooled URL
(hostname содержит `-pooler`); сохраните `sslmode=require`. Для миграций используйте direct URL
из того же окна с выключенным pooling. Эти строки содержат пароль: не публикуйте их в README,
Git или сообщениях. Скопируйте их непосредственно в нужные environment variables.

## 2. Применить миграции

Установите зависимости из `requirements.txt` в локальное Python-окружение.
Команда ниже работает из корня репозитория и запрашивает URL скрытым вводом, не сохраняя его в истории shell:

```bash
python -c 'import getpass, os, subprocess, sys; env = dict(os.environ, MIGRATION_DATABASE_URL=getpass.getpass("Neon direct PostgreSQL URL: ")); subprocess.run([sys.executable, "scripts/migrate.py"], env=env, check=True)'
```

`scripts/migrate.py` применит `0001 → 0002 → 0003 → 0004` из чистого checkout и сравнит итоговую схему с SQLAlchemy.
Он использует `MIGRATION_DATABASE_URL`, если задана, иначе `DATABASE_URL` из окружения или `.env`.
Убедитесь, что выбрана именно новая база BitRate. Старые локальные данные автоматически в Neon не копируются.
**Никогда не направляйте тесты на рабочую базу**: pytest очищает отдельную базу с суффиксом `_test`.

Миграции намеренно не запускаются при каждом холодном старте Vercel Function.
Для будущего изменения схемы применяйте проверенную миграцию перед публикацией соответствующей версии приложения.

## 3. Импортировать GitHub-репозиторий в Vercel

В Vercel: Add New Project → импорт `dec1de0/web-programming-project`.
Root Directory — корень этого репозитория (`.`), **не `app`**. Локально репозиторий лежит
внутри папки `BitRate/web-programming-project`, но в GitHub внешней папки `BitRate` нет.

Framework Preset — FastAPI. Python entrypoint — `app.main:app`.
`vercel.json`, `pyproject.toml` и `.python-version` уже задают runtime и лимит функции 120 секунд.
Не задавайте `uvicorn` в Build Command: это сервер для локального запуска, а не сборка.
Frontend не требует npm-сборки; его файлы лежат в `app/web/assets`.

Добавьте в Settings → Environment Variables для Production:

| Variable | Значение |
|---|---|
| `DATABASE_URL` | Pooled PostgreSQL URL новой базы Neon с SSL |
| `JWT_SECRET_KEY` | Новый случайный секрет, минимум 32 байта |
| `DEEPSEEK_API_KEY` | Ваш ключ DeepSeek; только на сервере |
| `DEEPSEEK_MODEL` | `deepseek-flash` |
| `DEEPSEEK_VISION_MODEL` | `deepseek-flash` |

Генерация JWT-секрета: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Без DeepSeek-ключа приложение работает в basic-режиме. Секреты не должны иметь публичный frontend-префикс.
`TEST_DATABASE_URL` на Vercel не нужен. Preview deployments следует подключать к отдельной ветке/базе Neon,
чтобы проверка новых изменений не меняла production-данные.

Нажмите Deploy после настройки окружения и миграций. Изменение переменных окружения требует Redeploy.
Локальный `.env` не загружается на Vercel, его исключает `.vercelignore`.

## 4. Проверить опубликованное приложение

1. `/health` возвращает 200; после выпуска AutoFix `/ready` возвращает 200, `database=connected`, `schema=0004`.
   Проверьте оценки 0–5 в новом и ранее сохранённом отчётах. Схемы `0004` достаточно, потому что перевод сохранённых значений выполняется при выдаче. [Формула и критерии](../README.md#checks-and-scores).
2. Откройте `/`, зарегистрируйтесь и войдите. В `/docs` проверьте регистрацию, вход и Authorize.
3. Создайте проект, выполните basic-аудит Python и design-аудит, откройте отчёт.
4. С корректным ключом выполните AI-аудит небольшого кода и AI-аудит скриншота.
5. Обновите страницу: проект, отчёт и закрытое замечание должны остаться.
6. В другом аккаунте чужой отчёт недоступен; без токена API возвращает 401.
7. В отдельном учебном GitHub-репозитории пройдите AutoFix от подключения до настоящего PR. Проверьте выбранные файлы и ветку.
8. После настройки Browserless захватите публичную тестовую страницу. Проверьте обе ширины и сохранённый отчёт. Затем подтвердите связь с учебным GitHub-репозиторием.

## Live Website Review

Используйте выделенный Browserless fleet с доступом к REST `/function`. Скрипт захвата использует Puppeteer, чтобы получить снимки и DOM за один вызов на размер экрана. Для развёртывания в Vercel локальный Chromium не нужен.

Согласуйте с владельцем fleet блокировку соединений с loopback, частными, зарезервированными, link-local и metadata-адресами на сетевом уровне. Проверьте защиту при каждом соединении, включая перенаправления, DNS rebinding, запросы подресурсов и отдельные браузерные процессы. Отключите доступ к внутренним сетям и сохранённым браузерным сессиям. Проверка DNS в BitRate выполняется перед отправкой URL, а конечную проверку соединений выполняет изолированная сеть Browserless.

| Переменная | Значение |
|---|---|
| `BROWSERLESS_API_KEY` | Серверный токен выделенного fleet |
| `BROWSERLESS_HOST` | Хост из панели Browserless, например `chrome.browserless.io`, без схемы и пути |
| `BROWSERLESS_PUBLIC_EGRESS_VERIFIED` | `true` после проверки сетевой политики выбранного fleet |
| `DEEPSEEK_VISION_MODEL` | `deepseek-flash` с image input в Chat Completions |

При отсутствии этих настроек Live Website Review возвращает ошибку и предлагает загрузить снимок вручную. Проверяйте настройки и тестовый сайт перед выпуском. [Browserless Function API](https://docs.browserless.io/rest-apis/function) · [Browserless Enterprise](https://docs.browserless.io/enterprise/overview) · [DeepSeek Vision](https://api-docs.deepseek.com/guides/vision)

Отправлять в Moodle нужно ссылку GitHub; ссылка приложения должна быть в README.

## Если не работает

- `/health` работает, `/ready` даёт 503: проверьте Neon URL, SSL и миграции.
- Startup error про JWT: задайте `JWT_SECRET_KEY` и повторите deploy.
- AI 503: ключ отсутствует, недействителен или нет доступа/баланса у провайдера.
- AI 502: таймаут, ошибка провайдера или ответ не прошёл проверку JSON. Ошибочный отчёт не сохраняется.
- AI 429: уже идёт анализ, достигнут лимит сохранённых аудитов либо лимит DeepSeek.
- После перезапуска с новым JWT-секретом: войдите заново, прежние токены больше не действительны.
- На главной 404: проверьте root directory и FastAPI framework preset.

Официальные источники: [FastAPI на Vercel](https://vercel.com/docs/frameworks/backend/fastapi),
[Postgres для Vercel](https://vercel.com/docs/postgres),
[DeepSeek Vision](https://api-docs.deepseek.com/guides/vision/),
[DeepSeek JSON mode](https://api-docs.deepseek.com/guides/json_mode/).
