import requests

OLS_SELECT_URL = "https://www.ebi.ac.uk/ols4/api/select"


def search_ols(query, ontologies, rows=20, local_only=True):
    """Search OLS4 and return only fields needed by the application."""
    params = {
        "q": query,
        "ontology": ",".join(ontologies),
        "rows": rows,
        "type": "class",
        "local": str(local_only).lower(),
    }

    response = requests.get(
        OLS_SELECT_URL,
        params=params,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()

    docs = payload.get("response", {}).get("docs", [])
    results = []

    for doc in docs:
        iri = doc.get("iri")
        label = doc.get("label")

        if not iri or not label:
            continue

        results.append(
            {
                "iri": iri,
                "label": label,
                "ontology": doc.get("ontology_name")
                or doc.get("ontology_prefix")
                or doc.get("ontology")
                or "Unknown",
                "obo_id": doc.get("obo_id"),
                "short_form": doc.get("short_form"),
                "description": _normalise_description(doc.get("description")),
            }
        )

    return results


def _normalise_description(description):
    if isinstance(description, list):
        return " ".join(str(x) for x in description if x)
    if description:
        return str(description)
    return ""
