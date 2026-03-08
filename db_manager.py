from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)

DB_PATH = Path("data/f1_data.db")


def get_connection() -> sqlite3.Connection:
    """Create and return a database connection."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database(reset: bool = False) -> None:
    """Initialize the database schema."""
    if reset and DB_PATH.exists():
        DB_PATH.unlink()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            year INTEGER,
            round INTEGER,
            event TEXT,
            session_type TEXT,
            date TEXT,
            circuit TEXT,
            country TEXT,
            location TEXT,
            official_name TEXT,
            tla TEXT
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS drivers (
            driver_id TEXT PRIMARY KEY,
            fastf1_driver_id TEXT,
            driver_number INTEGER,
            broadcast_name TEXT,
            full_name TEXT,
            abbreviation TEXT NOT NULL,
            team_name TEXT,
            team_color TEXT,
            headshot_url TEXT,
            country_code TEXT
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS laps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            driver_id TEXT,
            lap_number INTEGER,
            lap_time REAL,
            sector1_time REAL,
            sector2_time REAL,
            sector3_time REAL,
            compound TEXT,
            tyre_life INTEGER,
            fresh_tyre BOOLEAN,
            stint INTEGER,
            is_accurate BOOLEAN,
            position INTEGER,
            deleted BOOLEAN,
            deleted_reason TEXT,
            track_status TEXT,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id),
            FOREIGN KEY(driver_id) REFERENCES drivers(driver_id)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            driver_id TEXT,
            lap_number INTEGER,
            date TEXT,
            speed REAL,
            rpm INTEGER,
            throttle REAL,
            brake REAL,
            gear INTEGER,
            n_gear INTEGER,
            drs INTEGER,
            distance REAL,
            rel_distance REAL,
            x REAL,
            y REAL,
            z REAL,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id),
            FOREIGN KEY(driver_id) REFERENCES drivers(driver_id)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            date TEXT,
            air_temp REAL,
            humidity REAL,
            pressure REAL,
            rainfall BOOLEAN,
            track_temp REAL,
            wind_direction INTEGER,
            wind_speed REAL,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS results (
            session_id TEXT,
            driver_id TEXT,
            position INTEGER,
            points REAL,
            grid_position INTEGER,
            q1 TEXT,
            q2 TEXT,
            q3 TEXT,
            status TEXT,
            time TEXT,
            time_millis INTEGER,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id),
            FOREIGN KEY(driver_id) REFERENCES drivers(driver_id),
            PRIMARY KEY (session_id, driver_id)
        )
        """
    )

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_laps_session_driver ON laps(session_id, driver_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_telemetry_lookup ON telemetry(session_id, driver_id, lap_number)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_weather_session ON weather(session_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_results_session_driver ON results(session_id, driver_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_sessions_year_type_round ON sessions(year, session_type, round)"
    )

    conn.commit()
    conn.close()
    logger.info("Database initialized successfully at %s", DB_PATH)


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except TypeError:
        return False


def _coalesce_row(row: pd.Series, *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if not _is_missing(value):
            return value
    return None


def _normalize_driver_key(value: Any) -> str | None:
    if _is_missing(value) or value is None:
        return None
    normalized = str(value).strip().upper()
    return normalized or None


def _to_int(value: Any) -> int | None:
    if _is_missing(value) or value is None:
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return None
        return int(value)
    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none", "null"}:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _to_float(value: Any) -> float | None:
    if _is_missing(value) or value is None:
        return None
    if isinstance(value, (int, float, np.integer, np.floating)):
        if isinstance(value, (float, np.floating)) and np.isnan(value):
            return None
        return float(value)
    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none", "null"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _to_text(value: Any) -> str | None:
    if _is_missing(value) or value is None:
        return None
    text = str(value)
    if not text or text.lower() in {"nan", "nat", "none", "null"}:
        return None
    return text


def _to_timedelta(value: Any) -> pd.Timedelta | None:
    if _is_missing(value) or value is None:
        return None
    if isinstance(value, pd.Timedelta):
        return None if pd.isna(value) else value
    try:
        converted = pd.to_timedelta(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(converted):
        return None
    return converted


def _to_seconds(value: Any) -> float | None:
    delta = _to_timedelta(value)
    return None if delta is None else float(delta.total_seconds())


def _to_bool_int(value: Any) -> int | None:
    if _is_missing(value) or value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return int(bool(value))
    if isinstance(value, (int, np.integer)):
        return int(value != 0)
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return None
        return int(value != 0)

    normalized = str(value).strip().lower()
    if normalized in {"", "nan", "nat", "none", "null"}:
        return None
    if normalized in {"true", "1", "yes", "y", "t"}:
        return 1
    if normalized in {"false", "0", "no", "n", "f"}:
        return 0
    return int(bool(value))


def find_table(base_dir: Path, stem: str) -> Path | None:
    for suffix in (".csv", ".parquet"):
        candidate = base_dir / f"{stem}{suffix}"
        if candidate.exists():
            return candidate
    return None


def read_export_table(base_dir: Path, stem: str) -> pd.DataFrame | None:
    table_path = find_table(base_dir, stem)
    if table_path is None:
        return None
    if table_path.suffix.lower() == ".csv":
        return pd.read_csv(table_path)
    return pd.read_parquet(table_path)


def insert_session_metadata(session_data: dict[str, Any]) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT OR REPLACE INTO sessions
            (session_id, year, round, event, session_type, date, circuit, country, location, official_name, tla)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_data["session_id"],
                _to_int(session_data.get("year")),
                _to_int(session_data.get("round")),
                _to_text(session_data.get("event")),
                _to_text(session_data.get("session_type")),
                _to_text(session_data.get("date")),
                _to_text(session_data.get("circuit")),
                _to_text(session_data.get("country")),
                _to_text(session_data.get("location")),
                _to_text(session_data.get("official_name")),
                _to_text(session_data.get("tla")),
            ),
        )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting session metadata: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_drivers(drivers_df: pd.DataFrame) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        for _, row in drivers_df.iterrows():
            driver_key = _normalize_driver_key(
                _coalesce_row(row, "Abbreviation", "abbreviation", "driver_id", "DriverId")
            )
            if driver_key is None:
                continue
            cursor.execute(
                """
                INSERT OR REPLACE INTO drivers
                (driver_id, fastf1_driver_id, driver_number, broadcast_name, full_name, abbreviation, team_name, team_color, headshot_url, country_code)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    driver_key,
                    _to_text(_coalesce_row(row, "DriverId", "fastf1_driver_id")),
                    _to_int(_coalesce_row(row, "DriverNumber", "driver_number")),
                    _to_text(_coalesce_row(row, "BroadcastName", "broadcast_name")),
                    _to_text(_coalesce_row(row, "FullName", "full_name")),
                    driver_key,
                    _to_text(_coalesce_row(row, "TeamName", "team_name")),
                    _to_text(_coalesce_row(row, "TeamColor", "team_color")),
                    _to_text(_coalesce_row(row, "HeadshotUrl", "headshot_url")),
                    _to_text(_coalesce_row(row, "CountryCode", "country_code")),
                ),
            )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting drivers: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_laps(laps_df: pd.DataFrame, session_id: str) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM laps WHERE session_id = ?", (session_id,))

        data_to_insert: list[tuple[Any, ...]] = []
        for _, row in laps_df.iterrows():
            driver_key = _normalize_driver_key(_coalesce_row(row, "Driver", "driver_id"))
            lap_number = _to_int(_coalesce_row(row, "LapNumber", "lap_number"))
            if driver_key is None or lap_number is None:
                continue

            data_to_insert.append(
                (
                    session_id,
                    driver_key,
                    lap_number,
                    _to_seconds(_coalesce_row(row, "LapTime", "lap_time")),
                    _to_seconds(_coalesce_row(row, "Sector1Time", "sector1_time")),
                    _to_seconds(_coalesce_row(row, "Sector2Time", "sector2_time")),
                    _to_seconds(_coalesce_row(row, "Sector3Time", "sector3_time")),
                    _to_text(_coalesce_row(row, "Compound", "compound")),
                    _to_int(_coalesce_row(row, "TyreLife", "tyre_life")),
                    _to_bool_int(_coalesce_row(row, "FreshTyre", "fresh_tyre")),
                    _to_int(_coalesce_row(row, "Stint", "stint")),
                    _to_bool_int(_coalesce_row(row, "IsAccurate", "is_accurate")),
                    _to_int(_coalesce_row(row, "Position", "position")),
                    _to_bool_int(_coalesce_row(row, "Deleted", "deleted")),
                    _to_text(_coalesce_row(row, "DeletedReason", "deleted_reason")) or "",
                    _to_text(_coalesce_row(row, "TrackStatus", "track_status")) or "",
                )
            )

        cursor.executemany(
            """
            INSERT INTO laps
            (session_id, driver_id, lap_number, lap_time, sector1_time, sector2_time, sector3_time,
             compound, tyre_life, fresh_tyre, stint, is_accurate, position, deleted, deleted_reason, track_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            data_to_insert,
        )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting laps: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_weather(weather_df: pd.DataFrame, session_id: str) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM weather WHERE session_id = ?", (session_id,))

        data_to_insert: list[tuple[Any, ...]] = []
        for _, row in weather_df.iterrows():
            data_to_insert.append(
                (
                    session_id,
                    _to_text(_coalesce_row(row, "Date", "Time", "date")),
                    _to_float(_coalesce_row(row, "AirTemp", "air_temp")),
                    _to_float(_coalesce_row(row, "Humidity", "humidity")),
                    _to_float(_coalesce_row(row, "Pressure", "pressure")),
                    _to_bool_int(_coalesce_row(row, "Rainfall", "rainfall")),
                    _to_float(_coalesce_row(row, "TrackTemp", "track_temp")),
                    _to_int(_coalesce_row(row, "WindDirection", "wind_direction")),
                    _to_float(_coalesce_row(row, "WindSpeed", "wind_speed")),
                )
            )

        cursor.executemany(
            """
            INSERT INTO weather
            (session_id, date, air_temp, humidity, pressure, rainfall, track_temp, wind_direction, wind_speed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            data_to_insert,
        )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting weather: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_results(results_df: pd.DataFrame, session_id: str) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM results WHERE session_id = ?", (session_id,))

        data_to_insert: list[tuple[Any, ...]] = []
        for _, row in results_df.iterrows():
            driver_key = _normalize_driver_key(
                _coalesce_row(row, "Abbreviation", "Driver", "driver_id")
            )
            if driver_key is None:
                continue

            result_time = _coalesce_row(row, "Time", "time")
            data_to_insert.append(
                (
                    session_id,
                    driver_key,
                    _to_int(_coalesce_row(row, "Position", "position")),
                    _to_float(_coalesce_row(row, "Points", "points")),
                    _to_int(_coalesce_row(row, "GridPosition", "grid_position")),
                    _to_text(_coalesce_row(row, "Q1", "q1")),
                    _to_text(_coalesce_row(row, "Q2", "q2")),
                    _to_text(_coalesce_row(row, "Q3", "q3")),
                    _to_text(_coalesce_row(row, "Status", "status")) or "",
                    _to_text(result_time),
                    None if _to_seconds(result_time) is None else int(_to_seconds(result_time) * 1000),
                )
            )

        cursor.executemany(
            """
            INSERT INTO results
            (session_id, driver_id, position, points, grid_position, q1, q2, q3, status, time, time_millis)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            data_to_insert,
        )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting results: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_telemetry(
    telemetry_df: pd.DataFrame, session_id: str, driver_id: str, lap_number: int
) -> None:
    """Insert telemetry for a single driver/lap sample."""
    if telemetry_df.empty:
        return

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM telemetry WHERE session_id = ? AND driver_id = ?",
            (session_id, _normalize_driver_key(driver_id)),
        )

        driver_key = _normalize_driver_key(driver_id)
        data_to_insert: list[tuple[Any, ...]] = []
        for _, row in telemetry_df.iterrows():
            data_to_insert.append(
                (
                    session_id,
                    driver_key,
                    lap_number,
                    _to_text(_coalesce_row(row, "Date", "date")),
                    _to_float(_coalesce_row(row, "Speed", "speed")),
                    _to_int(_coalesce_row(row, "RPM", "rpm")),
                    _to_float(_coalesce_row(row, "Throttle", "throttle")),
                    _to_bool_int(_coalesce_row(row, "Brake", "brake")),
                    _to_int(_coalesce_row(row, "Gear", "gear", "nGear", "n_gear")),
                    _to_int(_coalesce_row(row, "nGear", "n_gear", "Gear", "gear")),
                    _to_int(_coalesce_row(row, "DRS", "drs")),
                    _to_float(_coalesce_row(row, "Distance", "distance")),
                    _to_float(_coalesce_row(row, "RelativeDistance", "rel_distance")),
                    _to_float(_coalesce_row(row, "X", "x")),
                    _to_float(_coalesce_row(row, "Y", "y")),
                    _to_float(_coalesce_row(row, "Z", "z")),
                )
            )

        cursor.executemany(
            """
            INSERT INTO telemetry
            (session_id, driver_id, lap_number, date, speed, rpm, throttle, brake, gear, n_gear, drs, distance, rel_distance, x, y, z)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            data_to_insert,
        )
        conn.commit()
    except Exception as exc:
        logger.error("Error inserting telemetry: %s", exc)
        conn.rollback()
        raise
    finally:
        conn.close()


def is_session_export_dir(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "session_info.json").exists()
        and find_table(path, "laps") is not None
    )


def _session_metadata_from_export(session_dir: Path, session_info: dict[str, Any]) -> dict[str, Any]:
    event = session_info.get("event", {})
    meeting = session_info.get("session_info", {}).get("Meeting", {})
    circuit = meeting.get("Circuit", {})
    country = meeting.get("Country", {})

    return {
        "session_id": session_dir.name,
        "year": session_info.get("championship_year"),
        "round": session_info.get("round_number"),
        "event": event.get("EventName") or meeting.get("Name"),
        "session_type": session_info.get("session_name") or session_info.get("session_type"),
        "date": session_info.get("session_info", {}).get("StartDate") or event.get("EventDate"),
        "circuit": circuit.get("ShortName") or meeting.get("Location"),
        "country": country.get("Name") or event.get("Country"),
        "location": meeting.get("Location") or event.get("Location"),
        "official_name": meeting.get("OfficialName") or event.get("OfficialEventName"),
        "tla": country.get("Code"),
    }


def _drivers_dataframe_from_export(session_info: dict[str, Any]) -> pd.DataFrame:
    drivers = session_info.get("drivers", {})
    if isinstance(drivers, dict):
        records = list(drivers.values())
    else:
        records = list(drivers)
    return pd.DataFrame.from_records(records)


def _pick_fastest_lap_with_car_data(driver_laps: pd.DataFrame, car_data: pd.DataFrame) -> tuple[int, pd.DataFrame] | None:
    working_laps = driver_laps.copy()
    working_laps["LapTime"] = pd.to_timedelta(working_laps["LapTime"], errors="coerce")
    working_laps["LapStartTime"] = pd.to_timedelta(working_laps["LapStartTime"], errors="coerce")
    if "Deleted" in working_laps.columns:
        working_laps = working_laps[working_laps["Deleted"].apply(_to_bool_int).fillna(0) == 0]
    working_laps = working_laps.dropna(subset=["LapTime", "LapStartTime", "LapNumber"]).sort_values(
        ["LapTime", "LapNumber"]
    )
    if working_laps.empty:
        return None

    telemetry = car_data.copy()
    telemetry["SessionTime"] = pd.to_timedelta(telemetry["SessionTime"], errors="coerce")
    telemetry = telemetry.dropna(subset=["SessionTime"])
    if telemetry.empty:
        return None

    for _, lap in working_laps.iterrows():
        start = lap["LapStartTime"]
        end = start + lap["LapTime"]
        lap_data = telemetry[
            (telemetry["SessionTime"] >= start) & (telemetry["SessionTime"] <= end)
        ].copy()
        if not lap_data.empty:
            return int(lap["LapNumber"]), lap_data
    return None


def rebuild_database_from_exports(data_root: Path) -> dict[str, int]:
    initialize_database(reset=True)

    sessions = 0
    telemetry_samples = 0
    for session_dir in sorted((p for p in data_root.iterdir() if is_session_export_dir(p)), key=lambda p: p.name):
        session_info = json.loads((session_dir / "session_info.json").read_text(encoding="utf-8"))
        insert_session_metadata(_session_metadata_from_export(session_dir, session_info))

        drivers_df = _drivers_dataframe_from_export(session_info)
        if not drivers_df.empty:
            insert_drivers(drivers_df)

        laps_df = read_export_table(session_dir, "laps")
        if laps_df is not None and not laps_df.empty:
            insert_laps(laps_df, session_dir.name)

        results_df = read_export_table(session_dir, "session_results")
        if results_df is not None and not results_df.empty:
            insert_results(results_df, session_dir.name)

        weather_df = read_export_table(session_dir, "weather")
        if weather_df is not None and not weather_df.empty:
            insert_weather(weather_df, session_dir.name)

        telemetry_dir = session_dir / "telemetry"
        if laps_df is not None and not laps_df.empty and telemetry_dir.exists():
            for car_data_path in sorted(telemetry_dir.glob("*_car_data.*")):
                driver_key = _normalize_driver_key(car_data_path.stem.split("_", 1)[0])
                if driver_key is None:
                    continue
                if car_data_path.suffix.lower() == ".csv":
                    car_data = pd.read_csv(car_data_path)
                else:
                    car_data = pd.read_parquet(car_data_path)

                fastest = _pick_fastest_lap_with_car_data(
                    laps_df[laps_df["Driver"].astype(str).str.upper() == driver_key],
                    car_data,
                )
                if fastest is None:
                    continue
                lap_number, lap_data = fastest
                insert_telemetry(lap_data, session_dir.name, driver_key, lap_number)
                telemetry_samples += 1

        sessions += 1

    logger.info("Rebuilt %s from %d session exports", DB_PATH, sessions)
    return {"sessions": sessions, "telemetry_samples": telemetry_samples}
