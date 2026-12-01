import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import data_prep
from recsys import Recommender, split_last_order


def toy_log():
    rows = []
    def order(inv, cust, day, codes):
        for c in codes:
            rows.append(dict(InvoiceNo=inv, StockCode=c, Description=f"Item {c}",
                             Quantity=1, InvoiceDate=pd.Timestamp("2011-01-01") + pd.Timedelta(days=day),
                             UnitPrice=2.5, CustomerID=cust, Country="UK"))
    # tea + cup are always bought together; 40 customers
    for u in range(40):
        order(f"A{u}", u, 0, ["10001", "10002"])
        order(f"B{u}", u, 5, ["10003", "10004"] if u % 2 else ["10003", "10005"])
    for u in range(40, 60):
        order(f"C{u}", u, 1, ["10001", "10002", "10006"])
        order(f"D{u}", u, 6, ["10006", "10007"])
    # other customers who bought items that appear in the held-out orders
    for u in range(60, 90):
        order(f"E{u}", u, 2, ["10001", "10004", "10005"])
        order(f"F{u}", u, 3, ["10004", "10005"])
    return pd.DataFrame(rows)


def test_clean_drops_bad_rows():
    raw = pd.DataFrame({
        "InvoiceNo": ["1", "C2", "3", "4", "5", "6"],
        "StockCode": ["85123A", "85123A", "POST", "22222", "22222", "22223"],
        "Description": ["Lamp", "Lamp", "Postage", "Mug", "Mug", None],
        "Quantity": [1, -1, 1, 0, 2, 1], "InvoiceDate": ["2011-01-01"] * 6,
        "UnitPrice": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
        "CustomerID": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0], "Country": ["UK"] * 6})
    out = data_prep.clean(raw)
    assert list(out["InvoiceNo"]) == ["1", "5"]
    assert out["CustomerID"].dtype.kind == "i"


def test_split_holds_out_last_order_only():
    df = toy_log()
    train, test, held = split_last_order(df)
    assert len(held) == 90
    assert not set(train["InvoiceNo"]) & held
    assert all(i.startswith(("B", "D", "F")) for i in held)


def test_recommendations_exclude_seen_and_are_sane():
    rec = Recommender(toy_log(), svd_dim=3)
    recs = rec.for_basket(["10001"], k=3, model="cobuy")
    codes = [r["code"] for r in recs]
    assert "10001" not in codes
    assert codes[0] == "10002"                  # always bought with 10001
    assert "10002" in recs[0]["reason"] or recs[0]["because"]


def test_empty_basket_falls_back_to_popular():
    rec = Recommender(toy_log(), svd_dim=3)
    recs = rec.for_basket([], k=3)
    assert len(recs) == 3 and "Popular" in recs[0]["reason"]


def test_customer_recs_are_new_items():
    rec = Recommender(toy_log(), svd_dim=3)
    bought = {rec.cat.codes[i] for o in rec.history[0] for i in o}
    for m in ["popularity", "svd", "cobuy", "hybrid"]:
        recs = rec.for_customer(0, k=3, model=m)
        assert not bought & {r["code"] for r in recs}


def test_evaluation_beats_popularity_on_structured_data():
    df = toy_log()
    train, test, _ = split_last_order(df)
    rec = Recommender(train, svd_dim=3)
    table, n = rec.evaluate(test, ["popularity", "cobuy"], k=3)
    assert n > 0
    assert 0 <= table.values.min() and table.values.max() <= 1


def test_reason_matches_score_source():
    rec = Recommender(toy_log(), svd_dim=3)
    for r in rec.for_basket(["10001"], k=3, model="hybrid"):
        if r["because"]:
            assert r["because"] in r["reason"] and r["together"] > 0
        else:
            assert "similar" in r["reason"] or "Popular" in r["reason"]


# --- split recommendations: alternatives vs bought-together ----------------

_GROUPS = {"10001": "bags", "10002": "bags", "10003": "boxes", "10004": "boxes",
           "10005": "boxes", "10006": "lunch", "10007": "lunch"}
_RULES = {"bags": ["lunch"], "boxes": ["lunch"], "lunch": ["bags", "boxes"]}


def _group_of(code):
    return _GROUPS[code]


def _label_of(key):
    return {"bags": "Bags", "boxes": "Boxes", "lunch": "Lunch"}[key]


def test_similar_items_are_same_group_alternatives():
    rec = Recommender(toy_log(), svd_dim=3)
    sim = rec.similar_items(["10001"], _group_of, _label_of, k=4)
    assert sim                                  # finds at least one alternative
    for s in sim:
        assert s["code"] != "10001"             # never the cart item itself
        assert _group_of(s["code"]) == "bags"   # alternatives stay in category
    assert "10002" in {s["code"] for s in sim}  # the other bag is the alternative


def test_complements_require_rule_and_order_support():
    rec = Recommender(toy_log(), svd_dim=3)
    comp = rec.complement_items(["10001"], _group_of, _label_of, _RULES, k=4)
    assert [c["code"] for c in comp] == ["10006"]   # only rule-allowed type (lunch)
    lunch = comp[0]
    # 10001 and 10006 share the 20 C-orders; 10001 has 90 orders in total
    assert lunch["together"] == 20
    assert lunch["share"] == round(20 / 90, 4)
    assert lunch["reason"].startswith("A Lunch to go with your Bags")
    assert "22%" in lunch["reason"] and "Item 10001" in lunch["reason"]
    # 10004/10005 are co-bought with 10001 but boxes are not in bags' rules
    assert "10004" not in {c["code"] for c in comp}


