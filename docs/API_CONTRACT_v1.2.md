# SafeBishkek — API Contract v1.2

Статус: предлагаемый единый контракт для согласования Backend, Frontend и Team Lead/GIS/ML. Не является подтверждением реализации. Заменяет предыдущие черновики после согласования. Изменения после согласования — только совместно.

## 1. Общие правила

- Base URL: `http://localhost:8000/api` (локальная разработка; адрес развёртывания согласовать). Frontend: `VITE_API_URL=http://localhost:8000/api`. Не добавлять `/api` повторно.
- JSON UTF-8, WGS84. Обычные координаты `lat`, `lon`; GeoJSON — `[lon, lat]`. Leaflet GeoJSON принимает исходный порядок, ручной Polyline — `[lat, lon]`.
- Даты ISO 8601 с часовым поясом, предпочтительно UTC. Расстояния в метрах, время в секундах. UI переводит в км и минуты.
- Все поля в примерах обязательны, если явно не указано иное. Числа — JSON number, ID опасности — UUID string. Неизвестные значения — null, не ноль.
- Swagger `/docs`, OpenAPI `/openapi.json`. CORS: явно разрешить адрес фронтенда (локально обычно `http://localhost:5173`).

## 2. Эндпоинты

| Метод | Путь относительно /api | Доступ |
|---|---|---|
| GET | /health | публичный |
| GET | /places/search | публичный |
| GET | /routes | публичный |
| GET | /hazards | публичный |
| POST | /hazards | публичный |
| GET | /moderation/hazards | модератор |
| PATCH | /hazards/{id}/moderate | модератор |
| GET | /environment | публичный |

### GET /health
200:
```json
{"status":"ok","db":"connected","service":"safebishkek-backend","version":"1.2.0"}
```
503 при недоступности обязательных ресурсов.

### GET /places/search
Query: `query` (string, 1–100 символов, после trim), `limit` (integer 1–50, default 10).
200:
```json
{"items":[{"id":"place_1","name":"Площадь Ала-Тоо","category":"square","lat":42.8759,"lon":74.6036}]}
```
Нет совпадений: `{"items":[]}`. Некорректные параметры: 400.

### GET /routes
Обязательные query: `from_lat`, `from_lon`, `to_lat`, `to_lon` (finite number; широта -90..90, долгота -180..180).
Пример: `/api/routes?from_lat=42.8750&from_lon=74.6035&to_lat=42.8560&to_lon=74.5950`.
200 (иллюстративные значения, геометрия сокращена; не результат запуска API):
```json
{
  "origin":{"lat":42.875,"lon":74.6035,"snapped_node_id":"101"},
  "destination":{"lat":42.856,"lon":74.595,"snapped_node_id":"889"},
  "shortest":{"distance_m":2821.9,"duration_sec":2116,"risk_score":29.3,"max_segment_risk":62,"risk_level":"moderate","data_coverage":0.68,"geometry":{"type":"LineString","coordinates":[[74.6035,42.875],[74.6000,42.865],[74.595,42.856]]},"warnings":[],"summary":"Кратчайший пешеходный маршрут"},
  "safer":{"distance_m":2927.6,"duration_sec":2196,"risk_score":16.2,"max_segment_risk":38,"risk_level":"low","data_coverage":0.74,"geometry":{"type":"LineString","coordinates":[[74.6035,42.875],[74.5980,42.866],[74.595,42.856]]},"warnings":[],"summary":"Маршрут с меньшим расчётным риском"},
  "safer_unavailable_reason":null
}
```
- `shortest` — минимум длины по доступному пешеходному графу; не обещание минимального времени. `safer` — объект той же схемы или null. `warnings`: string[], `summary`: string. ID узлов — строки.
- Исключить непроходимые и заблокированные сегменты из обоих путей. Длина safer <= 1.5 * shortest.distance_m; risk_score safer строго меньше shortest.risk_score. Сравнение до округления; UI не обещает гарантированную безопасность.
- Если подходящего кандидата нет: `safer:null`, `safer_unavailable_reason` = `no_safer_route_within_1_5x_distance` или `no_risk_reduction`. При наличии safer причина null. Не утверждать глобальное отсутствие альтернативы, если алгоритм проверяет лишь кандидатов.
- Точки дальше 500 м от ближайшего допустимого узла: 422 OUT_OF_GRAPH_COVERAGE (предлагаемый порог, GIS проверяет). Нет пути: 404 ROUTE_NOT_FOUND. Совпадающие привязанные узлы: 400 VALIDATION_ERROR.
- Полная геометрия реального пути обязательна. Origin/destination — входные точки, геометрия начинается/заканчивается на привязанных узлах. UI не рисует прямую как реальный путь. Время — оценка при скорости 4.8 км/ч (предлагаемая настройка).

