"""Calls the shop makes for inputs the demo data does not contain.

An empty cart, a stale link and a brand-new shopper all reach the recommender in
the app, and each used to end in a ValueError or a KeyError.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pytest
from recsys import Recommender
from test_recsys import toy_log


@pytest.fixture(scope="module")
def rec():
    return Recommender(toy_log())


def test_an_empty_basket_falls_back_to_popular_items(rec):
    out = rec.for_basket([])
    assert out
    assert all(item["reason"].startswith("Popular with shoppers") for item in out)


def test_a_basket_of_unknown_codes_falls_back_to_popular_items(rec):
    # A shared link with a retired stock code used to raise ValueError.
    out = rec.for_basket(["ZZZZ", "YYYY"])
    assert out
    assert all("code" in item and "name" in item for item in out)


def test_a_customer_with_no_history_gets_popular_items(rec):
    # Used to raise KeyError on the customer index.
    out = rec.for_customer(99999)
    assert out
    assert all("code" in item for item in out)


def test_asking_for_more_items_than_the_catalogue_holds_is_clamped(rec):
    out = rec.for_basket(["10001"], k=500)
    assert len(out) == len({item["code"] for item in out})
    assert 0 < len(out) < 500


def test_the_normal_paths_still_return_recommendations(rec):
    assert rec.for_basket(["10001"])
    assert rec.for_customer(0)
