import html
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from database import init_db, save_mapping, using_turso
from ols_client import search_ols
from config import INSTITUTIONS, ONTOLOGY_GROUPS, PLATFORM_GROUPS, PLATFORMS
from spelling import suggest_spelling

st.set_page_config(page_title="Ontology Mapper", page_icon="🔎", layout="wide")

# --- Branding ---
LOGO = Path("assets/logo-white.svg")
# The white logo disappears on the cream page when the sidebar is collapsed,
# so make a dark-green copy for that state.
logo_dark = re.sub(
    r"#fff(?:fff)?\b|\bwhite\b",
    "#243831",
    LOGO.read_text(),
    flags=re.IGNORECASE,
)

st.logo(
    str(LOGO),             # shown in the dark sidebar
    icon_image=logo_dark,  # shown on the cream page when the sidebar is collapsed
    size="large",
    link="https://foodcocentre.org",
)

@st.cache_resource
def _init_db_once():
    """Create or update the table once per server start, not on every click."""
    init_db()


try:
    _init_db_once()
except Exception as exc:
    st.error(f"Could not connect to the database: {exc}")
    st.stop()

if not using_turso():
    # Without Turso credentials, mappings go to a local file that is wiped
    # whenever a hosted app restarts. Make that impossible to miss.
    st.warning("Turso is not configured: mappings are being saved to a local test database.")


def _reset_search_state():
    """Clear candidate results and return the application to the search screen."""
    for key in (
        "search_results",
        "search_term",
        "search_group",
        "search_ontologies",
        "current_term",
        "spelling_suggestion",
    ):
        st.session_state.pop(key, None)


# Every row saved to the database in this browser session, oldest first. This lives
# only in the session: refreshing the page empties it, but the database keeps everything.
st.session_state.setdefault("session_terms", [])

# Column order for the CSV export: the mapping itself first, context after.
EXPORT_COLUMNS = [
    "searched_term",
    "status",
    "selected_label",
    "selected_obo_id",
    "selected_ontology",
    "selected_definition",
    "selected_iri",
    "data_format",
    "unit",
    "capture_sheet_term",
    "n_samples",
    "notes",
    "research_group",
    "ontologies",
    "result_labels",
    "result_iris",
    "researcher",
    "email",
    "platform",
    "platform_name",
    "institution",
    "timestamp",
]

# Suggestions for the "Data type / format" field; researchers can also type their own.
DATA_FORMATS = [
    "CSV / TSV",
    "Excel (.xlsx)",
    "FASTA",
    "FASTQ",
    "BAM / SAM / CRAM",
    "VCF",
    "mzML / mzXML (mass spectrometry)",
    "JSON",
    "Images",
    "Free text / survey responses",
]


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Catch typos in config.PLATFORM_GROUPS early rather than silently ignoring them.
_unknown_groups = sorted(set(PLATFORM_GROUPS.values()) - set(ONTOLOGY_GROUPS))
if _unknown_groups:
    st.error(
        "config.py: PLATFORM_GROUPS names research areas that aren't in ONTOLOGY_GROUPS: "
        + ", ".join(_unknown_groups)
    )


def _platform_changed():
    """When a platform is chosen, switch the research area to that platform's default.

    The research area stays editable; it only resets when the platform changes again.
    """
    default_group = PLATFORM_GROUPS.get(st.session_state["platform"])
    if default_group in ONTOLOGY_GROUPS:
        st.session_state["research_area"] = default_group


def _plain_text(value):
    """OLS definitions can be lists and contain HTML such as <em>; flatten to plain text."""
    if not value:
        return None
    if isinstance(value, (list, tuple)):
        value = " ".join(str(v) for v in value)
    return html.unescape(re.sub(r"<[^>]+>", "", str(value))).strip() or None


def _session_csv():
    """This session's rows as saved in the database, as CSV bytes Excel opens cleanly."""
    df = pd.DataFrame(st.session_state["session_terms"])
    # Lists are stored as JSON; "a; b; c" is easier to read in a spreadsheet.
    for col in ("ontologies", "result_labels", "result_iris"):
        df[col] = df[col].map(lambda s: "; ".join(json.loads(s)))
    df["platform_name"] = df["platform"].map(PLATFORMS)
    # Keep counts as whole numbers (pandas would otherwise write 12.0 when some are blank).
    for col in ("n_samples",):
        df[col] = df[col].astype("Int64")
    # utf-8-sig adds a byte-order mark so Excel shows accents and symbols correctly.
    return df[EXPORT_COLUMNS].to_csv(index=False).encode("utf-8-sig")


