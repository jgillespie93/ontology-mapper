# Ontology Mapper

Researcher-driven ontology term mapping for the Co-Centre for Sustainable Food Systems using the EMBL-EBI OLS4 API.

## Architecture

- Streamlit UI
- Python OLS4 client
- Turso hosted SQLite database

## Database

Each row represents one terminology curation event.

The database stores:

- original researcher term
- research group
- ontologies searched
- returned IRIs
- returned labels
- selected IRI/label/ontology
- selected/no-match status
- researcher
- timestamp
- optional notes