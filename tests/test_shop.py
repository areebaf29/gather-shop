import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cart as cart_mod
import currency
import product_images as pi
from recsys import Recommender
from test_recsys import toy_log


def test_inr_conversion_and_format():
    assert currency.to_inr(2.50) == 305          # 2.50 GBP * 122
    assert currency.to_inr(10.00) == 1220
    assert currency.inr_str(2.50) == "₹305"
    assert currency.inr_str(10.00) == "₹1,220"
    assert currency.inr_str(1000.00) == "₹1,22,000"   # Indian digit grouping


def test_cart_helpers():
    c = cart_mod.add({}, "85123A")
    c = cart_mod.add(c, "85123A")
    c = cart_mod.add(c, "20725")
    assert c == {"85123A": 2, "20725": 1}
    assert cart_mod.count(c) == 3
    c = cart_mod.set_qty(c, "20725", 0)
    assert "20725" not in c
    c = cart_mod.remove(c, "85123A")
    assert c == {}
    parsed = cart_mod.parse_cart_param("85123A, 20725 ,85123a")
    assert parsed == {"85123A": 2, "20725": 1}
    total = cart_mod.total_inr({"85123A": 2, "20725": 1},
                               {"85123A": 2.50, "20725": 10.00},
                               currency.GBP_TO_INR)
    assert total == round((2 * 2.50 + 10.00) * currency.GBP_TO_INR)


def test_category_mapping_and_assets():
    cases = {
        "WHITE HANGING HEART T-LIGHT HOLDER": "hearts",
        "JUMBO BAG RED RETROSPOT": "bags",
        "REGENCY CAKESTAND 3 TIER": "baking",
        "PARTY BUNTING": "party",
        "CHRISTMAS BAUBLE SET": "seasonal",
        "SILVER CHARM BRACELET": "jewellery",
        "SET OF 3 CAKE TINS PANTRY DESIGN": "baking",
        "WOODEN PICTURE FRAME": "decor",
        "PACK OF 72 RETROSPOT CAKE CASES": "baking",
        "ENAMEL BREAD BIN CREAM": "kitchen",
        "XYZ UNMATCHED THING": "other",
    }
    for name, expected in cases.items():
        assert pi.category_for(name) == expected, name
    for key, _label, _kws in pi.CATEGORIES:
        assert os.path.exists(pi.image_path(key)), key


def test_simple_names():
    assert pi.simple_name("WHITE HANGING HEART T-LIGHT HOLDER") == \
        "White Hanging Heart Tealight Holder"
    assert pi.simple_name("Lunch Bag  Black Skull.") == "Lunch Bag Black Skull"
    assert pi.simple_name("Set Of 3 Cake Tins Pantry Design") == \
        "Set Of 3 Cake Tins Pantry"
    assert "  " not in pi.simple_name("Jumbo  Bag   Red  Retrospot")


def test_suggestions_refresh_with_basket():
    rec = Recommender(toy_log(), svd_dim=3)
    recs_one = [r["code"] for r in rec.for_basket(["10001"], k=4)]
    recs_two = [r["code"] for r in rec.for_basket(["10001", "10006"], k=4)]
    assert recs_one != recs_two                      # refresh on add
    assert "10001" not in recs_one                   # never suggest the cart itself
    assert not {"10001", "10006"} & set(recs_two)
    assert rec.for_basket([], k=3)[0]["reason"].startswith("Popular")


def test_badge_counts_match_data():
    rec = Recommender(toy_log(), svd_dim=3)
    i = rec.cat.index["10001"]
    # 10001 is in orders A0-A39, C40-C59, E60-E89 -> 40+20+30 orders
    assert int(rec.item_orders[i]) == 90


def test_featured_images_present():
    d = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "products")
    images = {f[:-4] for f in os.listdir(d) if f.endswith(".jpg")}
    assert len(images) == 161                    # top 150 bestsellers + 11 bath products
    bath = {"20961", "20963", "20966", "21106", "21107", "21944",
            "21945", "23076", "23077", "23078", "23445"}
    assert bath <= images                        # every bath product has its own image


def test_a_negative_quantity_cannot_leave_a_negative_line():
    c = cart_mod.add({}, "85123A", 2)
    c = cart_mod.add(c, "85123A", -1)
    assert c == {"85123A": 1}
    assert cart_mod.add(c, "85123A", -1) == {}
    assert cart_mod.add({}, "85123A", -3) == {}


def test_a_very_long_cart_parameter_is_capped():
    """The cart comes from the address bar, so anyone can write it."""
    parsed = cart_mod.parse_cart_param(",".join(["85123A"] * 500))
    assert sum(parsed.values()) == cart_mod.MAX_CART_LINES


def test_the_total_is_the_sum_of_the_lines():
    """The cart page adds up rounded lines; the helper used to round the sum."""
    prices = {"85123A": 0.424, "20725": 0.424}
    cart = {"85123A": 1, "20725": 1}
    lines = [cart_mod.line_inr(prices[c], q, currency.GBP_TO_INR) for c, q in cart.items()]
    assert cart_mod.total_inr(cart, prices, currency.GBP_TO_INR) == sum(lines)
    # the two rules really do differ here, so this is not a vacuous check
    assert round(sum(prices[c] * q for c, q in cart.items()) * currency.GBP_TO_INR) != sum(lines)


def test_an_unpriced_line_is_left_out_rather_than_crashing():
    prices = {"85123A": 0.42}
    assert cart_mod.total_inr({"85123A": 1, "GONE": 2}, prices, currency.GBP_TO_INR) == cart_mod.line_inr(
        prices["85123A"], 1, currency.GBP_TO_INR)
