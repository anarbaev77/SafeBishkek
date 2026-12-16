# SafeBishkek Backend API v1.2

**AIU Hackathon — Smart City Safety Navigation**

Backend-сервис SafeBishkek обеспечивает REST API для безопасной пешеходной навигации по Бишкеку, поиска городских объектов, обработки пользовательских сообщений об опасностях и получения данных окружающей среды.

## 1. Основные возможности

- Shortest — кратчайший доступный пешеходный маршрут.
- Safer — альтернативный маршрут с меньшим расчётным риском.
- Поиск городских объектов.
- Получение и отправка сообщений об опасностях.
- Модерация пользовательских сообщений.
- PostgreSQL / PostGIS для постоянного хранения данных.
- GIS-фильтрация и проверка зоны обслуживания.
- Получение данных погоды и качества воздуха.

## 2. Технологический стек

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic
- SQLAlchemy
- PostgreSQL 16
- PostGIS 3.7
- Alembic
- Shapely
- OpenStreetMap
- GeoJSON

## 3. Структура проекта

```text
SafeBishkek/
├── .github/
│   └── workflows/
│       └── backend-db-tests.yml
├── Data/
│   └── processed/
│       └── service_area.geojson
├── backend/
│   ├── alembic/
│   ├── db/
│   ├── tests/
│   ├── main.py
│   ├── router.py
│   ├── routing.py
│   ├── schemas.py
│   ├── config.py
│   ├── errors.py
│   ├── requirements.txt
│   ├── requirements-db.txt
│   ├── requirements-dev.txt
│   ├── requirements-db-test.txt
│   └── .env.example
└── GIS documentation
```

GIS-файлы загружаются из отдельного опубликованного GIS Release и не хранятся непосредственно в основном Git-репозитории.

## 4. Требования

Для локального запуска необходимы:

- Python 3.12;
- Docker Desktop с Docker Compose;
- Git;
- доступ к GIS Release v1.0.0;
- свободный локальный порт 5432.

## 5. Установка из чистого клона

Клонировать проект:

```powershell
git clone https://github.com/anarbaev77/SafeBishkek.git
cd SafeBishkek
```

### 5.1. Установка Python-зависимостей

```powershell
cd backend
py -m pip install -r requirements.txt
py -m pip install -r requirements-db.txt
```

### 5.2. Настройка окружения

Создать локальный `.env`:

```powershell
Copy-Item .env.example .env
```

Открыть `.env`:

```powershell
notepad .env
```

Настроить необходимые параметры:

```dotenv
DATABASE_URL=postgresql+psycopg://safebishkek:YOUR_PASSWORD@127.0.0.1:5432/safebishkek
POSTGRES_PASSWORD=YOUR_PASSWORD
MODERATOR_TOKEN=YOUR_LOCAL_SECRET
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
GRAPH_PATH=graph_bishkek.json
PLACES_PATH=places_clean.json
SERVICE_AREA_PATH=../Data/processed/service_area.geojson
```
Дополнительные параметры PostgreSQL предоставляются в
`backend/.env.db.example`.

При настройке чистого клона необходимо перенести
`POSTGRES_PASSWORD` и `DATABASE_URL` из этого файла
в существующий `backend/.env`, не перезаписывая его.


Использовать собственный локальный пароль вместо `YOUR_PASSWORD`. Пароль в `DATABASE_URL` должен совпадать с `POSTGRES_PASSWORD`.

Не публиковать `.env`, реальные пароли и токены в Git.

### 5.3. Запуск PostgreSQL / PostGIS

Все команды этого раздела выполняются из папки `backend`.

Запустить PostgreSQL / PostGIS:

```powershell
docker compose -f docker-compose.db.yml up -d
```

Проверить состояние базы:

```powershell
docker compose -f docker-compose.db.yml ps
```

Дождаться состояния `healthy`.

После запуска базы перейти в корень репозитория:

