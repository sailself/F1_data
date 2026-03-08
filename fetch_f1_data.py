#!/usr/bin/env python3
"""
Utility script to collect comprehensive Formula 1 session data using FastF1.

It supports downloading session metadata, classification results, lap data,
weather information, race control messages, and telemetry traces for each driver.
The artefacts are saved to a structured folder on disk (CSV + Parquet where
possible) for downstream analysis.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Iterable, Optional

import fastf1
import fastf1.core
import numpy as np
import pandas as pd

# Import database manager
try:
    import db_manager
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    logging.warning("db_manager.py not found. Database storage disabled.")


SESSION_ALIASES = {
    "race": "Race",
    "grand prix": "Race",
    "gp": "Race",
    "qualifying": "Qualifying",
    "quali": "Qualifying",
    "sprint": "Sprint",
    "sprint shootout": "Sprint Shootout",
    "shootout": "Sprint Shootout",
    "fp1": "Practice 1",
    "fp2": "Practice 2",
    "fp3": "Practice 3",
    "practice 1": "Practice 1",
    "practice 2": "Practice 2",
    "practice 3": "Practice 3",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch detailed Formula 1 session data using FastF1."
    )
    parser.add_argument(
        "--year",
        type=int,
        required=True,
        help="Championship year (e.g. 2023).",
    )
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument(
        "--event",
        type=str,
        help="Event name (e.g. 'Bahrain Grand Prix').",
    )
    selector.add_argument(
        "--round",
        type=int,
        help="Championship round number (1-based).",
    )
    parser.add_argument(
        "--session",
        type=str,
        default="Race",
        help="Session name (e.g. Race, Qualifying, Sprint, FP1).",
    )
    parser.add_argument(
        "--drivers",
        nargs="*",
        help="Optional list of driver identifiers to limit telemetry exports (use three-letter codes).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data"),
        help="Directory where the collected data will be stored.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(".fastf1-cache"),
        help="Directory for the FastF1 on-disk cache.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging verbosity.",
    )
    parser.add_argument(
        "--skip-telemetry",
        action="store_true",
        help="Skip exporting per-driver telemetry (useful to save time).",
    )
    parser.add_argument(
        "--include-schedule",
        action="store_true",
        help="Export the full season schedule for the provided year.",
    )
    parser.add_argument(
        "--store-db",
        action="store_true",
        help="Store data in SQLite database.",
    )
    return parser.parse_args()


def normalize_session_name(name: str) -> str:
    key = name.strip().lower()
    return SESSION_ALIASES.get(key, name.strip().title())


def enable_cache(cache_dir: Path) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(cache_dir))


def get_session(
    year: int,
    event: Optional[str],
    round_number: Optional[int],
    session_name: str,
    load_telemetry: bool = True,
):
    normalized = normalize_session_name(session_name)
    identifier = event if event else round_number
    logging.info(
        "Loading session %s %s %s",
        year,
        identifier,
        normalized,
    )
    session = fastf1.get_session(year, identifier, normalized)
    session.load(telemetry=load_telemetry, weather=True, messages=True)
    return session


def sanitize(name: str) -> str:
    name = re.sub(r"[^0-9A-Za-z._-]+", "_", name)
    return name.strip("_").lower() or "session"


def safe_json_default(obj):
    if isinstance(obj, (pd.Timestamp, pd.Timedelta)):
        if pd.isna(obj):
            return None
        return obj.isoformat()
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()
    if isinstance(obj, timedelta):
        return obj.total_seconds()
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(f"Object of type {type(obj)!r} is not JSON serializable")


def write_dataframe(df: pd.DataFrame, base_path: Path, index: bool = False) -> None:
    if df is None or df.empty:
        logging.warning("No data for %s", base_path.name)
        return

    base_path.parent.mkdir(parents=True, exist_ok=True)
    parquet_path = base_path.with_suffix(".parquet")
    csv_path = base_path.with_suffix(".csv")

    parquet_ok = False
    try:
        df.to_parquet(parquet_path, index=index)
        parquet_ok = True
        logging.info("Saved %s", parquet_path)
    except (ImportError, ValueError, RuntimeError) as exc:
        logging.warning(
            "Parquet export failed for %s (%s); continuing with CSV.",
            parquet_path.name,
            exc,
        )

    df.to_csv(csv_path, index=index)
    logging.info("Saved %s", csv_path)

    if not parquet_ok:
        parquet_path.unlink(missing_ok=True)


def event_get(event: Any, key: str, default: Any = None) -> Any:
    if event is None:
        return default
    getter = getattr(event, "get", None)
    if callable(getter):
        value = getter(key, default)
    else:
        value = getattr(event, key, default)

    if value is None:
        return default
    try:
        if pd.isna(value):  # type: ignore[arg-type]
            return default
    except TypeError:
        pass
    return value


def coerce_year(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        if np.isnan(value):
            return None
        return int(value)
    if isinstance(value, str):
        match = re.search(r"\d{4}", value)
        if match:
            return int(match.group())
    return None


def coerce_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        if np.isnan(value):
            return None
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.isdigit():
            return int(stripped)
    return None


def coerce_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    try:
        converted = pd.to_datetime(value)
    except Exception:  # pylint: disable=broad-except
        return None
    if isinstance(converted, pd.Timestamp):
        if pd.isna(converted):
            return None
        return converted.to_pydatetime()
    return None


def resolve_session_year(session: fastf1.core.Session, fallback: Optional[int] = None) -> Optional[int]:
    event = session.event
    for candidate in ("Year", "year", "Season", "season"):
        year = coerce_year(event_get(event, candidate))
        if year is not None:
            return year

    for candidate in (
        "EventDate",
        "EventDateUtc",
        "StartDate",
        "EndDate",
        "SessionDate",
    ):
        dt = coerce_datetime(event_get(event, candidate))
        if dt is not None:
            return dt.year

    dt = coerce_datetime(getattr(session, "start_time", None))
    if dt is not None:
        return dt.year

    year = coerce_year(getattr(session, "season", None))
    if year is not None:
        return year

    return fallback


def event_to_dict(event: Any) -> dict[str, Any]:
    if event is None:
        return {}
    if hasattr(event, "to_dict"):
        return event.to_dict()
    if isinstance(event, dict):
        return dict(event)
    if hasattr(event, "_asdict"):
        return event._asdict()
    if hasattr(event, "items"):
        return dict(event.items())
    if hasattr(event, "__dict__"):
        return {
            key: value
            for key, value in vars(event).items()
            if not key.startswith("_")
        }
    return {}


def export_session_metadata(
    session: fastf1.core.Session,
    output_dir: Path,
    default_year: Optional[int] = None,
    default_round: Optional[int] = None,
    store_db: bool = False,
    session_label: str = "",
) -> None:
    event_data = event_to_dict(session.event)
    championship_year = resolve_session_year(session, fallback=default_year)
    round_number = coerce_int(event_get(session.event, "RoundNumber", default_round))
    session_info = session.session_info or {}

    metadata = {
        "session_name": session.name,
        "session_type": session_info.get("SessionType"),
        "event": event_data,
        "session_info": session_info,
        "championship_year": championship_year,
        "round_number": round_number if round_number is not None else default_round,
        "circuit_info": event_to_dict(getattr(session, "circuit_info", None)),
        "timing_app_data_status": getattr(session, "timing_app_data_status", None),
        "timing_data_status": getattr(session, "timing_data_status", None),
        "drivers": {},
    }

    for driver in session.drivers:
        metadata["drivers"][driver] = event_to_dict(session.get_driver(driver))

    info_path = output_dir / "session_info.json"
    info_path.parent.mkdir(parents=True, exist_ok=True)
    info_path.write_text(json.dumps(metadata, indent=2, default=safe_json_default))
    logging.info("Saved %s", info_path)

    if store_db and DB_AVAILABLE:
        # Prepare session data for DB
        official_name = (
            event_get(session.event, "OfficialEventName")
            or event_get(session.event, "OfficialName")
            or session_info.get("Meeting", {}).get("OfficialName")
        )
        circuit_name = session_info.get("Meeting", {}).get("Circuit", {}).get("ShortName")

        db_session_data = {
            'session_id': session_label,
            'year': championship_year,
            'round': round_number,
            'event': event_get(session.event, "EventName"),
            'session_type': session.name,
            'date': str(session.date),
            'circuit': circuit_name or event_get(session.event, "Location"),
            'country': event_get(session.event, "Country"),
            'location': event_get(session.event, "Location"),
            'official_name': official_name,
            'tla': session_info.get("Meeting", {}).get("Country", {}).get("Code"),
        }
        db_manager.insert_session_metadata(db_session_data)
        
        # Prepare drivers data
        drivers_list = []
        for driver in session.drivers:
            d_info = session.get_driver(driver)
            drivers_list.append(d_info)
        if drivers_list:
            drivers_df = pd.DataFrame(drivers_list)
            db_manager.insert_drivers(drivers_df)


def export_results(session: fastf1.core.Session, output_dir: Path, store_db: bool = False, session_label: str = "") -> None:
    if getattr(session, "results", None) is None:
        logging.warning("Session results not available.")
        return
    
    results_df = session.results.reset_index(drop=True)
    write_dataframe(results_df, output_dir / "session_results")
    
    if store_db and DB_AVAILABLE:
        db_manager.insert_results(results_df, session_label)


def export_laps(session: fastf1.core.Session, output_dir: Path, store_db: bool = False, session_label: str = "") -> None:
    laps = session.laps
    if laps is None or laps.empty:
        logging.warning("No lap data available.")
        return

    laps = laps.reset_index(drop=True)
    write_dataframe(laps, output_dir / "laps")
    
    if store_db and DB_AVAILABLE:
        db_manager.insert_laps(laps, session_label)

    timing_data = getattr(session, "timing_data", None)
    if timing_data is not None and not timing_data.empty:
        write_dataframe(timing_data.reset_index(drop=True), output_dir / "timing_data")

    timing_app_data = getattr(session, "timing_app_data", None)
    if timing_app_data is not None and not timing_app_data.empty:
        write_dataframe(
            timing_app_data.reset_index(drop=True),
            output_dir / "timing_app_data",
        )

    race_control = getattr(session, "session_status", None)
    if race_control is not None and not race_control.empty:
        write_dataframe(race_control.reset_index(drop=True), output_dir / "session_status")

    track_status = getattr(session, "track_status", None)
    if track_status is not None and not track_status.empty:
        write_dataframe(track_status.reset_index(drop=True), output_dir / "track_status")


def export_weather(session: fastf1.core.Session, output_dir: Path, store_db: bool = False, session_label: str = "") -> None:
    weather = getattr(session, "weather_data", None)
    if weather is None or weather.empty:
        logging.warning("No weather data available.")
        return
    
    weather_df = weather.reset_index(drop=True)
    write_dataframe(weather_df, output_dir / "weather")
    
    if store_db and DB_AVAILABLE:
        db_manager.insert_weather(weather_df, session_label)


def export_messages(session: fastf1.core.Session, output_dir: Path) -> None:
    messages = getattr(session, "race_control_messages", None)
    if messages is None or messages.empty:
        logging.warning("No race control messages available.")
        return
    write_dataframe(messages.reset_index(drop=True), output_dir / "race_control_messages")


def export_driver_telemetry(
    session: fastf1.core.Session,
    output_dir: Path,
    drivers: Optional[Iterable[str]] = None,
    store_db: bool = False,
    session_label: str = ""
) -> None:
    if drivers:
        requested = {d.upper() for d in drivers}
    else:
        requested = None

    telemetry_dir = output_dir / "telemetry"
    for driver in session.drivers:
        driver_info = session.get_driver(driver)
        code = driver_info.get("Abbreviation", driver)
        if requested and code.upper() not in requested and driver.upper() not in requested:
            continue

        driver_laps = session.laps.pick_driver(driver)
        if driver_laps.empty:
            logging.warning("No laps for driver %s", driver)
            continue

        try:
            car_data = driver_laps.get_car_data().add_distance()
            write_dataframe(car_data.reset_index(drop=True), telemetry_dir / f"{code}_car_data")
            
            # Store telemetry in DB for fastest lap only
            if store_db and DB_AVAILABLE:
                fastest_lap = driver_laps.pick_fastest()
                if fastest_lap is not None and not pd.isna(fastest_lap['LapNumber']):
                    try:
                        fl_car_data = fastest_lap.get_car_data().add_distance()
                        db_manager.insert_telemetry(fl_car_data, session_label, code, int(fastest_lap['LapNumber']))
                    except Exception as e:
                        logging.warning(f"Failed to insert telemetry for {code}: {e}")

        except Exception as exc:  # pylint: disable=broad-except
            logging.warning("Car telemetry unavailable for %s (%s)", code, exc)

        try:
            pos_data = driver_laps.get_pos_data()
            write_dataframe(pos_data.reset_index(drop=True), telemetry_dir / f"{code}_position_data")
        except Exception as exc:  # pylint: disable=broad-except
            logging.warning("Position telemetry unavailable for %s (%s)", code, exc)

        try:
            channels = driver_laps.get_telemetry()
            write_dataframe(channels.reset_index(drop=True), telemetry_dir / f"{code}_telemetry")
        except Exception as exc:  # pylint: disable=broad-except
            logging.warning("Channel telemetry unavailable for %s (%s)", code, exc)


def export_schedule(year: int, output_dir: Path) -> None:
    schedule = fastf1.get_event_schedule(year)
    write_dataframe(schedule.reset_index(drop=True), output_dir / f"{year}_season_schedule")


def prepare_output_dir(
    base_dir: Path,
    session: fastf1.core.Session,
    default_year: Optional[int] = None,
    default_round: Optional[int] = None,
) -> tuple[Path, str]:
    year = resolve_session_year(session, fallback=default_year)
    event_name = (
        event_get(session.event, "EventName")
        or event_get(session.event, "OfficialName")
        or event_get(session.event, "EventNameOfficial")
        or event_get(session.event, "Circuit", {})
    )

    if isinstance(event_name, dict):
        event_name = event_name.get("Name")

    if not event_name:
        round_number = coerce_int(event_get(session.event, "RoundNumber", default_round))
        if round_number is not None:
            event_name = f"round_{round_number}"
        else:
            event_name = "event"

    parts = [str(year) if year is not None else None, str(event_name), session.name or "session"]
    session_label = sanitize("_".join(part for part in parts if part))
    target = base_dir / session_label
    target.mkdir(parents=True, exist_ok=True)
    return target, session_label


def fetch_session(
    year: int,
    event: Optional[str] = None,
    round_number: Optional[int] = None,
    session_type: str = "Race",
    output_dir: Path = Path("data"),
    cache_dir: Path = Path(".fastf1-cache"),
    skip_telemetry: bool = False,
    include_schedule: bool = False,
    drivers: Optional[Iterable[str]] = None,
    store_db: bool = False,
) -> Path:
    """
    Programmatic entry point to fetch session data.
    Returns the path to the session output directory.
    """
    enable_cache(cache_dir.expanduser())
    
    if store_db and DB_AVAILABLE:
        db_manager.initialize_database()

    session = get_session(
        year,
        event,
        round_number,
        session_type,
        load_telemetry=not skip_telemetry,
    )

    out_path, session_label = prepare_output_dir(
        output_dir.expanduser(),
        session,
        default_year=year,
        default_round=round_number,
    )
    logging.info("Saving artefacts to %s", out_path)

    export_session_metadata(
        session,
        out_path,
        default_year=year,
        default_round=round_number,
        store_db=store_db,
        session_label=session_label,
    )
    export_results(session, out_path, store_db=store_db, session_label=session_label)
    export_laps(session, out_path, store_db=store_db, session_label=session_label)
    export_weather(session, out_path, store_db=store_db, session_label=session_label)
    export_messages(session, out_path)

    if not skip_telemetry:
        export_driver_telemetry(session, out_path, drivers, store_db=store_db, session_label=session_label)
    else:
        logging.info("Per-driver telemetry export skipped by request.")

    if include_schedule:
        export_schedule(year, output_dir.expanduser())

    logging.info("Data export completed successfully.")
    return out_path


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    fetch_session(
        year=args.year,
        event=args.event,
        round_number=args.round,
        session_type=args.session,
        output_dir=args.output_dir,
        cache_dir=args.cache_dir,
        skip_telemetry=args.skip_telemetry,
        include_schedule=args.include_schedule,
        drivers=args.drivers,
        store_db=args.store_db,
    )


if __name__ == "__main__":
    main()
