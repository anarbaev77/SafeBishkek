from __future__ import annotations

import heapq
import json
import math

from datetime import datetime, timezone
from pathlib import Path

from config import settings
from errors import ApiError


EARTH_RADIUS_M = 6371000.0

MAX_SAFE_ROUTE_RATIO = settings.max_safe_route_ratio
WALKING_SPEED_MPS = settings.walk_speed_mps

# Предварительные настройки до завершения GIS #14.
HAZARD_RADIUS_M = 50.0
HAZARD_SEVERITY_WEIGHT = 8.0

RISK_MULTIPLIERS = (
    0.5,
    1.0,
    2.0,
    4.0,
    8.0,
)

EXCLUDED_HIGHWAYS = {
    "construction",
    "proposed",
    "raceway",
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
}


# ==================================================
# Вспомогательные функции
# ==================================================


def haversine_m(lat1, lon1, lat2, lon2):
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)

    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1)
        * math.cos(p2)
        * math.sin(dl / 2) ** 2
    )

    a = max(0.0, min(1.0, a))

    return (
        2
        * EARTH_RADIUS_M
        * math.asin(math.sqrt(a))
    )


def point_to_segment_distance_m(lat, lon, start_lat, start_lon, end_lat, end_lon):
    """Approximate point-to-segment distance in local metric coordinates."""
    scale = EARTH_RADIUS_M * math.pi / 180.0
    lon_scale = scale * math.cos(math.radians(lat))
    ax = (start_lon - lon) * lon_scale
    ay = (start_lat - lat) * scale
    bx = (end_lon - lon) * lon_scale
    by = (end_lat - lat) * scale
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0.0:
        return math.hypot(ax, ay)
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / length_sq))
    return math.hypot(ax + t * dx, ay + t * dy)


def clamp(value, minimum=0.0, maximum=100.0):
    return max(minimum, min(maximum, value))


def risk_level(score):
    if score < 25:
        return "low"

    if score < 50:
        return "moderate"

    if score < 75:
        return "high"

    return "critical"


# ==================================================
# Основной маршрутизатор
# ==================================================


