# Gather: demo gift shop with a next-item recommender

Gather is a small demo shop built on real purchase data. Browse and filter the
catalogue, add products to a cart, and get suggestions that refresh every time
the cart changes, each with a plain reason.

Data: UCI *Online Retail* (https://archive.ics.uci.edu/dataset/352/online+retail)
(UK gift retailer, 2010-2011, CC BY 4.0), 396,337 purchase lines after cleaning,
4,334 customers, 3,659 products, 18,402 orders. Downloaded automatically on first run.

## Screenshots

The shop page: search, category and price filters, and a product grid.

![Shop page](docs/shop.jpg)

The cart page: quantities, a running total, and suggestions that update as the cart changes. Each suggestion states why it is shown.

![Cart page with suggestions](docs/cart.jpg)

## The app

```
streamlit run app.py
```

Two pages:

- **Shop** - search, category and price filters, product grid with photos and
  Add to cart buttons.
- **Cart** - quantities, removals, a running total, and suggestions that refresh
  as products are added or removed.

## How the recommender works

```
Online Retail.xlsx -> data_prep.py (clean) -> recsys.py -> app.py (Streamlit)
                                          \-> evaluate.py (offline test)
```

| Model | Idea |
|---|---|
| Popularity | Most-bought products. The baseline, used when the cart is empty. |
| Bought-together | Cosine similarity between products that appear in the same order, scored from the cart/history with recent orders weighted higher. |
| SVD | Truncated SVD of the customer x product matrix. |
| Hybrid | 50/50 blend of bought-together and SVD scores. Used by the offline evaluation and by `for_basket`/`for_customer`. |

### The cart page shows three sections

Product **types** are finer than categories (`product_images.py: product_type`):
a bread bin, a lunch box and a lip gloss are distinct types even when keywords
put them in the same broad category.

- **Similar items you might like** - alternatives of the *same type* as each
  cart item (other lunch bags for a lunch bag, other bread bins for a bread
  bin, other lip glosses for a lip gloss). Ranked by the cosine similarity of
  their SVD item factors (similar purchase patterns in the sales data) with
  order counts as tie-break; lists are interleaved so every cart item is covered.
  Where a strong real co-buy share exists (>=10% of the orders containing the
  anchor, >=5 shared orders) the card states it.
- **Goes well with your picks** - pairings that make sense by type AND are
  backed by real orders. `COMPATIBLE_TYPES` lists which types complete each
  other (lunch box for a lunch bag, teacup/teapot/tea plate/cake cases for a
  cakestand, flannel/soap for a bath sponge, and so on). A candidate must also
  be bought together with the anchor more often than chance (lift >= 1) in at
  least 3 shared orders, and candidates are ranked by that lift, so a merely
  popular product cannot appear just because it co-occurs with everything. A
  rule match without order support is never shown; if nothing qualifies, the
  section says so instead of filling with unrelated items. Cards name both
  types and the evidence ("A lunch box to go with your lunch bag - bought
  together in 108 orders").
- **Also bought with your picks** - raw co-occurrence: the items most often
  found in the same orders as the cart items, related or not, labelled as
  such. Evidence is order-based throughout (shared-order counts and the share
  of the anchor's orders); the data has no per-customer review or rating
  evidence.

## Honest presentation choices

- **Images:** the dataset has no product photos. The 150 best-selling products
  plus all 11 Bath & Body products (`assets/products/<StockCode>.jpg`, 161 images)
  have a realistic AI-generated image, one per
  product, made from the product name and checked by eye. They show a typical item
  matching the name, not the real stock. All other products (3,498) show a generic
  AI-generated reference image of their keyword-matched category (18 categories),
  tagged "Category reference" on every card. It is not a picture of that product.
  More products can be given their own image later by adding `<StockCode>.jpg` to
  `assets/products/`.
- **Fonts:** Fraunces (headings, prices) and Inter (text), bundled in `assets/fonts`
  (SIL Open Font License), so the look works offline.
- **Ratings:** the dataset has no customer reviews or ratings. The star rating
  under each price is **simulated for demonstration** (`ratings.py`): a stable
  made-up value per product, labelled "simulated rating" wherever it appears.
  Simulated ratings are never used to rank, select or validate suggestions; the
  recommender works only from real purchase records. The star badge on each
  photo still counts real orders containing the product, and the 10
  most-ordered products say "Bestseller".
- **Prices:** the data is in British pounds. The app converts at a fixed
  illustrative rate of £1 = ₹122 (mid-market was about ₹121.75 on 28 Nov 2026),
  not a live rate. `currency.py` holds the constant.
- **Names:** raw stock descriptions ("WHITE HANGING HEART T-LIGHT HOLDER") are
  tidied for display ("White Hanging Heart Tealight Holder"); the underlying
  data is unchanged.
- **Availability:** every catalogue product is treated as in stock; there is no
  live inventory.

## Results (offline evaluation, hold out every customer's last order)

2,495 customers, top 10 suggestions, only products the customer had never bought
before count.

| Model | HitRate@10 | Recall@10 | NDCG@10 |
|---|---|---|---|
| Popularity | 20.8% | 2.2% | 3.2% |
| SVD | 37.7% | 6.4% | 8.4% |
| Bought-together | 34.2% | 5.6% | 7.3% |
| Hybrid | 38.2% | 6.5% | 8.4% |

Models are trained without the held-out orders.

This is a per-customer offline split, not a forward-in-time simulation. Other
customers' orders made after a shopper's last order are still used to learn
product relationships, so the numbers are likely somewhat optimistic.

## Run it

```
pip install -r requirements.txt
python evaluate.py          # prints the table above (about 1 min the first time)
python -m pytest tests      # 45 tests, 2 skipped
streamlit run app.py        # opens the shop
```

The first run downloads about 23 MB and builds `data/clean.csv.gz`.

## Limits

- Purchases only, no browsing events. "Next item" means the next order.
- Many customers are wholesalers, so baskets are larger than a normal shopper's.
- The data is from 2010-2011. It shows the method, not current demand.
- The evaluation is one per-customer split, not a time-causal simulation or
  cross-validation.

Dataset: Chen, D. (2015). Online Retail. UCI Machine Learning Repository, CC BY 4.0.
