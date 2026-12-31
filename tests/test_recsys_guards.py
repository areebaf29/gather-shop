"""The guards and fallbacks inside the recommender.

The main tests cover what each section returns for a normal basket. These
cover the branches a normal basket never reaches: an unknown model name, a
product that is not in the catalog, a type with no pairing rules, a section
that would repeat a card, and a capped evaluation.
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recsys import Recommender, split_last_order  # noqa: E402

from test_recsys import _RULES, _group_of, _label_of, toy_log  # noqa: E402


@pytest.fixture(scope="module")
def rec():
    return Recommender(toy_log(), svd_dim=3)


def test_an_unknown_model_name_is_refused(rec):
    with pytest.raises(ValueError, match="nonsense"):
        rec.scores("nonsense", [])


def test_a_code_outside_the_catalog_gives_empty_sections(rec):
    assert rec.also_bought(["NOT-A-CODE"]) == []
    assert rec.similar_items(["NOT-A-CODE"], _group_of, _label_of) == []


def test_a_type_with_no_pairing_rules_produces_nothing(rec):
    def type_of(code):
        return "gift-wrap"

    assert rec.complement_items(["10001"], type_of, lambda t: t, {"bags": ["lunch"]}) == []


def test_excluded_codes_are_not_offered_back(rec):
    sim = rec.similar_items(["10001"], _group_of, _label_of, k=4)
    assert sim, "the toy log should have alternatives for this seed"
    first = sim[0]["code"]
    again = rec.similar_items(["10001"], _group_of, _label_of, k=4, exclude={first})
    assert first not in {s["code"] for s in again}


def test_evaluate_can_be_capped_at_one_customer(rec):
    train, test, _ = split_last_order(toy_log())
    capped = Recommender(train, svd_dim=3)
    table, n = capped.evaluate(test, ["popularity"], k=2, max_customers=1)
    assert n == 1
    assert not table.empty


def test_an_alternative_without_a_strong_share_says_so(rec):
    sim = rec.similar_items(["10003"], _group_of, _label_of, k=6)
    reasons = " ".join(s["reason"] for s in sim)
    assert sim
    assert "similar purchase pattern" in reasons or "also bought in" in reasons.lower()
