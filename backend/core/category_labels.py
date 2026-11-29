SPANISH_CATEGORY_LABELS = {
    "groceries": "supermercado",
    "fast_food": "comida rápida",
    "restaurants": "restaurantes",
    "coffee": "café",
    "delivery": "delivery",
    "health": "salud",
    "pharmacy": "farmacia",
    "fitness": "deporte",
    "transport": "transporte",
    "fuel": "combustible",
    "streaming": "streaming",
    "telecom": "telefonía e internet",
    "utilities": "cuentas básicas",
    "housing": "vivienda",
    "education": "educación",
    "shopping": "compras",
    "electronics": "tecnología",
    "travel": "viajes",
    "entertainment": "entretención",
    "insurance": "seguros",
    "financial": "servicios financieros",
    "pets": "mascotas",
    "other": "otros",
    "subscriptions": "suscripciones",
    "rent": "arriendo",
    "unknown": "sin categoría",
}


def category_label(category: str) -> str:
    """The Spanish word a user reads for a stored category slug."""
    return SPANISH_CATEGORY_LABELS.get(category, category.replace("_", " "))
