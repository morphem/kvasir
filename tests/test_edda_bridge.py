"""Check the local model card bundle and its API response."""

import json
from importlib.resources import files
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from kvasir.api import app
from kvasir.edda import CARDS
from kvasir.naming import model_key


def test_edda_bundle_uses_canonical_model_keys():
    bundle = files("kvasir").joinpath("edda_map.json")
    models = json.loads(bundle.read_text(encoding="utf-8"))["models"]

    assert models
    assert CARDS.keys() == models.keys()
    for key, card in CARDS.items():
        assert model_key(key) == model_key(card["name"]) == key
        assert set(card) == {"id", "name", "vendor", "url", "cardDate"}
        assert all(card.values())
        url = urlsplit(card["url"])
        assert (url.scheme, url.netloc) == ("https", "edda.blinkneuron.eu")
        assert url.path == f"/models/{card['id']}/"
        assert not url.query and not url.fragment


@pytest.mark.parametrize("show_all", ["0", "1"])
def test_view_includes_edda_cards(show_all):
    with TestClient(app) as client:
        response = client.get("/api/view", params={"all": show_all})

    assert response.status_code == 200
    cards = response.json()["edda_cards"]
    assert cards == CARDS
    assert cards["opus-5.5"]["url"] == "https://edda.blinkneuron.eu/models/claude-opus-5-5/"
    assert cards["qwen4.35b-a3b"]["url"] == "https://edda.blinkneuron.eu/models/qwen4-35b-a3b/"
    assert cards["qwen4.35b-a3b"]["vendor"] == "qwen"