def _show_session_terms():
    """Fixed-height, scrollable list of this session's decisions, newest first, plus export."""
    terms = st.session_state["session_terms"]
    st.markdown(f"**Terms this session ({len(terms)})**")

    # A fixed height makes the box scroll once it fills up.
    with st.container(height=380, border=True):
        if not terms:
            st.caption("Terms you select, or record as having no match, will appear here.")

        for row in reversed(terms):
            if row["selected_label"]:
                detail = f"{row['selected_ontology']} · {row['selected_obo_id'] or '—'}"
                st.markdown(f"**{row['searched_term']}** → {row['selected_label']}  \n:small[:gray[{detail}]]")
            else:
                note = f"  \n:small[:gray[{row['notes']}]]" if row["notes"] else ""
                st.markdown(f"**{row['searched_term']}** → *no match*{note}")

    st.download_button(
        "Export session terms (CSV)",
        data=_session_csv() if terms else b"",
        file_name=f"ontology-mappings_{datetime.now():%Y-%m-%d_%H%M}.csv",
        mime="text/csv",
        icon=":material/download:",
        disabled=not terms,
        on_click="ignore",  # download without reloading the page
        width="stretch",
    )


# --- Sidebar ---
with st.sidebar:
    st.header("About you")
    researcher = st.text_input(
        "Researcher",
        placeholder="e.g. James Gillespie",
    )

    email = st.text_input(
        "Email",
        placeholder="name@institution.ac.uk",
    ).strip().lower()
    email_valid = bool(EMAIL_PATTERN.match(email))
    if email and not email_valid:
        st.error("That doesn't look like an email address.")

    platform = st.selectbox(
        "Platform",
        list(PLATFORMS),
        index=None,  # no default, so researchers have to choose
        placeholder="Select your platform",
        format_func=lambda n: f"{n}. {PLATFORMS[n]}",
        key="platform",
        on_change=_platform_changed,
    )

    institution = st.selectbox(
        "Institution",
        INSTITUTIONS,
        index=None,
        placeholder="Select your institution",
    )
    if institution == "Other":
        # Store the name they type rather than just "Other".
        institution = st.text_input(
            "Institution name",
            placeholder="Enter your institution",
        ).strip() or None

    st.divider()

    st.header("Search configuration")
    group = st.selectbox(
        "Research area",
        list(ONTOLOGY_GROUPS.keys()),
        key="research_area",  # set automatically from the platform, but can be changed
        help="Chosen automatically from your platform. Change it to search a different set of ontologies.",
    )
    group_config = ONTOLOGY_GROUPS[group]

    st.write("**Ontologies searched**")
    st.write(", ".join(group_config["ontologies"]))
    st.caption(group_config["description"])

    st.divider()

    local_only = st.checkbox(
        "Local terms only",
        value=True,
        help="Restrict results to terms defined by the selected ontology rather than imported terms.",
    )
    rows = st.slider("Maximum results", 5, 50, 20)

    st.divider()
    st.caption("Database: Turso" if using_turso() else "Database: local test file")

# --- Page layout: search on the left, this session's terms on the right ---
main_col, terms_col = st.columns([5, 2], gap="large")

with terms_col:
    _show_session_terms()

