import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import libsql
import streamlit as st

# Used only when no Turso credentials are found, e.g. for local testing.
LOCAL_DB_PATH = Path(__file__).parent / "ontology_mapper.db"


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
        conn.commit()


def save_mapping(
    researcher,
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
    with closing(get_connection()) as conn:
        conn.execute(
            """
            INSERT INTO ontology_mappings (
                researcher,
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
                timestamp
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                researcher,
                research_group,
                searched_term,
                json.dumps(ontologies),
                json.dumps(result_iris),
                json.dumps(result_labels),
                selected_iri,
                selected_label,
                selected_ontology,
                status,
                notes,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()