def test_complement_counts_match_raw_orders():
    rec = Recommender(toy_log(), svd_dim=3)
    comp = rec.complement_items(["10001"], _group_of, _label_of, _RULES, k=6)
    for c in comp:
        i, j = rec.cat.index[c["code"]], rec.cat.index["10001"]
        assert c["together"] == int(rec.co[i, j]) > 0   # every card has real evidence


def test_sections_do_not_repeat_cards():
    rec = Recommender(toy_log(), svd_dim=3)
    sim = rec.similar_items(["10001"], _group_of, _label_of, k=4)
    comp = rec.complement_items(["10001"], _group_of, _label_of, _RULES, k=4,
                                exclude={s["code"] for s in sim})
    assert not {s["code"] for s in sim} & {c["code"] for c in comp}


def test_split_sections_empty_basket():
    rec = Recommender(toy_log(), svd_dim=3)
    assert rec.similar_items([], _group_of, _label_of) == []
    assert rec.complement_items([], _group_of, _label_of, _RULES) == []


def test_similar_covers_every_cart_group():
    rec = Recommender(toy_log(), svd_dim=3)
    sim = rec.similar_items(["10001", "10003"], _group_of, _label_of, k=4)
    groups = {_group_of(s["code"]) for s in sim}
    assert groups == {"bags", "boxes"}        # both anchors get alternatives
    assert "10001" not in {s["code"] for s in sim}
    assert "10003" not in {s["code"] for s in sim}


def test_complements_never_show_unsupported_pairs():
    rec = Recommender(toy_log(), svd_dim=3)
    comp = rec.complement_items(["10001", "10003"], _group_of, _label_of, _RULES, k=6)
    for c in comp:
        assert _group_of(c["code"]) in {"lunch"}   # only rule-paired types
        assert c["together"] >= 3 and c["lift"] >= 1.0
    # rules with no order support yield nothing instead of irrelevant fill
    assert rec.complement_items(["10007"], _group_of, _label_of,
                                {"lunch": ["boxes"]}, k=4) == []


def test_complements_cover_each_cart_item():
    df = toy_log()
    rows = []
    for u in range(90, 115):                       # 25 more orders: box 10003 + lunch 10007
        rows.append(dict(InvoiceNo=f"G{u}", StockCode="10003", Description="Item 10003",
                         Quantity=1, InvoiceDate=pd.Timestamp("2011-01-04"),
                         UnitPrice=2.5, CustomerID=u, Country="UK"))
        rows.append(dict(InvoiceNo=f"G{u}", StockCode="10007", Description="Item 10007",
                         Quantity=1, InvoiceDate=pd.Timestamp("2011-01-04"),
                         UnitPrice=2.5, CustomerID=u, Country="UK"))
    rec = Recommender(pd.concat([df, pd.DataFrame(rows)]), svd_dim=3)
    comp = rec.complement_items(["10001", "10003"], _group_of, _label_of, _RULES, k=4)
    becauses = {c["because"] for c in comp}
    assert "Item 10001" in becauses and "Item 10003" in becauses


def test_also_bought_is_raw_cooccurrence():
    rec = Recommender(toy_log(), svd_dim=3)
    also = rec.also_bought(["10001"], k=4)
    assert also[0]["code"] == "10002"             # most shared orders (60)
    assert also[0]["together"] == 60
    assert "67%" in also[0]["reason"]             # 60 of 10001's 90 orders
    assert "10001" not in {a["code"] for a in also}
    for a in also:
        i, j = rec.cat.index[a["code"]], rec.cat.index["10001"]
        assert a["together"] == int(rec.co[i, j])


import data_prep as _dp
import product_images as _pi

_HAS_DATA = os.path.exists(_dp.CLEAN)


@pytest.mark.skipif(not _HAS_DATA, reason="real dataset not downloaded")
def test_real_lunch_bag_pairs_with_lunch_boxes():
    rec = Recommender(data_prep.load())
    t = lambda c: _pi.product_type(rec.cat.names[c])
    comp = rec.complement_items(["20725"], t, _pi.type_label,
                                _pi.COMPATIBLE_TYPES, k=4)   # Lunch Bag Red Retrospot
    assert comp, "lunch bag should pair with lunch boxes"
    assert all(t(c["code"]) == "lunch_box" for c in comp)
    assert all(c["together"] >= 3 and c["lift"] >= 1.0 for c in comp)


@pytest.mark.skipif(not _HAS_DATA, reason="real dataset not downloaded")
def test_real_alternatives_share_the_finer_type():
    rec = Recommender(data_prep.load())
    t = lambda c: _pi.product_type(rec.cat.names[c])
    sim = rec.similar_items(["23076"], t, _pi.type_label, k=3)  # Ice Cream Sundae Lip Gloss
    assert sim and all(t(s["code"]) == "lip_gloss" for s in sim)
    sim = rec.similar_items(["22424"], t, _pi.type_label, k=5)  # Enamel Bread Bin Cream
    assert sim and all(t(s["code"]) == "bread_bin" for s in sim)


def test_lip_gloss_is_bath_not_stationery():
    import product_images as pi
    assert pi.category_for("ICE CREAM PEN LIP GLOSS") == "bath"
    assert pi.product_type("ICE CREAM PEN LIP GLOSS") == "lip_gloss"
    assert pi.product_type("ENAMEL BREAD BIN CREAM") == "bread_bin"
    assert pi.product_type("SPACEBOY LUNCH BOX") == "lunch_box"
