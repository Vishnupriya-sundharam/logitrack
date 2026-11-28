"""Shared helpers: project paths, database connectivity and file loaders."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "cleaned"
SQL_DIR = ROOT / "sql"
REPORT_DIR = ROOT / "reports"

# Load order respects foreign keys (parents first).
TABLES = ["warehouses", "drivers", "vehicles", "routes", "shipments", "deliveries", "feedback"]
PRIMARY_KEYS = {
    "warehouses": "warehouse_id", "drivers": "driver_id", "vehicles": "vehicle_id",
    "routes": "route_id", "shipments": "shipment_id", "deliveries": "delivery_id",
    "feedback": "feedback_id",
}
DATE_COLUMNS = {
    "drivers": ["join_date"], "shipments": ["shipment_dt"],
    "deliveries": ["actual_dt"], "feedback": ["feedback_dt"],
}


# ----------------------------------------------------------------- database
def _load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:  # python-dotenv is optional
        pass


def get_database_url() -> str:
    """Read the DB URL from the environment (no hard-coded credentials)."""
    _load_env()
    url = os.getenv("LOGITRACK_DB_URL")
    return url or f"sqlite:///{(ROOT / 'data' / 'logitrack.db').as_posix()}"


def ensure_database(url: str | None = None) -> None:
    """Create the MySQL database if it does not exist (no-op for SQLite)."""
    url = url or get_database_url()
    parsed = make_url(url)
    if parsed.get_backend_name() != "mysql":
        return
    server_url = URL.create(parsed.drivername, parsed.username, parsed.password,parsed.host, parsed.port, query=parsed.query)
    server_engine = create_engine(server_url)
    with server_engine.begin() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{parsed.database}`"))
    server_engine.dispose()


def get_engine(url: str | None = None) -> Engine:
    url = url or get_database_url()
    engine = create_engine(url, pool_pre_ping=True)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_fk(dbapi_conn, _record):  # enforce FK constraints in SQLite
            dbapi_conn.execute("PRAGMA foreign_keys=ON")
    return engine


def run_sql_script(engine: Engine, path: Path) -> None:
    """Execute a .sql file made of ';'-separated statements."""
    lines = [ln for ln in Path(path).read_text().splitlines() if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


# ------------------------------------------------------------------- files
def find_raw_file(table: str) -> Path:
    for name in (f"logitrack_{table}_expanded.csv", f"logitrack_{table}.csv"):
        path = RAW_DIR / name
        if path.exists():
            return path
    raise FileNotFoundError(f"No raw CSV for '{table}' in {RAW_DIR}")


def load_raw(table: str) -> pd.DataFrame:
    return pd.read_csv(find_raw_file(table))


def load_all_raw() -> dict[str, pd.DataFrame]:
    return {t: load_raw(t) for t in TABLES}


def load_cleaned(table: str) -> pd.DataFrame:
    df = pd.read_csv(CLEAN_DIR / f"{table}.csv", parse_dates=DATE_COLUMNS.get(table, []))
    if table == "feedback":
        df["rating"] = df["rating"].astype("Int64")
    return df


def load_all_cleaned() -> dict[str, pd.DataFrame]:
    return {t: load_cleaned(t) for t in TABLES}
