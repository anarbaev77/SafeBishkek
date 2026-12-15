# Проверка модуля базы данных SafeBishkek — Issue #6 (v1.1)

Дата актуализации: 16 декабря 2026 (Asia/Bishkek).

## Итог проверки на реальном PostgreSQL/PostGIS

**31 passed, 0 failed, 11 warnings in 3.84s.**

Проверка выполнена на компьютере разработчика в Windows с использованием
Docker Desktop. PostgreSQL/PostGIS работает в контейнере, а Python-тесты
запускались в отдельном Linux-контейнере `python:3.14-slim`.

| Проверка | Результат |
| --- | --- |
| PostgreSQL 16 / PostGIS 3.7 | Контейнер `postgis/postgis:16-3.7` в состоянии `healthy`; `SELECT PostGIS_Version()` вернул `3.7 USE_GEOS=1 USE_PROJ=1 USE_STATS=1` |
| Alembic | `upgrade head` завершился успешно; применена миграция `0001_safebishkek` |
| Схема базы | Подтверждено наличие пяти таблиц: `hazards`, `reports`, `moderation_log`, `road_segments`, `segment_risk` |
| Логика репозитория (`tests/test_db.py`) | 23 passed |
| Интеграционные проверки PostgreSQL/PostGIS (`tests/test_db_postgis.py`) | 8 passed |
| Все тесты вместе | **31 passed, 0 failed, 11 warnings in 3.84s** |
| Ревью совместимости с Backend API v1.2 | Бэкенд-разработчик сообщил об отсутствии блокирующих замечаний и одобрил PR #21 |
| Полноценная интеграция FastAPI + PostGIS и E2E | **Не выполнена**; запланирована совместно с бэкенд-разработчиком |

### Подтверждение миграции

В логе Alembic:

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_safebishkek, Initial PostgreSQL/PostGIS schema for SafeBishkek Issue #6.
```

### Команда полного тестирования

Команда запускалась в PowerShell из распакованной тестовой папки `backend`
после старта контейнера `backend-db-1` и настройки локального `.env`:

```powershell
docker run --rm --network container:backend-db-1 --env-file .env -v "${PWD}:/app" -w /app python:3.14-slim sh -c 'pip install -q --no-cache-dir -r requirements-db-test.txt pydantic && TEST_DATABASE_URL="$DATABASE_URL" python -m pytest tests -q -rs'
```

Фактический итог:

```text
...............................                                          [100%]
31 passed, 11 warnings in 3.84s
```

Все 11 предупреждений относятся к устаревающему способу разбора
`prepend_sys_path` в конфигурации Alembic:

```text
DeprecationWarning: No path_separator found in configuration; falling back to legacy splitting on spaces, commas, and colons for prepend_sys_path. Consider adding path_separator=os to Alembic config.
```

Это **не ошибки тестов**. Предупреждение можно устранить отдельной правкой
`alembic.ini` (`path_separator = os`) с повторной проверкой миграций.

## Покрытие модульных тестов (23)

- Создание `pending` с UUID, координатами и сроками действия.
- Поиск дубликатов по категории, радиусу и времени.
- Исключение `pending`, `rejected`, `expired` и `demo` из публичных и маршрутизируемых данных согласно текущей политике.
- Подтверждение и отклонение, история аудита, неизвестный ID и конфликт статусов.
- Идемпотентность повторной модерации и обновление/очистка `expires_at`.
- Сигнал `routing_data_updated` при изменении маршрутизируемого набора опасностей.
- Коммит между сессиями и откат при ошибке.

Модульные проверки используют SQLite без пространственных функций PostGIS;
для настоящей геометрии и блокировок проведены отдельные интеграционные тесты.

## Покрытие интеграционных тестов PostgreSQL/PostGIS (8)

- Миграция и наличие пяти прикладных таблиц.
- `Point(lon, lat)`, SRID 4326 и обновление генерируемой геометрии.
- Пространственные GiST-индексы.
- Коммит и откат между отдельными физическими подключениями.
- Жизненный цикл опасностей, аудит, границы `expires_at`.
- Ограничения `CHECK` и `FOREIGN KEY`.
- Конкурентные запросы и транзакционная advisory-блокировка при защите от дубликатов.
- Согласованность Alembic и повторяемость миграций внутри тестовой схемы.

## Ранее выполненная предварительная проверка без PostgreSQL

В исходной среде подготовки патча реальная БД была недоступна. Тогда
получили `23 passed, 8 skipped, 1 warning in 0.85s`; провели проверку
компиляции Python, генерации PostgreSQL SQL и ORM DDL, а также
контроль целостности исходных файлов. **Этот результат теперь дополнен
успешным запуском всех 31 теста на настоящем PostGIS**.

Исходные контрольные суммы, сохранённые при подготовке пакета:

- Архив Backend SHA-256: `ce016ba5ea8eb3b0c4c29dcaf24776b1c098fbbb3cfe7764e841a41f95f01e57`.
- Пакет #6 v1.0 SHA-256: `9f7a18ff93b872e5ef6e3bc2bba75bbf522194ce7631fc64b1b9808972d86514`.
- Миграция 0001 SHA-256: `e737fb28c78ccf51b1ffdf1db1c965eed7dfeef971889c2cdc71382ba08112f1`.

## Что остаётся до полной интеграционной приёмки

1. Согласовать с Backend API v1.2 семантику `routing_data_updated`, `expires_at` и чтения текущего времени после ожидания блокировок БД.
2. Выполнить совместные FastAPI + PostgreSQL/PostGIS + маршрутизатор E2E-тесты на согласованных GIS-данных.
3. Убедиться, что секреты `.env` не попадают в репозиторий.

**Итог:** модуль базы и его миграции подтверждены настоящими интеграционными
тестами; это не означает, что весь продукт или объединённый API уже прошёл E2E.