```powershell
cd ..
```

### 5.4. Загрузка GIS-ресурсов

Официальный согласованный GIS Release v1.0.0:

https://github.com/anarbaev77/SafeBishkek-GIS-Data/releases/download/v1.0.0/safebishkek-gis-v1.zip

Загрузка и распаковка выполняются из корня репозитория.

```powershell
$zip = "$env:TEMP\safebishkek-gis-v1.zip"

Invoke-WebRequest `
  -Uri "https://github.com/anarbaev77/SafeBishkek-GIS-Data/releases/download/v1.0.0/safebishkek-gis-v1.zip" `
  -OutFile $zip

Expand-Archive -Path $zip -DestinationPath . -Force
```

После распаковки должны существовать:

```text
backend/graph_bishkek.json
backend/places_clean.json
Data/processed/service_area.geojson
OSM_ATTRIBUTION_AND_LICENSE.md
```

После загрузки GIS-ресурсов вернуться в папку `backend`:

```powershell
cd backend
```

Пути, используемые Backend:

| Переменная | Значение |
|---|---|
| GRAPH_PATH | graph_bishkek.json |
| PLACES_PATH | places_clean.json |
| SERVICE_AREA_PATH | ../Data/processed/service_area.geojson |

На Render загрузка и распаковка GIS Release v1.0.0 выполняются существующей Build Command. Создавать дополнительный механизм загрузки не требуется.

### 5.5. Миграции базы данных

Из папки `backend`:

```powershell
py -m alembic upgrade head
```

Эта команда применяет актуальную схему PostgreSQL/PostGIS.

### 5.6. Запуск FastAPI

Из папки `backend`:

```powershell
py -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Локальные адреса:

- API: http://127.0.0.1:8000/api
- Swagger: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI: http://127.0.0.1:8000/openapi.json

## 6. Render Deployment

Production API:

https://safebishkek-api.onrender.com

Render использует существующие проверенные команды.

### Build Command

```bash
pip install -r backend/requirements.txt -r backend/requirements-db.txt && curl -fL --retry 3 https://github.com/anarbaev77/SafeBishkek-GIS-Data/releases/download/v1.0.0/safebishkek-gis-v1.zip -o /tmp/safebishkek-gis.zip && python -m zipfile -e /tmp/safebishkek-gis.zip . && test -s backend/graph_bishkek.json && test -s backend/places_clean.json && test -s Data/processed/service_area.geojson
```

### Start Command

```bash
cd backend && python -m alembic upgrade head && python -m uvicorn main:app --host 0.0.0.0 --port "$PORT"
```

Root Directory: repository root (empty setting).

GIS Release is downloaded during the build. GIS source files are not committed to the main repository.

## 7. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Service and database health |
| GET | /api/places/search | Search places |
| GET | /api/routes | Calculate Shortest and Safer |
| GET | /api/hazards | Public approved hazards |
| POST | /api/hazards | Submit a hazard |
| GET | /api/moderation/hazards | Moderation queue |
| PATCH | /api/hazards/{id}/moderate | Moderate a hazard |
| GET | /api/environment | Environmental data |

Full API contract: `docs/API_CONTRACT_v1.2.md`.

## 8. Routing

The routing engine calculates:

- Shortest — shortest available route in the pedestrian graph.
- Safer — alternative route with lower preliminary risk.

Routing constraints:

- Safer distance must not exceed 1.5 times Shortest distance.
- Safer must have strictly lower calculated risk.
- Blocked and excluded edges are not used.
- If no qualifying alternative exists, Safer is unavailable.
- `trunk` and `trunk_link` roads are excluded from pedestrian routing.

Risk score ranges from 0 to 100. Higher values indicate greater estimated risk.

Confirmed, active and applicable hazards may influence subsequent route calculations.

## 9. Hazard Moderation

Hazard statuses:

- `pending` — awaiting moderator review.
- `approved` — approved by a moderator.
- `rejected` — rejected by a moderator.

New user submissions receive `pending` status.

Only applicable approved and active hazards affect normal public routing.

Moderator operations require:

```http
Authorization: Bearer <MODERATOR_TOKEN>
```

Hazard persistence and moderation history use PostgreSQL/PostGIS.

Synthetic test hazards and demonstration fixtures are for isolated testing only. They must never be imported or presented as real user-submitted hazards.

## 10. Database

Database technology:

- PostgreSQL 16;
- PostGIS 3.7;
- SQLAlchemy;
- Alembic.

Main database entities include:

- hazards;
- reports;
- moderation_log;
- road_segments;
- segment_risk.

The initial database schema is defined in:

```text
backend/alembic/versions/0001_create_safebishkek_tables.py
```

Apply migrations with:

```powershell
py -m alembic upgrade head
```

## 11. GIS Data Attribution and Limitations

GIS source:

SafeBishkek GIS Release v1.0.0.

OpenStreetMap contributors:

https://www.openstreetmap.org/copyright

License:

Open Database License (ODbL) 1.0:

https://opendatacommons.org/licenses/odbl/1-0/

Preserve `OSM_ATTRIBUTION_AND_LICENSE.md` when redistributing GIS data.

Public interactive maps must visibly credit:

© OpenStreetMap contributors

with a link to the copyright information.

### Current GIS limitations

- The graph contains 105,239 nodes and 124,668 source edges.
- The current backend excludes 695 `trunk` / `trunk_link` edges.
- The filtered graph contains 79 connected components.
- The largest component contains 101,401 nodes (96.35% of all source nodes).
- Service Area is an approximate operational coverage polygon, not an official administrative boundary.
- Lighting and sidewalk metadata are incomplete.
- Detailed original edge geometries and pedestrian access metadata are unavailable for many source edges.
- Separate connected components may not have routes between them.
- Endpoint snapping and graph coverage are checked by the backend.

Unknown infrastructure attributes must not be interpreted as confirmed absence.

## 12. Risk Model and Environmental Data

Risk scores are preliminary algorithmic estimates, not measured probabilities of injury.

The current model has incomplete source attributes and limited coverage.

Environmental data are model-based snapshots, not live measurements on every street.

Temperature alone does not confirm ice or slippery pavement.

The application must not describe any route as guaranteed safe.

## 13. Demonstration Data

Demonstration and synthetic test data are used to validate:

- route recalculation;
- hazard penalties;
- API responses;
- moderation workflows;
- expected routing behaviour.

Synthetic fixtures must remain separate from real user reports and production hazard records.

Do not automatically import demonstration hazards into the production database.

## 14. Testing and Validation

GitHub Actions workflow:

```text
.github/workflows/backend-db-tests.yml
```

Accepted database test results:

- Database unit tests: 23 passed.
- PostgreSQL/PostGIS tests: 8 passed.
- Total: 31 passed.

Additional accepted validation:

- Backend / Frontend API integration E2E.
- Hazard submission and moderation.
- GIS Release v1.0.0 validation.
- Four routing control pairs reviewed by the Team Lead.
- `trunk` / `trunk_link` filtering.
- Safer distance and preliminary risk constraints.

Warnings that do not affect MVP test results are documented separately.

## 15. Security

- Keep `.env` outside Git.
- Never expose `DATABASE_URL` credentials.
- Never expose `MODERATOR_TOKEN`.
- Never put moderator credentials in frontend configuration.
- Use HTTPS for public deployment.
- Keep moderator endpoints protected.
- Do not treat synthetic test data as real incidents.

## 16. Version and Project Status

SafeBishkek Backend API v1.2.0.

Backend functionality, PostgreSQL/PostGIS integration and database CI have been accepted by the Team Lead.

Final release is subject to Pull Request review, merge into `main`, controlled Render deployment and production smoke testing.