### Метрики риска
- `risk_score`, `max_segment_risk`: number 0–100, выше — хуже. Средний риск взвешен по длине, максимум — по сегментам. `data_coverage`: number 0–1, взвешенная по длине доля известных применимых факторов; точная формула и веса утверждаются GIS/ML отдельно. Неизвестные теги не равны отсутствию инфраструктуры; понижают coverage.
- `risk_level`: low [0,25), moderate [25,50), high [50,75), critical [75,100]. Предварительные пороги, не статистическая вероятность травмы. UI использует метку сервера, не пересчитывает её. `max_segment_risk` сам по себе не содержит координат опасного сегмента.
- Формулы сегментного риска, веса, обработка демоданных и динамических опасностей — открытая задача GIS/ML; не выдавать примерные значения за измерения. До утверждения не заявлять готовность модели.

### GET /hazards
Query: `category` (необязательный enum ниже). Только approved и непросроченные записи; отсутствие совпадений — пустой items. Публичный запрос закрытого статуса — 403.
200:
```json
{"items":[{"id":"00000000-0000-4000-8000-000000000001","category":"lighting","severity":3,"status":"approved","source":"demo","description":"Демонстрационная запись","location":{"lat":42.871,"lon":74.602},"created_at":"2026-12-15T08:00:00Z","updated_at":"2026-12-15T08:05:00Z","expires_at":null}]}
```
Категории: `sidewalk`, `ice`, `air_quality`, `lighting`, `obstacle`. Строительство — obstacle. Severity integer 1–5. Status: pending/approved/rejected. Source: real/model/demo (real означает пользовательский/полевой источник, не автоматическую достоверность). expires_at nullable; при <= now исключить из публичной карты и маршрутов. Demo записи явно маркировать; учитывать в маршрутах только в изолированном демонстрационном режиме. Модельное загрязнение не выдавать за локальное подтверждённое событие.

### POST /hazards
Content-Type application/json. Тело:
```json
{"category":"obstacle","severity":3,"description":"Препятствие на тротуаре","location":{"lat":42.871,"lon":74.602}}
```
201: полный объект Hazard (схема выше), status pending, source real, ID и даты назначает сервер, expires_at null до модерации. Клиент не назначает status/source/id. Описание 3–500 символов после trim; координаты внутри согласованной зоны обслуживания Бишкека (точная граница определяется GIS, не считать bbox административной границей). Pending не влияет на маршруты. Дубликат той же категории в радиусе 50 м за 60 минут среди непросроченных pending/approved: 409. Лимит 10 POST в минуту на IP: 429. Параметры предложены для MVP.

### GET /moderation/hazards
Authorization: Bearer <token>. Query `status` (pending/approved/rejected, default pending). 200: `{"items":[...]}` с полными объектами Hazard, включая просроченные записи. Новый предлагаемый эндпоинт для очереди модерации.

