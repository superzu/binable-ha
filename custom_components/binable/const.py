"""Costanti dell'integrazione binable."""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Final

DOMAIN: Final = "binable"

API_URL: Final = "https://binable.app/api/fetch"
SITE_URL: Final = "https://binable.app"
API_KEY_URL: Final = "https://binable.app/en/key/create"

CONF_STREET: Final = "street"
CONF_HOUSE_NUMBER: Final = "house_number"
CONF_ZIP: Final = "zip"
CONF_CITY: Final = "city"
CONF_COUNTRY: Final = "country"
CONF_SCAN_INTERVAL_HOURS: Final = "scan_interval_hours"

DEFAULT_COUNTRY: Final = "IT"
DEFAULT_SCAN_INTERVAL_HOURS: Final = 6
MIN_SCAN_INTERVAL_HOURS: Final = 1
MAX_SCAN_INTERVAL_HOURS: Final = 24
# Attesa minima dopo un 429 se il server non indica quando riprovare.
RATE_LIMIT_FALLBACK: Final = timedelta(hours=1)

# Tipi di rifiuto restituiti dall'API (chiavi di FetchResult) e relative icone.
WASTE_TYPES: Final[dict[str, str]] = {
    "paper": "mdi:package-variant",
    "bio": "mdi:leaf",
    "residualWaste": "mdi:trash-can",
    "residualWasteLessFrequent": "mdi:trash-can-outline",
    "residualWasteContainer": "mdi:delete-variant",
    "residualWasteContainerLessFrequent": "mdi:delete-outline",
    "reusableMaterials": "mdi:recycle",
    "glassContainer": "mdi:bottle-wine",
    "collectionStation": "mdi:map-marker-radius",
    "christmasTree": "mdi:pine-tree",
    "toxic": "mdi:biohazard",
    "diaper": "mdi:baby-face-outline",
    "hedgeTreeTrimming": "mdi:tree",
    "fleaMarket": "mdi:sofa",
}

# Nomi leggibili usati negli eventi del calendario e nei sensori "oggi/domani"
# (le entità usano invece le traduzioni in translations/*.json).
WASTE_NAMES: Final[dict[str, dict[str, str]]] = {
    "it": {
        "paper": "Carta e cartone",
        "bio": "Organico",
        "residualWaste": "Indifferenziato",
        "residualWasteLessFrequent": "Indifferenziato (intervallo lungo)",
        "residualWasteContainer": "Indifferenziato (cassonetto)",
        "residualWasteContainerLessFrequent": "Indifferenziato (cassonetto, intervallo lungo)",
        "reusableMaterials": "Plastica / multimateriale",
        "glassContainer": "Vetro",
        "collectionStation": "Ecocentro / punto di raccolta",
        "christmasTree": "Alberi di Natale",
        "toxic": "Rifiuti pericolosi",
        "diaper": "Pannolini",
        "hedgeTreeTrimming": "Sfalci e potature",
        "fleaMarket": "Ingombranti / mercatino",
    },
    "en": {
        "paper": "Paper",
        "bio": "Organic waste",
        "residualWaste": "Residual waste",
        "residualWasteLessFrequent": "Residual waste (long interval)",
        "residualWasteContainer": "Residual waste (container)",
        "residualWasteContainerLessFrequent": "Residual waste (container, long interval)",
        "reusableMaterials": "Recyclables",
        "glassContainer": "Glass",
        "collectionStation": "Collection station",
        "christmasTree": "Christmas trees",
        "toxic": "Hazardous waste",
        "diaper": "Diapers",
        "hedgeTreeTrimming": "Garden waste",
        "fleaMarket": "Bulky waste / flea market",
    },
}


def waste_name(waste_type: str, language: str | None) -> str:
    """Nome leggibile del tipo di rifiuto nella lingua di Home Assistant."""
    lang = (language or "en").split("-")[0].lower()
    names = WASTE_NAMES.get(lang, WASTE_NAMES["en"])
    return names.get(waste_type, waste_type)


def translation_key(waste_type: str) -> str:
    """residualWasteContainer -> residual_waste_container (chiave di traduzione valida)."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", waste_type).lower()
