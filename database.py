import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import libsql
import streamlit as st

# Used only when no Turso credentials are found, e.g. for local testing.
LOCAL_DB_PATH = Path(__file__).parent / "ontology_mapper.db"

# Columns added after the table was first created. init_db() adds any that an
# existing table is missing, so existing data is kept and old rows get NULL.
# To record another field later: add it here and to save_mapping().
ADDED_COLUMNS = {
    "platform": "INTEGER",  # 1-5, names in config.PLATFORMS
    "institution": "TEXT",
}


def _turso_credentials():
    """Return (url, token) from .streamlit/secrets.toml, or (None, None)."""
    try:
        return (
            st.secrets.get("TURSO_DATABASE_URL"),
            st.secrets.get("TURSO_AUTH_TOKEN"),
        )
    except FileNotFoundError:
        # No secrets.toml at all.
        return None, None


def using_turso():
    """True if the app is saving to Turso rather than the local test file."""
    url, token = _turso_credentials()
    return bool(url and token)


def get_connection():
    url, token = _turso_credentials()
    if url and token:
        return libsql.connect(database=url, auth_token=token)
    return libsql.connect(str(LOCAL_DB_PATH))


def init_db():
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ontology_mappings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                researcher TEXT,
                research_group TEXT NOT NULL,
                searched_term TEXT NOT NULL,
                ontologies TEXT NOT NULL,
                result_iris TEXT NOT NULL,
                result_labels TEXT NOT NULL,
                selected_iri TEXT,
                selected_label TEXT,
                selected_ontology TEXT,
                status TEXT NOT NULL,
                notes TEXT,
                timestamp TEXT NOT NULL
            )
            """
        )

        existing = {
            row[1] for row in conn.execute("PRAGMA table_info(ontology_mappings)").fetchall()
        }
        for name, sql_type in ADDED_COLUMNS.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE ontology_mappings ADD COLUMN {name} {sql_type}")

        conn.commit()


def save_mapping(
    researcher,
    platform,
    institution,
    research_group,
    searched_term,
    ontologies,
    result_iris,
    result_labels,
    selected_iri,
    selected_label,
    selected_ontology,
    status,
    notes,
):
    row = {
        "researcher": researcher,
        "platform": platform,
        "institution": institution,
        "research_group": research_group,
        "searched_term": searched_term,
        "ontologies": json.dumps(ontologies),
        "result_iris": json.dumps(result_iris),
        "result_labels": json.dumps(result_labels),
        "selected_iri": selected_iri,
        "selected_label": selected_label,
        "selected_ontology": selected_ontology,
        "status": status,
        "notes": notes,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    columns = ", ".join(row)
    placeholders = ", ".join("?" for _ in row)

    with closing(get_connection()) as conn:
        conn.execute(
            f"INSERT INTO ontology_mappings ({columns}) VALUES ({placeholders})",
            tuple(row.values()),
        )
        conn.commit()