### PATCH /hazards/{id}/moderate
Authorization: Bearer <token>. Тело:
```json
{"status":"approved","expires_at":"2026-12-16T08:00:00Z"}
```
status approved/rejected; expires_at необязательное, null — бессрочно, дата в будущем; при отсутствии сохранить текущее значение. Допустим переход из pending в approved/rejected; повтор того же статуса идемпотентен, конфликтующий переход — 409 INVALID_STATUS_TRANSITION. 200:
```json
{"hazard":{"id":"00000000-0000-4000-8000-000000000001","category":"obstacle","severity":3,"status":"approved","source":"real","description":"Препятствие на тротуаре","location":{"lat":42.871,"lon":74.602},"created_at":"2026-12-15T08:00:00Z","updated_at":"2026-12-15T08:05:00Z","expires_at":"2026-12-16T08:00:00Z"},"routing_data_updated":true}
```
Флаг true означает, что изменение доступно следующему запросу маршрутизации, не фоновый пересчёт всех путей; false при отсутствии изменения применимых данных. Токен только в серверном env, не в VITE_*, не в git и не в публичной сборке. Для MVP модератор вводит токен вручную в закрытом тестовом интерфейсе/Swagger; не сохранять в localStorage. При публичном развёртывании HTTPS.

### GET /environment
200 (иллюстративный снимок):
```json
{"temperature_c":-13,"pm25":26.4,"pm10":27.7,"valid_at":"2026-12-15T00:00:00+06:00","source":"Open-Meteo","data_type":"model","limitations":["Модельные сеточные данные, не измерения на конкретной улице","Температура сама по себе не подтверждает гололёд"]}
```
PM в мкг/м³. Числовые показатели могут быть null при отсутствии данных; valid_at nullable, если время неизвестно. Если источники имеют разное время, использовать отдельные поля `weather_valid_at` и `air_quality_valid_at` (необязательные). UI показывает время актуальности, не называет старый снимок текущим. 503 при полной недоступности данных.

## 3. Ошибки
Единая схема для всех ошибок, включая ошибки FastAPI:
```json
{"error":{"code":"VALIDATION_ERROR","message":"Некорректные параметры","details":{"field":"from_lat"},"request_id":"req_example"}}
```
`details` — объект или null; request_id — строка. UI ориентируется на code, показывает message безопасным текстом.

| HTTP | code |
|---|---|
| 400 | VALIDATION_ERROR |
| 401 | UNAUTHORIZED (нет/неверный токен) |
| 403 | FORBIDDEN (нет прав) |
| 404 | NOT_FOUND / ROUTE_NOT_FOUND |
| 409 | DUPLICATE_HAZARD / INVALID_STATUS_TRANSITION |
| 422 | OUT_OF_GRAPH_COVERAGE |
| 429 | RATE_LIMIT_EXCEEDED |
| 500 | INTERNAL_ERROR |
| 503 | SERVICE_UNAVAILABLE |

## 4. Интеграция и приёмка

Backend: реализовать схемы, обработчики ошибок, CORS, OpenAPI, README запуска, env DATABASE_URL, MODERATOR_TOKEN, CORS_ORIGINS и пути к данным; секреты не коммитить. Frontend: один API-клиент, убрать mock из реального режима, состояния loading/error/empty, отмена устаревших запросов, отображение null safer без выдуманного пути, перевод единиц, маркировка demo/model. GIS/ML: утвердить граф, веса, coverage, порог привязки, проверить ограничения и динамические опасности.

Порядок совместной проверки: health → hazards → routes → places → POST hazards → moderation → environment. Проверить Swagger и фактические ответы, затем UI. Согласовать контракт в PR до закрытия #8. Реализация и интеграционные тесты — отдельные результаты, не считать их выполненными по одному документу.

## 5. Решения, требующие подтверждения команды

Выбраны shortest вместо fastest, метры/секунды, approved вместо verified, UUID, вложенные координаты Hazard, /places/search, исходные пять категорий, единый Bearer, отдельная очередь модерации, routing_data_updated вместо recalculated_routes. Порог 500 м, скорость 4.8 км/ч, лимиты и пороги риска — предлагаемые настройки. Формула риска и граница обслуживания ещё не утверждены. Источник: предыдущий API Contract и присланная доработка v1.1; новые решения явно являются предложением, не описанием проверенного кода.
