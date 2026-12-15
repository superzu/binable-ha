"""Risposta reale (ridotta) di /api/fetch per un indirizzo di Chieri, dicembre 2026."""
EMPTY = {"dates": [], "next": None, "nextDays": None, "last": None}


def payload():
    coll = {
        "paper": {"dates": ["2026-12-26"], "next": "2026-12-26", "nextDays": "11", "last": None},
        "bio": {"dates": ["2026-12-15", "2026-12-22", "2026-12-29"], "next": "2026-12-15", "nextDays": "0", "last": None},
        "residualWaste": {"dates": ["2026-12-18"], "next": "2026-12-18", "nextDays": "3", "last": None},
        "residualWasteLessFrequent": EMPTY,
        "glassContainer": EMPTY,
    }
    return {
        "typeMap": {"paper": "Papiermüll"},
        "collections": coll,
        "empty": False,
        "address": {"street": "Andezeno", "houseNumber": "164", "zip": "10023", "city": "Chieri", "country": "IT", "created": None},
        "provider": {"name": "Consorzio Chierese per i Servizi", "uri": "https://www.ccs.to.it/calendari-raccolta"},
        **coll,
    }


USER_INPUT = {
    "street": "Andezeno",
    "house_number": "164",
    "zip": "10023",
    "city": "Chieri",
    "country": "IT",
}
