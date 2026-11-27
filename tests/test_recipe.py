"""Unit tests for recipe.py — JSON-LD walking, ingredient splitting and
the SSRF guard on recipe URLs (literal IPs only; no DNS or network)."""

import asyncio

import pytest

from listo.recipe import _assert_public_url, _split_ingredient, _walk_recipes


def test_split_ingredient_qty_and_name():
    """Leading <number><unit> becomes qty, the rest the name."""
    assert _split_ingredient("200 g de farine") == {
        "name": "farine", "qty": "200 g",
    }
    assert _split_ingredient("2 oignons") == {"name": "oignons", "qty": "2"}
    assert _split_ingredient("1 c. à soupe d'huile") == {
        "name": "huile", "qty": "1 c. à soupe",
    }


def test_split_ingredient_no_qty():
    """A line without a leading number stays whole as the name."""
    assert _split_ingredient("Sel et poivre") == {
        "name": "Sel et poivre", "qty": "",
    }


def test_walk_recipes_finds_nested_recipe():
    """A Recipe inside @graph or a list is found anywhere in the doc."""
    doc = {"@graph": [
        {"@type": "WebPage"},
        {"@type": ["Thing", "Recipe"], "name": "Tarte",
         "recipeIngredient": ["200g farine", "3 pommes"]},
    ]}
    hits = list(_walk_recipes(doc))
    assert len(hits) == 1
    assert hits[0]["name"] == "Tarte"
    assert list(_walk_recipes({"@type": "WebPage"})) == []


def test_public_url_rejects_internal_hosts():
    """Private, loopback and link-local targets are refused."""
    for url in (
        "http://127.0.0.1/x",
        "http://192.168.1.1/x",
        "http://10.0.0.5/x",
        "http://172.16.0.1/x",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/x",
        "http://localhost/x",
    ):
        with pytest.raises(ValueError):
            asyncio.run(_assert_public_url(url))


def test_public_url_accepts_global_literal():
    """A public literal IP passes; a hostless URL is invalid."""
    asyncio.run(_assert_public_url("https://93.184.216.34/recipe"))
    with pytest.raises(ValueError):
        asyncio.run(_assert_public_url("http://"))
