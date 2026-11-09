import re
from pathlib import Path

import streamlit as st

from database import init_db, save_mapping, using_turso
from ols_client import search_ols
from config import INSTITUTIONS, ONTOLOGY_GROUPS, PLATFORMS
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
        "show_no_match",
        "spelling_suggestion",
    ):
        st.session_state.pop(key, None)


# --- Flash message after a mapping is saved ---
if "save_message" in st.session_state:
    st.success(st.session_state.pop("save_message"))

st.title("Ontology Mapper")
st.caption("Search curated ontology groups through EMBL-EBI OLS4 and record the selected concept.")

# --- Sidebar ---
with st.sidebar:
    st.header("About you")
    researcher = st.text_input(
        "Researcher",
        placeholder="e.g. James Gillespie",
    )

    platform = st.selectbox(
        "Platform",
        list(PLATFORMS),
        index=None,  # no default, so researchers have to choose
        placeholder="Select your platform",
        format_func=lambda n: f"{n}. {PLATFORMS[n]}",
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

# --- Nothing can be searched or recorded until the researcher's details are complete ---
if not (researcher.strip() and platform and institution):
    st.info("To start, enter your name and choose your platform and institution in the sidebar.")
    st.stop()

# --- Search screen ---
# term = st.text_input(
#     "Research term",
#     placeholder="e.g. whole milk, dietary fibre, wheat, aflatoxin",
#     value=st.session_state.get("current_term", ""),
# )

# search_clicked = st.button(
#     "Search",
#     type="primary",
#     disabled=not term.strip(),
# )

# if search_clicked:
#     query = term.strip()

#     with st.spinner("Searching OLS4..."):
#         try:
#             results = search_ols(
#                 query=query,
#                 ontologies=group_config["ontologies"],
#                 rows=rows,
#                 local_only=local_only,
#             )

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

        # Clear any previous no-match UI state.
        st.session_state.pop("show_no_match", None)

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


def record(status, candidates=(), selected=None, notes=None):
    """Save one decision for the current search, with the researcher's details."""
    save_mapping(
        researcher=researcher.strip(),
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
        status=status,
        notes=notes,
    )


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
            record("no_match")

            # Return to a clean search screen.
            st.session_state["save_message"] = (
                f"Recorded “{search_term}” as having no suitable match."
            )
            _reset_search_state()
            st.rerun()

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
                        record("selected", candidates=results, selected=result)

                        st.session_state["save_message"] = (
                            f"Saved mapping: “{search_term}” → "
                            f"“{result['label']}” ({result['ontology']})."
                        )

                        # Clear all candidate results immediately after
                        # selection so the user cannot select another result
                        # from the same search.
                        _reset_search_state()
                        st.rerun()

        if st.button("None of these are appropriate"):
            st.session_state["show_no_match"] = True

        if st.session_state.get("show_no_match"):
            notes = st.text_input(
                "Optional note",
                placeholder="Why was there no suitable ontology concept?",
            )

            if st.button("Record no match", type="secondary"):
                record("no_match", candidates=results, notes=notes or None)

                st.session_state["save_message"] = (
                    f"Recorded “{search_term}” as having no suitable match."
                )

                _reset_search_state()
                st.rerun()