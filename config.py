# Curated ontology groups. Add/remove ontology IDs here without changing the UI.

ONTOLOGY_GROUPS = {
    "Food": {
        "ontologies": ["foodon", "ons", "cmo"],
        "description": "Food products, food-related concepts, nutrition and measurements.",
    },
    "Crops": {
        "ontologies": ["po", "foodon", "envo"],
        "description": "Plants, crops, agricultural and environmental concepts.",
    },
    "Food Safety": {
        "ontologies": ["foodon", "cmo", "envo", "chebi"],
        "description": "Food safety, contaminants, hazards, chemicals and measurements.",
    },
    "Nutrition": {
        "ontologies": ["ons", "foodon", "cmo"],
        "description": "Nutrition, dietary concepts and nutritional measurements.",
    },
    "Biological": {
        "ontologies": ["uberon", "cl", "pato", "efo"],
        "description": "Anatomy, biological entities, phenotypes and experimental concepts.",
    },
}
