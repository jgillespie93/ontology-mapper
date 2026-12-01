# Curated ontology groups. Add/remove ontology IDs here without changing the UI.

ONTOLOGY_GROUPS = {
    "Food": {
        "ontologies": ["foodon", "ons", "cmo"],
        "description": "Food products, food-related concepts, nutrition and measurements.",
    },
    "Crops": {
        "ontologies": ["po", "foodon", "envo", "argo"],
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

PLATFORMS = {
    1: "Sustainable Food",
    2: "Food Safety and Integrity",
    3: "Nutrition & Health",
    4: "Data Modelling",
    5: "Trust in Food Systems",
}

INSTITUTIONS = ["UCD", "UU", "QUB", "UCC", "UoG", "Sheffield", "Oxford", "St. Georges", "Other"]

PLATFORM_GROUPS = {
    1: "Crops",
    2: "Food Safety",
    3: "Nutrition",
    4: "Biological",
    5: "Food",
}