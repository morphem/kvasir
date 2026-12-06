"""Model card links from Edda's bundled export."""

import json
from importlib.resources import files

from .naming import vendor_of

# Edda's export omits vendor IDs. Use Edda's IDs for models Kvasir does not classify.
_VENDORS = {
    "minimax-m4": "minimax",
    "muse-spark-open": "meta",
    "qwen4-max": "qwen",
    "qwen4.35b-a3b": "qwen",
}


def _load_cards() -> dict[str, dict[str, str]]:
    bundle = files("kvasir").joinpath("edda_map.json")
    models = json.loads(bundle.read_text(encoding="utf-8"))["models"]
    return {
        key: {
            "id": card["id"],
            "name": card["name"],
            "vendor": card.get("vendor") or _VENDORS.get(key) or vendor_of(key),
            "url": card["url"],
            "cardDate": card["cardDate"],
        }
        for key, card in models.items()
    }


CARDS = _load_cards()
