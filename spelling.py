"""Spelling suggestions from NCBI ESpell, used when OLS4 finds nothing.

OLS4 has no typo tolerance, so a misspelt term returns zero results.
ESpell corrects terms against PubMed's vocabulary, which covers most
food, chemical and biomedical terms (e.g. "alfatoxins" -> "aflatoxins").
"""

import xml.etree.ElementTree as ET

import requests

ESPELL_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/espell.fcgi"


def suggest_spelling(term, email=None, timeout=5):
    """Return a corrected spelling of `term`, or None if there is none.

    Never raises: if NCBI is slow or unavailable, the app simply shows no
    suggestion. NCBI asks callers to identify themselves with `tool` and,
    ideally, a contact `email`.
    """
    params = {"db": "pubmed", "term": term, "tool": "ontology_mapper"}
    if email:
        params["email"] = email

    try:
        response = requests.get(ESPELL_URL, params=params, timeout=timeout)
        response.raise_for_status()
        corrected = ET.fromstring(response.content).findtext("CorrectedQuery")
    except (requests.RequestException, ET.ParseError):
        return None

    corrected = (corrected or "").strip()
    if corrected and corrected.lower() != term.strip().lower():
        return corrected
    return None