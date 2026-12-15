# Проверка #6 на Windows: PostgreSQL/PostGIS

## Что проверяет этот пакет

Пакет проверяет хранилище, миграцию, геометрию, ограничения, транзакции и
конкурирующие записи. Полный API из задачи #4 и его Swagger проверяются отдельно.
БД должна работать на вашем компьютере. Docker здесь — способ запустить её.

Нужны Python 3.11+, Docker Desktop с Docker Compose, актуальные `config.py` и
`schemas.py` из архива бэкендера. Не заменяйте ими его более свежие правки.
Если в вашей копии репозитория этих файлов ещё нет, выполняйте проверку во
временной папке с присланным Backend, добавив к нему файлы этого пакета.

## 1. Проверить Docker

Откройте Docker Desktop, дождитесь запуска. В Windows CMD выполните:

```bat
docker --version
docker compose version
docker info
```

Первые две команды показывают наличие клиента; `docker info` проверяет связь
с запущенным Docker. Если команда не найдена или сервер недоступен, сначала
нужно установить/запустить Docker Desktop. Данные БД на этом шаге не создаются.

## 2. Подготовить рабочую копию

Папки `db/`, `alembic/`, `tests/` и файлы пакета должны оказаться непосредственно
в `backend/`, рядом с `config.py` и `schemas.py`. Избегайте `backend/backend/`.
Активируйте используемое бэкендером виртуальное окружение. Если это отдельная
временная копия без окружения, создайте его:

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-db-test.txt
python -m pip install "pydantic>=2,<3"
```

Команды выполняются из `backend/`. Pydantic нужен для схем присланного Backend;
в его основном окружении уже должен быть установлен. FastAPI и прочие
зависимости API устанавливаются по инструкции бэкендера, когда проверяется #4.

## 3. Настроить локальную БД

В существующий `backend/.env` добавьте две строки из `.env.db.example`.
Сохраните остальные настройки. Вместо примерного пароля укажите один и тот же
локальный пароль в `POSTGRES_PASSWORD` и в `DATABASE_URL`. Для простого примера
берите буквы, цифры и дефис; специальные символы в URL требуют кодирования.
Файл `.env` не коммитится.

Запустите контейнер:

```bat
docker compose -f docker-compose.db.yml up -d
docker compose -f docker-compose.db.yml ps
```

Дождитесь состояния `healthy`. БД доступна только на `127.0.0.1:5432`.
Используется именованный том; обычная остановка контейнера сохраняет данные.
Если порт 5432 занят уже установленной БД, сначала согласуйте другой порт и
одинаково исправьте Compose и DATABASE_URL.

## 4. Применить миграцию

```bat
python -m alembic -c alembic.ini upgrade head
python -m alembic -c alembic.ini current
python -m alembic -c alembic.ini check
```

Ожидается ревизия `0001_safebishkek`, а проверка схемы не должна предлагать
изменения. Первоначальная миграция пакета 1.1 совпадает с 1.0: если она уже
применена, обычный `upgrade head` не должен пересоздавать таблицы.

При ошибке остановитесь на ней и сохраните полный traceback. Не пытайтесь
обходить её через `stamp`, ручное удаление таблиц или удаление тома Docker.

## 5. Запустить проверки

Сначала быстрые проверки логики:

```bat
python -m pytest tests/test_db.py -q
```

Затем явно выберите локальную тестовую БД. Следующая CMD-команда читает
DATABASE_URL через конфигурацию приложения и записывает его в переменную
TEST_DATABASE_URL только для этой командной строки; адрес не выводится:

```bat
for /f "delims=" %U in ('python -c "from config import settings; print(settings.database_url)"') do @set "TEST_DATABASE_URL=%U"
python -m pytest tests/test_db_postgis.py -q -rs
```

Это синтаксис для CMD. Для PowerShell используйте:

```powershell
$env:TEST_DATABASE_URL = python -c "from config import settings; print(settings.database_url)"
python -m pytest tests/test_db_postgis.py -q -rs
```

Используйте только локальную БД для разработки. Тесты создают временные схемы
`sb_test_<uuid>` и удаляют только их; ваши таблицы и расширение PostGIS остаются.
PostGIS уже должен быть установлен в выбранной БД. Прав на создание схемы
должно хватать; локальный пользователь контейнера ими располагает.

Ожидается `8 passed`. `8 skipped` означает, что TEST_DATABASE_URL не задана,
а не успешную проверку PostgreSQL. При любом `failed` задача #6 не принимается
по этой проверке до разбора причины.

## 6. Проверить с бэкендером

После подключения #4 пройти через настоящий API: создать pending → убедиться,
что запись скрыта → подтвердить модератором → проверить публичный список и
следующий расчёт маршрута → перезапустить API и убедиться, что запись осталась.

Оформить PR с файлами #6 и отчётом тестов, получить ревью и выполнить merge.
Для приёмки нужны результаты реального PostGIS и согласованной интеграции;
переданный ZIP сам по себе не означает статус Done.

## Официальные справочные материалы

- [Docker Desktop для Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Образы PostgreSQL/PostGIS](https://github.com/postgis/docker-postgis)
- [Alembic: проверка миграций](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
- [PostgreSQL: транзакционные advisory locks](https://www.postgresql.org/docs/16/explicit-locking.html#ADVISORY-LOCKS)
