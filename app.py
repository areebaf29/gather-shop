"""Streamlit app: Gather, a demo gift shop with a next-item recommender.

Pages: Shop (browse, search and filter products, add to cart) and Cart
(cart contents plus suggestions that refresh as the cart changes).
"""
import base64
import html
import os

import pandas as pd
import streamlit as st

import cart as cart_mod
import currency
import data_prep
import product_images as pi
import ratings
from recsys import Recommender

st.set_page_config(page_title="Gather", layout="wide")

def _font_css() -> str:
    """Embed Fraunces (headings, prices) and Inter (text) so the look does not
    depend on an internet connection or on fonts installed on the machine."""
    d = os.path.join(pi.ASSET_DIR, "fonts")
    out = ""
    for fam, fn, weights, rng in [
            ("Fraunces", "Fraunces.woff2", "500 700", "U+0000-00FF,U+0131,U+2000-206F,U+20AC,U+2122"),
            ("Inter", "Inter.woff2", "400 700", "U+0000-00FF,U+0131,U+2000-206F,U+20AC,U+2122"),
            ("Inter", "Inter-ext.woff2", "400 700", "U+0100-02BA,U+20A0-20C0")]:
        p = os.path.join(d, fn)
        if os.path.exists(p):
            with open(p, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            out += (f"@font-face{{font-family:'{fam}';font-weight:{weights};font-style:normal;"
                    f"font-display:swap;unicode-range:{rng};"
                    f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
    return out


CSS = """
<style>
__FONTS__
:root {--ink:#1f1a17; --muted:#8a817a; --line:#ece7e0; --soft:#f7f4ef; --accent:#b4532a;
  --serif:'Fraunces', Georgia, 'Times New Roman', serif;
  --sans:'Inter', 'Segoe UI', system-ui, -apple-system, Roboto, sans-serif;}
html, body, .stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp [data-baseweb] div, .stApp [data-testid="stMarkdownContainer"] div, .stApp [data-testid="stMarkdownContainer"] li,
.stApp [data-testid="stExpander"] summary p {font-family: var(--sans) !important;}
.stApp {background:#fffdfa;}
.block-container {padding-top:1.2rem; max-width:1180px;}
header[data-testid="stHeader"] {display:none;}
.stApp [data-testid="stMarkdownContainer"] .brand, .stApp [data-testid="stMarkdownContainer"] .pprice,
.stApp [data-testid="stMarkdownContainer"] .total, .stApp [data-testid="stMarkdownContainer"] .sectionhead
{font-family: var(--serif) !important;}
/* top bar */
.st-key-topbar {border-bottom:1px solid var(--line); padding-bottom:16px; margin-bottom:14px;}
.st-key-topbar [data-testid="stHorizontalBlock"] {flex-wrap:nowrap !important;
  align-items:center; gap:.5rem;}
.st-key-topbar [data-testid="stColumn"] {min-width:0 !important;}
.brand {font-family:var(--serif) !important; font-size:2.15rem; font-weight:700;
  color:var(--ink); letter-spacing:-0.035em; line-height:2.4rem;}
.brand span {color:var(--accent);}
.tagline {font-size:.82rem; color:var(--muted); letter-spacing:.02em; margin-top:-2px;}
/* filters */
[data-testid="stWidgetLabel"] p {font-size:.72rem !important; font-weight:600;
  letter-spacing:.08em; text-transform:uppercase; color:var(--muted);}
[data-baseweb="input"], [data-baseweb="select"] > div {border-radius:12px !important;}
/* product cards */
.pimg {position:relative; border-radius:16px; overflow:hidden; background:var(--soft);
  box-shadow:0 1px 0 rgba(31,26,23,.04), 0 6px 20px rgba(31,26,23,.06);
  transition:transform .25s ease, box-shadow .25s ease; margin-bottom:12px;}
.pimg:hover {transform:translateY(-3px); box-shadow:0 10px 28px rgba(31,26,23,.12);}
.pimg img {width:100%; display:block; aspect-ratio:1/1; object-fit:cover;}
.pbadge {position:absolute; top:12px; left:12px; background:rgba(255,255,255,.94);
  color:#4a423c; font-size:.72rem; font-weight:600; border-radius:999px;
  padding:4px 11px; letter-spacing:.01em;}
.ptag {position:absolute; bottom:10px; right:10px; background:rgba(31,26,23,.62); color:#fff;
  font-size:.64rem; font-weight:600; border-radius:999px; padding:3px 9px; letter-spacing:.04em;}
.pcat {font-size:.68rem; font-weight:600; color:var(--accent); text-transform:uppercase;
  letter-spacing:.12em;}
.pname {font-weight:600; color:var(--ink); font-size:1.02rem; line-height:1.3;
  min-height:2.6em; margin-top:3px;}
.pprice {font-family:var(--serif) !important; color:var(--ink); font-weight:700;
  font-size:1.4rem; letter-spacing:-0.01em; margin:2px 0 10px;}
.why {color:#6f665f; font-size:.84rem; line-height:1.45; min-height:2.6em; margin-bottom:6px;}
.prating {font-size:.85rem; color:#d9a02b; letter-spacing:.06em; margin:-6px 0 8px;}
.prating span {color:var(--muted); letter-spacing:0; font-size:.72rem;}
.muted {color:var(--muted); font-size:.8rem; line-height:1.5;}
.total {font-family:var(--serif) !important; font-size:1.7rem; font-weight:700; color:var(--ink);}
.sectionhead {font-family:var(--serif) !important; font-size:1.7rem; font-weight:700;
  color:var(--ink); letter-spacing:-0.02em; margin:10px 0 2px;}
.cartname {font-weight:600; font-size:1.05rem; color:var(--ink);}
.cartline {color:var(--muted); font-size:.9rem;}
/* cart rows stay on one line, even on phones */
[class*="st-key-cartrow"] [data-testid="stHorizontalBlock"] {flex-wrap:nowrap !important;
  align-items:center; gap:.4rem;}
[class*="st-key-cartrow"] [data-testid="stColumn"] {min-width:0 !important;}
[class*="st-key-cartrow"] .stButton > button {padding:.3rem .4rem; min-width:0; width:100%;}
[class*="st-key-cartrow"] {border-bottom:1px solid var(--line); padding:6px 0 12px;}
.pimg.thumb {box-shadow:none; margin:0; border-radius:12px; max-width:96px;}
[class*="st-key-cartrow"] [data-testid="stColumn"]:has(.pimg.thumb) {flex:0 0 84px !important; width:84px !important;}
[class*="st-key-cartrow"] [data-testid="stColumn"]:has(.cartname) {flex:0 1 460px !important; width:auto !important;}
.pimg.thumb:hover {transform:none; box-shadow:none;}
.pimg.thumb .ptag {font-size:.5rem; padding:2px 6px; bottom:4px; right:4px;}
.qty {text-align:center; font-weight:700; font-size:1rem;}
/* buttons */
.stButton > button {border-radius:999px; font-weight:600; font-size:.92rem;
  letter-spacing:.01em; border:1px solid #d9d2c9; padding:.45rem 1rem;
  transition:all .18s ease;}
.stButton > button:hover {border-color:var(--ink); transform:translateY(-1px);}
.stButton > button[kind="primary"] {background:var(--ink); color:#fff; border-color:var(--ink);}
@media (max-width:640px){ .brand{font-size:1.65rem;} .pprice{font-size:1.25rem;}
  .sectionhead{font-size:1.4rem;} }
</style>
"""


@st.cache_resource(show_spinner="Loading data and training models (first run downloads about 23 MB)...")
def load_all():
    df = data_prep.load()
    rec = Recommender(df)
    rows = []
    for i, code in enumerate(rec.cat.codes):
        name = rec.cat.names[code]
        cat = pi.category_for(name)
        rows.append(dict(code=code, name=pi.simple_name(name), full=name,
                         cat=cat, cat_label=pi.category_label(cat),
                         price=rec.cat.price[code], orders=int(rec.item_orders[i])))
    cat_df = pd.DataFrame(rows).set_index("code").sort_values(
        ["orders", "name"], ascending=[False, True])
    return df, rec, cat_df


PRODUCT_IMG_DIR = os.path.join(pi.ASSET_DIR, "products")


def has_photo(code: str) -> bool:
    return os.path.exists(os.path.join(PRODUCT_IMG_DIR, f"{code}.jpg"))


@st.cache_data(show_spinner=False, max_entries=4000)
def image_data_uri(code: str, full_name: str) -> str:
    """Realistic AI-generated image for the featured (top-150) products,
    otherwise the generic reference image of the product's category."""
    path = os.path.join(PRODUCT_IMG_DIR, f"{code}.jpg")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
    with open(pi.image_path(pi.category_for(full_name)), "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def badge_text(orders: int, rank: int) -> str:
    if rank <= 10:
        return f"\u2605 Bestseller \u00b7 {orders:,} bought"
    return f"\u2605 {orders:,} bought"


def rating_html(code: str) -> str:
    """Simulated star rating, clearly labelled. The data has no real reviews."""
    return (f'<div class="prating">{ratings.stars(code)} {ratings.rating(code):.1f} '
            f'<span>({ratings.rating_count(code)}) \u00b7 simulated rating</span></div>')


def photo(code, full_name: str, orders: int, rank: int, name: str):
    st.markdown(
        f'<div class="pimg"><img src="{image_data_uri(code, full_name)}" '
        f'alt="{html.escape(name)} ({"AI-generated image" if has_photo(code) else "generic category reference image"} of the product)">'
        f'<span class="pbadge">{badge_text(orders, rank)}</span>'
        f'<span class="ptag">{"AI-generated image" if has_photo(code) else "Category reference"}</span></div>',
        unsafe_allow_html=True)


def add_one(code):
    st.session_state.cart = cart_mod.add(st.session_state.cart, code)
    st.toast(f"Added {CAT.loc[code, 'name']}")


def reset_page():
    st.session_state.page = 0


df, rec, CAT = load_all()
names = rec.cat.names
RANK = {c: r for r, c in enumerate(CAT.index, 1)}

if "cart" not in st.session_state:
    seeded = cart_mod.parse_cart_param(st.query_params.get("cart", ""))
    st.session_state.cart = {c: q for c, q in seeded.items() if c in CAT.index}
if "page" not in st.session_state:
    st.session_state.page = 0
if "nav" not in st.session_state:
    st.session_state.nav = "cart" if st.query_params.get("page") == "cart" else "shop"

st.markdown(CSS.replace("__FONTS__", _font_css()), unsafe_allow_html=True)


def go(page):
    st.session_state.nav = page


n_in_cart = cart_mod.count(st.session_state.cart)
with st.container(key="topbar"):
    top_l, top_r = st.columns([3, 2])
    with top_l:
        st.markdown('<div class="brand">Gather<span>.</span></div>'
                    '<div class="tagline">a little shop of lovely things</div>',
                    unsafe_allow_html=True)
    with top_r:
        if st.session_state.nav == "shop":
            st.button(f"Cart ({n_in_cart})", key="top_cart", type="primary",
                      use_container_width=True, on_click=go, args=("cart",))
        else:
            st.button("Back to shop", key="top_shop", type="primary",
                      use_container_width=True, on_click=go, args=("shop",))

GRID = 3

# ---------------------------------------------------------------- Shop
if st.session_state.nav == "shop":
    f1, f2, f3 = st.columns([2, 1.4, 1.6])
    q = f1.text_input("Search products", placeholder="Try: heart, mug, bunting...",
                      on_change=reset_page)
    cat_options = ["All categories"] + sorted(CAT["cat_label"].unique())
    cat_choice = f2.selectbox("Category", cat_options, on_change=reset_page)
    pmin, pmax = int(CAT["price"].min() * currency.GBP_TO_INR), \
        int(CAT["price"].max() * currency.GBP_TO_INR)
    price_range = f3.slider("Price (\u20b9)", pmin, pmax, (pmin, pmax),
                            on_change=reset_page)

    view = CAT
    if q.strip():
        view = view[view["name"].str.contains(q.strip(), case=False)
                    | view["full"].str.contains(q.strip(), case=False)]
    if cat_choice != "All categories":
        view = view[view["cat_label"] == cat_choice]
    view = view[(view["price"] * currency.GBP_TO_INR >= price_range[0])
                & (view["price"] * currency.GBP_TO_INR <= price_range[1])]

    page_size = 12
    n_pages = max(1, (len(view) + page_size - 1) // page_size)
    st.session_state.page = min(st.session_state.page, n_pages - 1)
    start = st.session_state.page * page_size
    page_view = view.iloc[start:start + page_size]

    st.markdown(
        f'<div class="muted">{len(view):,} products \u00b7 page '
        f'{st.session_state.page + 1} of {n_pages} \u00b7 \u2605 badge counts real orders '
        "\u00b7 star ratings are simulated (the data has no reviews) \u00b7 top-150 bestsellers show AI-generated images, the rest show a labelled category reference image \u00b7 "
        "\u20b9 at a fixed demo rate</div>", unsafe_allow_html=True)
    st.write("")
    for row_start in range(0, len(page_view), GRID):
        cols = st.columns(GRID)
        for col, (code, p) in zip(cols, page_view.iloc[row_start:row_start + GRID].iterrows()):
            with col:
                photo(code, p["full"], p["orders"], RANK[code], p["name"])
                st.markdown(f'<div class="pcat">{html.escape(p["cat_label"])}</div>'
                            f'<div class="pname">{html.escape(p["name"])}</div>'
                            f'<div class="pprice">{currency.inr_str(p["price"])}</div>'
                            f'{rating_html(code)}',
                            unsafe_allow_html=True)
                in_cart = st.session_state.cart.get(code, 0)
                label = f"In cart ({in_cart}) \u00b7 add" if in_cart else "Add to cart"
                st.button(label, key=f"add_shop_{code}", on_click=add_one, args=(code,),
                          use_container_width=True)

    p1, p2, _ = st.columns([1, 1, 6])
    if p1.button("\u2190 Prev", disabled=st.session_state.page == 0):
        st.session_state.page -= 1
        st.rerun()
    if p2.button("Next \u2192", disabled=st.session_state.page >= n_pages - 1):
        st.session_state.page += 1
        st.rerun()

    with st.expander("About this demo"):
        st.markdown(f"""
**Data:** UCI *Online Retail* (UK gift retailer, Dec 2010\u2013Dec 2011, CC BY 4.0),
{len(df):,} purchase lines after cleaning, {CAT.shape[0]:,} products.
Source: https://archive.ics.uci.edu/dataset/352/online+retail

**Honest limits**
- The data has no product photos. The 150 best-selling products show a realistic
  AI-generated image made from the product name (a typical example of the item, not a
  photo of the actual stock). Every other product shows a generic reference image of its
  keyword-matched category, tagged "Category reference"; it is not a picture of that
  product, so look at the name and price to tell similar items apart.
- The data has no customer reviews. The \u2605 badge on a photo counts real orders
  containing that product; "Bestseller" marks the 10 most-ordered products. The star
  rating under each price is **simulated for demonstration** (stable per product,
  labelled "simulated rating") and never feeds the suggestions.
- Suggestions come in two parts. "Similar items you might like" shows alternatives in
  the same category, picked by a model of shopper taste. "Goes well with your picks"
  shows items actually bought together with your picks in real orders; the counts and
  percentages on those cards are computed from the purchase records.
- Prices in the data are British pounds. They are shown in rupees at a fixed
  illustrative rate of \u00a31 = \u20b9{currency.GBP_TO_INR:.0f}, not a live rate.
- Everything in the catalogue is treated as in stock; there is no live inventory.
- Suggestions come from models trained on co-purchases (see README.md for the
  offline evaluation and its limits).
""")

# ---------------------------------------------------------------- Cart
else:
    cart = st.session_state.cart
    if not cart:
        st.info("Your cart is empty. Popular products below are a good place to start, "
                "or head back to the shop.")
    else:
        total = 0
        for code, qty in cart.items():
            if code not in CAT.index:
                continue
            p = CAT.loc[code]
            line_inr = cart_mod.line_inr(p["price"], qty, currency.GBP_TO_INR)
            total += line_inr
            with st.container(key=f"cartrow_{code}"):
                c_img, c_info = st.columns([1, 3.6])
                with c_img:
                    st.markdown(f'<div class="pimg thumb"><img src="{image_data_uri(code, p["full"])}" '
                                f'alt=""><span class="ptag">{"AI image" if has_photo(code) else "Category ref"}</span></div>', unsafe_allow_html=True)
                with c_info:
                    st.markdown(f'<div class="cartname">{html.escape(p["name"])}</div>'
                                f'<div class="cartline">{currency.inr_str(p["price"])} each \u00b7 '
                                f'<b>\u20b9{currency._indian_grouping(line_inr)}</b></div>',
                                unsafe_allow_html=True)
                    m, _q, pl, rm, _sp = st.columns([1, 1, 1, 2.4, 1.6])
                    if m.button("\u2212", key=f"dec_{code}"):
                        st.session_state.cart = cart_mod.set_qty(cart, code, qty - 1)
                        st.rerun()
                    _q.markdown(f'<div class="qty">{qty}</div>', unsafe_allow_html=True)
                    if pl.button("+", key=f"inc_{code}"):
                        st.session_state.cart = cart_mod.add(cart, code)
                        st.rerun()
                    if rm.button("Remove", key=f"rm_{code}"):
                        st.session_state.cart = cart_mod.remove(cart, code)
                        st.rerun()
        st.divider()
        t1, t2 = st.columns([3, 1])
        t1.markdown(f'<span class="total">Total: \u20b9{currency._indian_grouping(total)}</span>',
                    unsafe_allow_html=True)
        if t2.button("Clear cart"):
            st.session_state.cart = {}
            st.rerun()

    k = 6
    basket_codes = list(cart.keys())

    def suggestion_grid(suggs, key_prefix):
        for s in suggs:  # reasons should use the same simple names as the cards
            if s.get("because"):
                s["reason"] = s["reason"].replace(s["because"], pi.simple_name(s["because"]))
        for row_start in range(0, len(suggs), GRID):
            cols = st.columns(GRID)
            for col, s in zip(cols, suggs[row_start:row_start + GRID]):
                code = s["code"]
                with col:
                    photo(code, s["name"], int(rec.item_orders[rec.cat.index[code]]),
                          RANK.get(code, 9999), pi.simple_name(s["name"]))
                    st.markdown(f'<div class="pcat">{html.escape(pi.category_label(pi.category_for(s["name"])))}</div>'
                                f'<div class="pname">{html.escape(pi.simple_name(s["name"]))}</div>'
                                f'<div class="pprice">{currency.inr_str(s["price"])}</div>'
                                f'{rating_html(code)}'
                                f'<div class="why">{html.escape(s["reason"])}</div>',
                                unsafe_allow_html=True)
                    st.button("Add to cart", key=f"add_{key_prefix}_{code}", on_click=add_one,
                              args=(code,), use_container_width=True)

    if not cart:
        st.markdown('<div class="sectionhead">Popular right now</div>', unsafe_allow_html=True)
        st.write("")
        suggestion_grid(rec.for_basket([], k), "sug_pop")
    else:
        type_of = lambda c: pi.product_type(rec.cat.names[c])  # StockCode -> finer type
        sim = rec.similar_items(basket_codes, type_of, pi.type_label, k)
        comp = rec.complement_items(basket_codes, type_of, pi.type_label,
                                    pi.COMPATIBLE_TYPES, k,
                                    exclude={s["code"] for s in sim})
        comp_covered = {c["because"] for c in comp}
        comp_no_support = [c for c in basket_codes
                           if rec.cat.names[c] not in comp_covered
                           and pi.COMPATIBLE_TYPES.get(type_of(c))]
        comp_no_rule = [c for c in basket_codes
                        if rec.cat.names[c] not in comp_covered
                        and not pi.COMPATIBLE_TYPES.get(type_of(c))]
        also = rec.also_bought(basket_codes, k,
                               exclude={s["code"] for s in sim} | {c["code"] for c in comp})
        st.markdown('<div class="sectionhead">Similar items you might like</div>'
                    '<div class="muted">The same kind of product as each of your picks. Where a card '
                    'shows a percentage, that is the share of the orders containing your pick that '
                    'also included this one; otherwise the model picked it for its similar '
                    'purchase pattern in the sales data.</div>', unsafe_allow_html=True)
        st.write("")
        if sim:
            suggestion_grid(sim, "sug_sim")
        else:
            st.markdown('<div class="muted">No close alternatives found for this combination.</div>',
                        unsafe_allow_html=True)
        st.write("")
        st.markdown('<div class="sectionhead">Goes well with your picks</div>'
                    '<div class="muted">Types that genuinely pair - a lunch box with a lunch bag, '
                    'teacups with a cakestand - shown only when real orders back the pairing. '
                    'The percentages and counts are order-based, straight from the purchase '
                    'records.</div>', unsafe_allow_html=True)
        st.write("")
        if comp:
            suggestion_grid(comp, "sug_go")
        else:
            st.markdown('<div class="muted">No type that pairs with these picks has enough '
                        'support in the purchase records.</div>', unsafe_allow_html=True)
        if comp_no_support:
            names = ", ".join(pi.simple_name(rec.cat.names[c]) for c in comp_no_support)
            st.markdown(f'<div class="muted">No pairing has enough real order support for: '
                        f'{html.escape(names)}.</div>', unsafe_allow_html=True)
        if comp_no_rule:
            names = ", ".join(f"{pi.simple_name(rec.cat.names[c])} "
                              f"({pi.type_label(type_of(c))})" for c in comp_no_rule)
            st.markdown(f'<div class="muted">No pairing types are defined yet for: '
                        f'{html.escape(names)}.</div>', unsafe_allow_html=True)
        st.write("")
        st.markdown('<div class="sectionhead">Also bought with your picks</div>'
                    '<div class="muted">Raw co-occurrence from the purchase records: the items '
                    'most often found in the same orders as your picks, whether or not they '
                    'pair logically.</div>', unsafe_allow_html=True)
        st.write("")
        if also:
            suggestion_grid(also, "sug_also")
        else:
            st.markdown('<div class="muted">Nothing else appears often in the same orders.</div>',
                        unsafe_allow_html=True)
