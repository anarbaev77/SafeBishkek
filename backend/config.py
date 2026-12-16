
from __future__ import annotations

import math
import os
from pathlib import Path


# ==========================================
# ДИРЕКТОРИИ ПРОЕКТА
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
DATA_DIR = PROJECT_DIR / "Data"


# ==========================================
# ЗАГРУЗКА .ENV
# ==========================================

def _load_env_file(env_path: Path) -> None:

    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        if line.startswith("export "):
            line = line[7:].strip()

        key, value = line.split("=", 1)

        key = key.strip()
        value = value.strip()

        if (
            len(value) >= 2
            and value[0] == value[-1]
            and value[0] in {"'", '"'}
        ):
            value = value[1:-1]

        if key:
            os.environ.setdefault(key, value)


def _parse_csv_list(raw_value: str) -> list[str]:

    return list(dict.fromkeys(
        item.strip()
        for item in raw_value.split(",")
        if item.strip()
    ))


def _resolve_path(raw_path: str) -> Path:

    path = Path(raw_path.strip()).expanduser()

    if path.is_absolute():
        return path.resolve()

    return (BASE_DIR / path).resolve()


# ==========================================
# ВАЛИДАЦИЯ НАСТРОЕК
# ==========================================

def _get_float(
    name: str,
    default: float,
    minimum: float,
    maximum: float | None = None,
) -> float:

    value = float(os.getenv(name, str(default)))

    if not math.isfinite(value):
        raise ValueError(f"{name}: недопустимое число")

    if value < minimum:
        raise ValueError(f"{name}: минимум {minimum}")

    if maximum is not None and value > maximum:
        raise ValueError(f"{name}: максимум {maximum}")

    return value


def _get_int(
    name: str,
    default: int,
    minimum: int = 1,
) -> int:

    value = int(os.getenv(name, str(default)))

    if value < minimum:
        raise ValueError(f"{name}: минимум {minimum}")

    return value


def _get_bool(
    name: str,
    default: bool = False,
) -> bool:

    value = os.getenv(
        name,
        str(default),
    ).strip().lower()

    if value in {"true", "1", "yes", "on"}:
        return True

    if value in {"false", "0", "no", "off"}:
        return False

    raise ValueError(f"{name}: ожидается true или false")


_load_env_file(BASE_DIR / ".env")
_load_env_file(PROJECT_DIR / ".env")


# ==========================================
# НАСТРОЙКИ SAFEBISHKEK API V1.2
# ==========================================

class Settings:

    def __init__(self) -> None:

        # Приложение

        self.service_name = "safebishkek-backend"
        self.service_version = "1.2.0"

        self.demo_mode = _get_bool(
            "DEMO_MODE",
            default=False,
        )

        # База данных — Issue #6.
        # Подключение и ORM реализует тимлид.

        self.database_url: str = os.getenv(
            "DATABASE_URL",
            "",
        ).strip()

        # Авторизация модератора

        self.moderator_token: str = os.getenv(
            "MODERATOR_TOKEN",
            "",
        ).strip()

        # CORS

        self.cors_origins = _parse_csv_list(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            )
        )

        # Пути к данным

        self.graph_path = _resolve_path(
            os.getenv(
                "GRAPH_PATH",
                "graph_bishkek.json",
            )
        )

        self.places_path = _resolve_path(
            os.getenv(
                "PLACES_PATH",
                "places_clean.json",
            )
        )

        self.roads_path = _resolve_path(
            os.getenv(
                "ROADS_PATH",
                "roads_clean.json",
            )
        )

        # Временное JSON-хранилище до интеграции БД

        self.incidents_path = _resolve_path(
            os.getenv(
                "INCIDENTS_PATH",
                "incidents.json",
            )
        )

        self.hazards_path = _resolve_path(
            os.getenv(
                "HAZARDS_PATH",
                "hazards.json",
            )
        )

        # Демонстрационные данные

        self.demo_hazards_path = _resolve_path(
            os.getenv(
                "DEMO_HAZARDS_PATH",
                str(
                    DATA_DIR
                    / "demo"
                    / "demo_hazards.json"
                ),
            )
        )

        # Данные окружающей среды

        self.environment_path = _resolve_path(
            os.getenv(
                "ENVIRONMENT_PATH",
                str(
                    DATA_DIR
                    / "processed"
                    / "environment_data.json"
                ),
            )
        )

        # Граница территории — согласование Issue #14

        self.service_area_path = _resolve_path(
            os.getenv(
                "SERVICE_AREA_PATH",
                str(
                    DATA_DIR
                    / "processed"
                    / "service_area.geojson"
                ),
            )
        )

        # Маршрутизация

        # Предварительный порог до согласования Issue #14

        self.snap_max_distance_m = _get_float(
            "SNAP_MAX_DISTANCE_M",
            default=500.0,
            minimum=1.0,
        )

        self.walk_speed_kmh = _get_float(
            "WALK_SPEED_KMH",
            default=4.8,
            minimum=0.1,
        )

        self.max_safe_route_ratio = 1.5

        # Safety Engine:
        # окончательные веса и формула data_coverage
        # согласовываются в Issue #14.

        # Проверка дубликатов

        self.duplicate_radius_m = _get_float(
            "DUPLICATE_RADIUS_M",
            default=50.0,
            minimum=0.0,
        )

        self.duplicate_window_min = _get_int(
            "DUPLICATE_WINDOW_MIN",
            default=60,
        )

        # Ограничение запросов

        self.rate_limit_per_min = _get_int(
            "RATE_LIMIT_PER_MIN",
            default=10,
        )

    @property
    def walk_speed_mps(self) -> float:

        return self.walk_speed_kmh / 3.6


settings = Settings()