class BishkekRouter:

    def __init__(self, graph_path=None):

        self.graph_path = Path(
            graph_path or settings.graph_path
        )

        if not self.graph_path.is_file():
            raise ApiError(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Граф маршрутизации недоступен",
            )

        try:
            with self.graph_path.open(
                "r",
                encoding="utf-8-sig",
            ) as file:
                graph = json.load(file)

            raw_nodes = graph["nodes"]
            raw_edges = graph["edges"]

        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:

            raise ApiError(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Не удалось загрузить граф",
            ) from exc

        self.nodes = {
            str(node["id"]): node
            for node in raw_nodes
        }

        self.adj = {
            node_id: []
            for node_id in self.nodes
        }

        self.edges = []

        for raw_edge in raw_edges:

            source = str(raw_edge["source"])
            target = str(raw_edge["target"])

            if source not in self.nodes:
                continue

            if target not in self.nodes:
                continue

            if not self._is_edge_passable(raw_edge):
                continue

            edge = dict(raw_edge)

            edge["length_m"] = float(
                edge["length_m"]
            )

            edge["_index"] = len(self.edges)

            self.edges.append(edge)

            self.adj[source].append(
                (target, edge)
            )

            self.adj[target].append(
                (source, edge)
            )

        self.active_nodes = [
            node_id
            for node_id, neighbours in self.adj.items()
            if neighbours
        ]

        if not self.active_nodes:

            raise ApiError(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message=(
                    "Граф не содержит доступных дорог"
                ),
            )

    # ==============================================
    # Проверка проходимости сегмента
    # ==============================================

    @staticmethod
    def _is_edge_passable(edge):

        highway = str(
            edge.get("highway", "")
        ).lower()

        if highway in EXCLUDED_HIGHWAYS:
            return False

        if edge.get("is_passable") is False:
            return False

        if edge.get("impassable") is True:
            return False

        if edge.get("blocked") is True:
            return False

        foot = str(
            edge.get("foot", "")
        ).lower()

        access = str(
            edge.get("access", "")
        ).lower()

        if foot == "no":
            return False

        if (
            access in {"no", "private"}
            and foot not in {
                "yes",
                "designated",
                "permissive",
            }
        ):
            return False

        try:
            length = float(edge["length_m"])

        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            return False

        return (
            math.isfinite(length)
            and length > 0
        )

    # ==============================================
    # Поиск ближайшего узла графа
    # ==============================================

    def nearest_node(self, lat, lon):

        best_id = None
        best_distance = math.inf

        for node_id in self.active_nodes:

            node = self.nodes[node_id]

            distance = haversine_m(
                lat,
                lon,
                node["lat"],
                node["lon"],
            )

            if distance < best_distance:

                best_id = node_id
                best_distance = distance

        return best_id, best_distance

    # ==============================================
    # Базовый риск
    # ==============================================

    @staticmethod
    def _base_risk(edge):

        # Временная модель.
        # Окончательная формула ожидается из GIS #14.

        try:
            safety = float(edge["safety_score"])

            if not math.isfinite(safety):
                return 50.0

            return clamp(100.0 - safety)

        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            return 50.0

    # ==============================================
    # Покрытие данными
    # ==============================================

    @staticmethod
    def _data_coverage(edge):

        # Предварительная консервативная оценка.
        # Не является утверждённой формулой GIS.

        known = 0

        if edge.get("lit") in {"yes", "no"}:
            known += 1

        if edge.get("has_sidewalk") is True:
            known += 1

        # False не считаем подтверждённым отсутствием
        # тротуара до уточнения структуры GIS-данных.
        #
        # Данные о гололёде и качестве воздуха
        # пока не подключены к сегментам.

        return known / 4.0

    # ==============================================
    # Подготовка актуальных опасностей
    # ==============================================

    @staticmethod
    def _prepare_hazards(hazards):

        now = datetime.now(timezone.utc)

        prepared = []

        for hazard in hazards or []:

            # Поддержка Pydantic-моделей,
            # возвращаемых HazardRepository.

            if hasattr(hazard, "model_dump"):
                hazard = hazard.model_dump(
                    mode="json"
                )

            if not isinstance(hazard, dict):
                continue

            if hazard.get("status") != "approved":
                continue

            if hazard.get("source") == "demo":
                continue

            expires_at = hazard.get("expires_at")

            if expires_at is not None:

                try:
                    expires = datetime.fromisoformat(
                        str(expires_at).replace(
                            "Z",
                            "+00:00",
                        )
                    )

                    if expires.tzinfo is None:
                        continue

                    if expires <= now:
                        continue

                except (
                    TypeError,
                    ValueError,
                ):
                    continue

            try:

                location = hazard["location"]

                lat = float(location["lat"])
                lon = float(location["lon"])

                severity = int(hazard["severity"])

                if not (
                    -90 <= lat <= 90
                    and -180 <= lon <= 180
                    and 1 <= severity <= 5
                ):
                    continue

                prepared.append({
                    "id": str(hazard.get("id", "")),
                    "lat": lat,
                    "lon": lon,
                    "severity": severity,
                    "category": hazard.get(
                        "category",
                        "obstacle",
                    ),
                })

            except (
                KeyError,
                TypeError,
                ValueError,
            ):
                continue

        return prepared

    # ==============================================
    # Расчёт риска дорожного сегмента
    # ==============================================

    def _edge_risk(
        self,
        edge,
        hazards,
        cache,
    ):

        index = edge["_index"]

        if index in cache:
            return cache[index]

        risk = self._base_risk(edge)

        warnings = []

        source = self.nodes[
            str(edge["source"])
        ]

        target = self.nodes[
            str(edge["target"])
        ]

        for hazard in hazards:

            distance = point_to_segment_distance_m(
                hazard["lat"],
                hazard["lon"],
                source["lat"],
                source["lon"],
                target["lat"],
                target["lon"],
            )

            if distance >= HAZARD_RADIUS_M:
                continue

            influence = (
                1.0
                - distance / HAZARD_RADIUS_M
            )

            penalty = (
                hazard["severity"]
                * HAZARD_SEVERITY_WEIGHT
                * influence
            )

            risk += penalty

            warnings.append(
                "Подтверждённая опасность: "
                f"{hazard['category']}"
            )

        if edge.get("lit") not in {"yes", "no"}:

            warnings.append(
                "Недостаточно данных об освещении"
            )

        result = (
            clamp(risk),
            self._data_coverage(edge),
            warnings,
        )

        # Кеш действует только внутри одного
        # запроса маршрута.

        cache[index] = result

        return result

    # ==============================================
    # Алгоритм Дейкстры
    # ==============================================

    def _dijkstra(
        self,
        start,
        end,
        hazards,
        cache,
        risk_multiplier=0.0,
    ):

        queue = [(0.0, start)]

        costs = {
            start: 0.0
        }

        parents = {}

        while queue:

            cost, node_id = heapq.heappop(queue)

            if cost > costs.get(
                node_id,
                math.inf,
            ):
                continue

            if node_id == end:

                steps = []

                current = end

                while current != start:

                    previous, edge = parents[current]

                    steps.append(
                        (previous, current, edge)
                    )

                    current = previous

                steps.reverse()

                return steps

            for neighbour, edge in self.adj[node_id]:

                length = edge["length_m"]

                edge_cost = length

                if risk_multiplier > 0:

                    risk, _, _ = self._edge_risk(
                        edge,
                        hazards,
                        cache,
                    )

                    edge_cost = length * (
                        1.0
                        + risk_multiplier * risk / 100.0
                    )

                new_cost = cost + edge_cost

                if new_cost < costs.get(
                    neighbour,
                    math.inf,
                ):

                    costs[neighbour] = new_cost

                    parents[neighbour] = (
                        node_id,
                        edge,
                    )

                    heapq.heappush(
                        queue,
                        (new_cost, neighbour),
                    )

        return None

    # ==============================================
    # Формирование характеристик маршрута
    # ==============================================

    def _summarize_route(
        self,
        steps,
        hazards,
        cache,
    ):

        distance = 0.0
        weighted_risk = 0.0
        weighted_coverage = 0.0
        max_risk = 0.0

        warnings = set()

        first_node = self.nodes[
            steps[0][0]
        ]

        coordinates = [[
            first_node["lon"],
            first_node["lat"],
        ]]

        for _, target, edge in steps:

            length = edge["length_m"]

            risk, coverage, edge_warnings = (
                self._edge_risk(
                    edge,
                    hazards,
                    cache,
                )
            )

            distance += length

            weighted_risk += risk * length

            weighted_coverage += (
                coverage * length
            )

            max_risk = max(max_risk, risk)

            warnings.update(edge_warnings)

            node = self.nodes[target]

            coordinates.append([
                node["lon"],
                node["lat"],
            ])

        average_risk = (
            weighted_risk / distance
        )

        coverage = (
            weighted_coverage / distance
        )

        warnings.add(
            "Используется предварительная модель риска"
        )

        if coverage < 1.0:

            warnings.add(
                "Данные о безопасности неполные"
            )

        return {
            "distance_m": distance,

            "duration_sec": (
                distance / WALKING_SPEED_MPS
            ),

            "risk_score": average_risk,

            "max_segment_risk": max_risk,

            "risk_level": risk_level(
                average_risk
            ),

            "data_coverage": coverage,

            "geometry": {
                "type": "LineString",
                "coordinates": coordinates,
            },

            "warnings": sorted(warnings),

            "summary": (
                "Предварительная оценка риска маршрута"
            ),
        }

    # ==============================================
    # Округление значений для API
    # ==============================================

    @staticmethod
    def _format_route(route):

        result = dict(route)

        for field in (
            "distance_m",
            "duration_sec",
            "risk_score",
            "max_segment_risk",
        ):

            result[field] = round(
                result[field],
                2,
            )

        result["data_coverage"] = round(
            result["data_coverage"],
            4,
        )

        return result

    # ==============================================
    # Основной метод сравнения маршрутов
    # ==============================================

    def compare_routes(
        self,
        from_lat,
        from_lon,
        to_lat,
        to_lon,
        hazards=None,
    ):

        start, start_distance = self.nearest_node(
            from_lat,
            from_lon,
        )

        end, end_distance = self.nearest_node(
            to_lat,
            to_lon,
        )

        if (
            start is None
            or end is None
            or start_distance
            > settings.snap_max_distance_m
            or end_distance
            > settings.snap_max_distance_m
        ):

            raise ApiError(
                status_code=422,
                code="OUT_OF_GRAPH_COVERAGE",
                message=(
                    "Точка находится вне покрытия графа"
                ),
            )

        if start == end:

            raise ApiError(
                status_code=400,
                code="VALIDATION_ERROR",
                message=(
                    "Начальная и конечная точки "
                    "совпадают после привязки к графу"
                ),
            )

        # Опасности передаются из API.
        # В дальнейшем router.py будет получать их
        # через HazardRepository.list_for_routing().

        active_hazards = self._prepare_hazards(
            hazards
        )

        # Новый кеш для каждого расчёта.
        # Между запросами опасности не кешируются.

        cache = {}

        # ------------------------------------------
        # Кратчайший маршрут
        # ------------------------------------------

        shortest_steps = self._dijkstra(
            start,
            end,
            active_hazards,
            cache,
        )

        if not shortest_steps:

            raise ApiError(
                status_code=404,
                code="ROUTE_NOT_FOUND",
                message=(
                    "Пешеходный маршрут не найден"
                ),
            )

        shortest = self._summarize_route(
            shortest_steps,
            active_hazards,
            cache,
        )

        shortest["summary"] = (
            "Кратчайший маршрут"
        )

        max_distance = (
            shortest["distance_m"]
            * MAX_SAFE_ROUTE_RATIO
        )

        # ------------------------------------------
        # Поиск альтернативного маршрута
        # ------------------------------------------

        safer = None

        lower_risk_outside_limit = False

        for multiplier in RISK_MULTIPLIERS:

            candidate_steps = self._dijkstra(
                start,
                end,
                active_hazards,
                cache,
                risk_multiplier=multiplier,
            )

            if not candidate_steps:
                continue

            candidate = self._summarize_route(
                candidate_steps,
                active_hazards,
                cache,
            )

            # Сравнение до округления.

            if (
                candidate["risk_score"]
                >= shortest["risk_score"]
            ):
                continue

            if candidate["distance_m"] > max_distance:

                lower_risk_outside_limit = True

                continue

            if safer is None or (
                candidate["risk_score"],
                candidate["max_segment_risk"],
                candidate["distance_m"],
            ) < (
                safer["risk_score"],
                safer["max_segment_risk"],
                safer["distance_m"],
            ):

                safer = candidate

        # ------------------------------------------
        # Причина отсутствия альтернативы
        # ------------------------------------------

        unavailable_reason = None

        if safer is not None:

            safer["summary"] = (
                "Альтернативный маршрут "
                "с меньшим предварительным риском"
            )

        elif lower_risk_outside_limit:

            unavailable_reason = (
                "no_safer_route_within_1_5x_distance"
            )

        else:

            unavailable_reason = (
                "no_risk_reduction"
            )

        if safer is None:

            shortest["warnings"].append(
                "Среди проверенных вариантов "
                "подходящая альтернатива не найдена"
            )

        # ------------------------------------------
        # Ответ согласно API Contract v1.2
        # ------------------------------------------

        return {
            "origin": {
                "lat": from_lat,
                "lon": from_lon,
                "snapped_node_id": start,
            },

            "destination": {
                "lat": to_lat,
                "lon": to_lon,
                "snapped_node_id": end,
            },

            "shortest": self._format_route(
                shortest
            ),

            "safer": (
                self._format_route(safer)
                if safer is not None
                else None
            ),

            "safer_unavailable_reason": (
                unavailable_reason
            ),
        }