with main_col:
    # --- Flash message after a mapping is saved ---
    if "save_message" in st.session_state:
        st.success(st.session_state.pop("save_message"))

    st.title("Ontology Mapper")
    st.caption("Search curated ontology groups through EMBL-EBI OLS4 and record the selected concept.")

    # --- Nothing can be searched or recorded until the researcher's details are complete ---
    if not (researcher.strip() and email_valid and platform and institution):
        st.info("To start, enter your name and email, and choose your platform and institution in the sidebar.")
        st.stop()

    # --- Search screen ---
    with st.form("search_form"):
        term = st.text_input(
            "Research term",
            placeholder="e.g. whole milk, dietary fibre, wheat, aflatoxin",
        )
        search_clicked = st.form_submit_button("Search", type="primary")

    def run_search(query):
        """Search OLS4 and store the results. If nothing is found, look for a spelling correction."""
        with st.spinner("Searching OLS4..."):
            try:
                results = search_ols(
                    query=query,
                    ontologies=group_config["ontologies"],
                    rows=rows,
                    local_only=local_only,
                )
            except Exception as exc:
                st.error(f"OLS4 search failed: {exc}")
                st.session_state.pop("search_results", None)
                return

            st.session_state["search_results"] = results
            st.session_state["search_term"] = query
            st.session_state["search_group"] = group
            st.session_state["search_ontologies"] = group_config["ontologies"]
            st.session_state["current_term"] = query

            # OLS4 has no typo tolerance, so only ask for a correction when it finds nothing.
            st.session_state["spelling_suggestion"] = None if results else suggest_spelling(query)

    if search_clicked:
        query = term.strip()
        if not query:
            st.warning("Please enter a search term.")
        else:
            run_search(query)

    # --- Results ---
    results = st.session_state.get("search_results")
    search_term = st.session_state.get("search_term")
    search_group = st.session_state.get("search_group")
    search_ontologies = st.session_state.get("search_ontologies")

    def record(status, candidates=(), selected=None, notes=None, details=None):
        """Save one decision for the current search, with the researcher's details.

        `details` holds the optional fields from the pop-up (format, unit, counts...).
        """
        saved_row = save_mapping(
            **(details or {}),
            researcher=researcher.strip(),
            email=email,
            platform=platform,
            institution=institution,
            research_group=search_group,
            searched_term=search_term,
            ontologies=search_ontologies,
            result_iris=[r["iri"] for r in candidates],
            result_labels=[r["label"] for r in candidates],
            selected_iri=selected["iri"] if selected else None,
            selected_label=selected["label"] if selected else None,
            selected_ontology=selected["ontology"] if selected else None,
            selected_obo_id=(selected.get("obo_id") or selected.get("short_form")) if selected else None,
            selected_definition=_plain_text(selected.get("description")) if selected else None,
            status=status,
            notes=notes,
        )

        # Only reached if the save succeeded, so the box and export never show unsaved terms.
        st.session_state["session_terms"].append(saved_row)

    # on_dismiss="rerun": closing without saving reruns the page, which clears the
    # half-filled fields so they can't be saved against a different term later.
    @st.dialog("Add details about this term", width="large", on_dismiss="rerun")
    def details_dialog(result=None):
        """Optional details collected before a decision is saved. Nothing is saved until Save.

        `result` is the chosen OLS term, or None when recording that nothing matched.
        """
        if result:
            short_id = result.get("obo_id") or result.get("short_form") or "—"
            st.markdown(
                f"**{search_term}** → **{result['label']}**  \n"
                f":small[:gray[{result['ontology']} · {short_id}]]"
            )
        else:
            st.markdown(f"**{search_term}** → *no suitable match*")
        st.caption(
            "Every field is optional: fill in whatever applies to your data. "
            "Nothing is saved until you press Save; closing this window cancels it."
        )

        data_format = st.selectbox(
            "Data type / format",
            DATA_FORMATS,
            index=None,
            accept_new_options=True,  # lets researchers type a format that isn't listed
            placeholder="Choose from the list or type your own",
        )
        unit = st.text_input("Unit of measurement", placeholder="e.g. mg/kg, °C, % w/w")
        capture_sheet_term = st.text_input(
            "Term used on data capture sheet",
            placeholder="The column or field name in your own data",
        )

        st.markdown("**Scale of the data**")
        c_samples = st.columns(3)[0]
        n_samples = c_samples.number_input("Samples", min_value=0, step=1, value=None)

        if result:
            extra_notes = st.text_area("Extra notes")
        else:
            # For no-match records the note also captures why nothing fitted.
            extra_notes = st.text_area(
                "Notes",
                placeholder="Why was there no suitable ontology term? Anything else worth recording?",
            )

        if st.button("Save", type="primary", width="stretch"):
            record(
                "selected" if result else "no_match",
                candidates=results,
                selected=result,
                notes=extra_notes.strip() or None,
                details={
                    "data_format": data_format,
                    "unit": unit.strip() or None,
                    "capture_sheet_term": capture_sheet_term.strip() or None,
                    "n_samples": n_samples,
                },
            )

            if result:
                st.session_state["save_message"] = (
                    f"Saved mapping: “{search_term}” → “{result['label']}” ({result['ontology']})."
                )
            else:
                st.session_state["save_message"] = (
                    f"Recorded “{search_term}” as having no suitable match."
                )

            # Close the pop-up and return to a clean search screen. Clearing the
            # results also stops a second decision being recorded for the same search.
            _reset_search_state()
            st.rerun()

    if results is not None:
        st.divider()
        st.subheader(f"Results for “{search_term}”")
        st.caption(f"{len(results)} candidate(s) · {search_group}")

        if not results:
            st.warning("No ontology terms were found for this query.")

            suggestion = st.session_state.get("spelling_suggestion")
            if suggestion and st.button(f"Did you mean “{suggestion}”?", type="primary"):
                run_search(suggestion)
                st.rerun()

            if st.button("Record as no match", type="secondary"):
                details_dialog()

        else:
            for i, result in enumerate(results):
                with st.container(border=True):
                    c1, c2 = st.columns([5, 1])

                    with c1:
                        st.markdown(f"### {result['label']}")

                        st.write(
                            f"**Ontology:** `{result['ontology']}`  \n"
                            f"**ID:** `{result.get('obo_id') or result.get('short_form') or '—'}`"
                        )

                        if result.get("description"):
                            # OLS descriptions can contain HTML such as <em>...</em>.
                            # The OLS API is a trusted source, so allow its formatting
                            # to be rendered by Streamlit.
                            st.markdown(
                                result["description"],
                                unsafe_allow_html=True,
                            )

                    with c2:
                        if st.button(
                            "Select",
                            key=f"select_{i}",
                            type="primary",
                        ):
                            # Saving happens inside the pop-up, once the details are in.
                            details_dialog(result)

            if st.button("None of these are appropriate"):
                details_dialog()
