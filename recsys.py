"""Next-item recommenders for a purchase log.

Models
  Popularity : most-bought products (the baseline everything must beat)
  Co-buy     : item-item cosine similarity from products bought in the same
               order, scored from a customer's recent history
  SVD        : truncated SVD of the customer x product matrix
  Hybrid     : Co-buy + SVD scores blended 50/50 with a touch of popularity
               (used by the app, which can explain it through the co-buy part)
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD


def split_last_order(df: pd.DataFrame):
    """Hold out each customer's most recent order (customers with >= 2 orders).

    Returns (train_log, test_log, held_out_invoice_set).
    """
    orders = (df.groupby(["CustomerID", "InvoiceNo"])["InvoiceDate"].min()
                .reset_index().sort_values(["CustomerID", "InvoiceDate", "InvoiceNo"]))
    n = orders.groupby("CustomerID")["InvoiceNo"].transform("count")
    last = orders.groupby("CustomerID").cumcount(ascending=False) == 0
    held = orders[last & (n >= 2)]
    held_set = set(held["InvoiceNo"])
    test = df[df["InvoiceNo"].isin(held_set)]
    train = df[~df["InvoiceNo"].isin(held_set)]
    return train, test, held_set


@dataclass
class Catalog:
    codes: list
    names: dict
    price: dict
    index: dict


def build_catalog(df: pd.DataFrame) -> Catalog:
    names = (df.groupby("StockCode")["Description"]
               .agg(lambda s: s.value_counts().index[0]).to_dict())
    price = df.groupby("StockCode")["UnitPrice"].median().round(2).to_dict()
    codes = sorted(names)
    return Catalog(codes, names, price, {c: i for i, c in enumerate(codes)})


class Recommender:
    """Fits all models on a purchase log and answers next-item queries."""

    def __init__(self, df: pd.DataFrame, svd_dim: int = 40, pop_blend: float = 0.02,
                 recency_decay: float = 0.7, seed: int = 0):
        self.cat = build_catalog(df)
        self.pop_blend = pop_blend
        self.decay = recency_decay
        n_items = len(self.cat.codes)
        idx = self.cat.index

        # purchase history per customer: list of orders, oldest first,
        # each order a set of item indices
        d = df.assign(item=df["StockCode"].map(idx))
        grp = (d.groupby(["CustomerID", "InvoiceNo"])
                 .agg(date=("InvoiceDate", "min"), items=("item", lambda s: sorted(set(s))))
                 .reset_index().sort_values(["CustomerID", "date", "InvoiceNo"]))
        self.history = {c: list(g["items"]) for c, g in grp.groupby("CustomerID")}
        self.order_counts = {c: len(v) for c, v in self.history.items()}

        # order x item matrix -> co-buy cosine similarity
        inv_codes, inv_pos = np.unique(grp["InvoiceNo"].values, return_index=True)
        rows, cols = [], []
        for r, items in enumerate(grp["items"]):
            rows += [r] * len(items)
            cols += items
        B = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)),
                              shape=(len(grp), n_items))
        co = (B.T @ B).toarray().astype(np.float32)
        self.item_orders = np.diag(co).copy()          # orders containing each item
        np.fill_diagonal(co, 0)
        self.co = co
        norm = np.sqrt(np.maximum(self.item_orders, 1))
        self.sim = co / norm[:, None] / norm[None, :]

        self.n_orders = B.shape[0]
        self.popularity = self.item_orders / self.item_orders.sum()

        # customer x item for SVD
        custs = sorted(self.history)
        self.cust_row = {c: i for i, c in enumerate(custs)}
        r2, c2 = [], []
        for c in custs:
            seen = {i for o in self.history[c] for i in o}
            r2 += [self.cust_row[c]] * len(seen)
            c2 += sorted(seen)
        U = sparse.csr_matrix((np.ones(len(r2), dtype=np.float32), (r2, c2)),
                              shape=(len(custs), n_items))
        self.svd = TruncatedSVD(n_components=min(svd_dim, n_items - 1), random_state=seed)
        self.user_f = self.svd.fit_transform(U)
        self.item_f = self.svd.components_.T

    # ---- helpers -------------------------------------------------------
    def _weights(self, orders):
        """Newest order weight 1, each older one multiplied by the decay."""
        w = np.zeros(len(self.cat.codes), dtype=np.float32)
        for age, items in enumerate(reversed(orders)):
            for i in items:
                w[i] = max(w[i], self.decay ** age)
        return w

    def _top(self, scores, exclude, k):
        scores = scores.copy()
        if exclude:
            scores[list(exclude)] = -np.inf
        scores[self.item_orders < 3] = -np.inf          # too rare to recommend
        # argpartition needs kth < len(scores): a catalogue smaller than k, or a
        # request for more items than exist, would otherwise raise ValueError.
        top = np.argpartition(-scores, min(k, len(scores) - 1))[:k]
        top = top[np.argsort(-scores[top])]
        return [int(i) for i in top if np.isfinite(scores[i])]

    def scores(self, model: str, orders, customer=None):
        w = self._weights(orders)
        if model == "popularity":
            return self.popularity.copy()
        if model == "cobuy":
            return self.sim @ w
        if model == "hybrid":
            a = self.scores("cobuy", orders)
            b = self.scores("svd", orders)
            a = a / (a.max() or 1)
            b = np.clip(b, 0, None)
            b = b / (b.max() or 1)
            return 0.5 * a + 0.5 * b + self.pop_blend * self.popularity / self.popularity.max()
        if model == "svd":
            seen = [i for o in orders for i in o]
            vec = np.zeros(len(self.cat.codes), dtype=np.float32)
            vec[seen] = 1
            u = self.svd.transform(vec.reshape(1, -1))[0]
            return self.item_f @ u
        raise ValueError(model)

    def recommend(self, model: str, orders, k: int = 10, exclude_seen: bool = True):
        seen = {i for o in orders for i in o} if exclude_seen else set()
        s = self.scores(model, orders)
        return self._top(s, seen, k)

    def for_customer(self, customer, k=10, model="hybrid"):
        orders = self.history.get(customer)
        if not orders:                                   # a new shopper has no history
            return self.for_basket([], k=k, model=model)
        ids = self.recommend(model, orders, k)
        return [self.explain(i, orders, model) for i in ids]

    def similar_items(self, codes, group_of, label_of, k: int = 6, exclude=frozenset()):
        """Alternatives to the given products: items in the same category group,
        ranked by cosine similarity of their SVD item factors (products bought by
        similar customers) with order counts as tie-break. Every group present in
        the basket is covered: lists are built per group and interleaved, so one
        cart item cannot crowd out the others.

        group_of/label_of map a StockCode to a category key / display label.
        Only real purchase data is used; products in fewer than 3 orders and the
        seeds themselves are skipped. `exclude` holds StockCodes already shown
        elsewhere, so sections never repeat a card. Where a strong real co-buy
        share exists for an alternative, the reason states it.
        """
        uniq = [c for c in dict.fromkeys(codes) if c in self.cat.index]
        if not uniq:
            return []
        groups: dict[str, list[int]] = {}
        for c in uniq:
            groups.setdefault(group_of(c), []).append(self.cat.index[c])
        skip = {self.cat.index[c] for c in uniq}
        skip |= {self.cat.index[c] for c in exclude if c in self.cat.index}
        fn = self.item_f / (np.linalg.norm(self.item_f, axis=1, keepdims=True) + 1e-9)
        per_group: list[tuple[str, list[tuple[float, int, int, int]]]] = []  # one sorted list per cart group
        for g, gseeds in groups.items():
            sims = fn @ fn[gseeds].T
            best = sims.argmax(axis=1)
            best_score = sims.max(axis=1)
            scored = []
            for i in range(len(self.cat.codes)):
                if i in skip or self.item_orders[i] < 3:
                    continue
                if group_of(self.cat.codes[i]) != g:
                    continue
                scored.append((float(best_score[i]), int(self.item_orders[i]),
                               i, gseeds[int(best[i])]))
            scored.sort(key=lambda t: (-t[0], -t[1]))
            per_group.append((g, scored))
        out: list[dict] = []
        used: set[int] = set()
        rank = 0
        deepest = max((len(sc) for _g, sc in per_group), default=0)
        while len(out) < k and rank < deepest:
            for g, scored in per_group:
                if len(out) >= k:
                    break
                if rank >= len(scored):
                    continue
                _score, _orders, i, seed = scored[rank]
                if i in used:
                    continue
                used.add(i)
                code = self.cat.codes[i]
                seed_name = self.cat.names[self.cat.codes[seed]]
                n = int(self.co[i, seed])
                share = n / self.item_orders[seed] if self.item_orders[seed] else 0
                if share >= 0.10 and n >= 5:
                    reason = (f"An alternative to {seed_name}: also bought in "
                              f"{share:.0%} of the orders that included it")
                else:
                    reason = (f"An alternative to {seed_name} - a similar purchase "
                              "pattern in the sales data")
                out.append(dict(code=code, name=self.cat.names[code],
                                price=self.cat.price[code], reason=reason,
                                because=seed_name, together=n))
            rank += 1
        # top up with the most-bought items in the cart's own groups
        if len(out) < k:
            for g in groups:
                for i in np.argsort(-self.item_orders):
                    if len(out) >= k:
                        break
                    i = int(i)
                    if i in used or i in skip or self.item_orders[i] < 3:
                        continue
                    if group_of(self.cat.codes[i]) != g:
                        continue
                    used.add(i)
                    code = self.cat.codes[i]
                    out.append(dict(code=code, name=self.cat.names[code],
                                    price=self.cat.price[code],
                                    reason=f"One of the most-bought {label_of(g)} items",
                                    because=None, together=0))
        return out

    def complement_items(self, codes, type_of, type_label, rules, k: int = 6,
                         exclude=frozenset()):
        """Pairings that make sense by product type AND are backed by real
        orders: a candidate's type must be listed in `rules` for the seed's
        type (e.g. lunch box for a lunch bag, teacup for a cakestand), and it
        must be bought together with the seed more often than chance (lift >=
        1) in at least 3 shared orders. Candidates are ranked by that lift, so
        a merely popular product cannot appear just because it co-occurs with
        everything. Each seed gets its own list and the lists are interleaved,
        so every cart item is covered. Every card states the exact product
        types it pairs and the order-based evidence; a rule match without
        order support is never shown.
        """
        uniq = [c for c in dict.fromkeys(codes) if c in self.cat.index]
        items = [self.cat.index[c] for c in uniq]
        if not items:
            return []
        skip = set(items) | {self.cat.index[c] for c in exclude if c in self.cat.index}
        per_seed: list[tuple[int, list[tuple[float, int, int]]]] = []  # (seed item, [(lift, shared orders, item), ...])
        for c, s in zip(uniq, items):
            allowed = set(rules.get(type_of(c), []))
            if not allowed:
                per_seed.append((s, []))
                continue
            scored = []
            for i in range(len(self.cat.codes)):
                n = self.co[s, i]
                if i in skip or n < 3 or self.item_orders[i] < 3:
                    continue
                if type_of(self.cat.codes[i]) not in allowed:
                    continue
                lift = n * self.n_orders / (self.item_orders[s] * self.item_orders[i])
                if lift < 1.0:
                    continue
                scored.append((float(lift), int(n), i))
            scored.sort(key=lambda t: (-t[0], -t[1]))
            per_seed.append((s, scored[:k]))
        out: list[dict] = []
        used: set[int] = set()
        rank = 0
        deepest = max((len(cand) for _s, cand in per_seed), default=0)
        while len(out) < k and rank < deepest:
            for s, cand in per_seed:
                if len(out) >= k:
                    break
                if rank >= len(cand) or cand[rank][2] in used:
                    continue
                lift, n, i = cand[rank]
                used.add(i)
                code = self.cat.codes[i]
                seed_code = self.cat.codes[s]
                seed_name = self.cat.names[seed_code]
                share = n / self.item_orders[s] if self.item_orders[s] else 0
                pair = (f"A {type_label(type_of(code))} to go with your "
                        f"{type_label(type_of(seed_code))}")
                if share >= 0.10 and n >= 5:
                    reason = (f"{pair} - bought in {share:.0%} of the orders "
                              f"that included {seed_name}")
                else:
                    reason = f"{pair} - bought together in {n:,} orders"
                out.append(dict(code=code, name=self.cat.names[code],
                                price=self.cat.price[code], reason=reason,
                                because=seed_name, together=n,
                                share=round(float(share), 4),
                                lift=round(lift, 2)))
            rank += 1
        return out

    def also_bought(self, codes, k: int = 6, exclude=frozenset()):
        """Raw co-occurrence: the items most often found in the same orders as
        the given ones, related or not. This section is honest about being
        purchase-record co-occurrence, not curated pairing. Evidence is
        order-based: shared-order counts and the share of the seed's orders.
        """
        uniq = [c for c in dict.fromkeys(codes) if c in self.cat.index]
        items = [self.cat.index[c] for c in uniq]
        if not items:
            return []
        skip = set(items) | {self.cat.index[c] for c in exclude if c in self.cat.index}
        co = self.co[items]                       # (n_seeds, n_items)
        best = co.max(axis=0)
        which = co.argmax(axis=0)
        out = []
        for i in np.argsort(-best):
            i = int(i)
            if best[i] < 3 or i in skip or self.item_orders[i] < 3:
                continue
            s = items[int(which[i])]
            n = int(self.co[i, s])
            seed_name = self.cat.names[self.cat.codes[s]]
            share = n / self.item_orders[s] if self.item_orders[s] else 0
            if share >= 0.10 and n >= 5:
                reason = (f"Bought in {share:.0%} of the orders that "
                          f"included {seed_name}")
            else:
                reason = f"Found in {n:,} of the same orders as {seed_name}"
            code = self.cat.codes[i]
            out.append(dict(code=code, name=self.cat.names[code],
                            price=self.cat.price[code], reason=reason,
                            because=seed_name, together=n,
                            share=round(float(share), 4)))
            if len(out) >= k:
                break
        return out

    def for_basket(self, codes, k=10, model="hybrid"):
        items = [self.cat.index[c] for c in codes if c in self.cat.index]
        if not items:
            ids = self._top(self.popularity, set(), k)
            return [dict(self.explain(i, []), reason="Popular with shoppers right now")
                    for i in ids]
        orders = [sorted(set(items))]
        ids = self.recommend(model, orders, k)
        return [self.explain(i, orders, model) for i in ids]

    def explain(self, item, orders, model="cobuy"):
        code = self.cat.codes[item]
        out = dict(code=code, name=self.cat.names[code], price=self.cat.price[code],
                   reason="Popular with shoppers", because=None, together=0)
        seen = sorted({i for o in orders for i in o})
        if seen:
            contrib = self.sim[item, seen] * self._weights(orders)[seen]
            j = seen[int(np.argmax(contrib))]
            if contrib.max() > 0:
                n = int(self.co[item, j])
                src = self.cat.names[self.cat.codes[j]]
                out.update(because=src, together=n,
                           reason=f"Bought together with {src} in {n} orders")
            if out["because"] is None or out["together"] == 0:
                out.update(because=None, together=0,
                           reason="Popular with shoppers who bought similar things")
            elif model in ("hybrid", "svd"):
                # state the reason that matches what actually drove the score
                a = self.scores("cobuy", orders)
                b = np.clip(self.scores("svd", orders), 0, None)
                a_share = a[item] / (a.max() or 1)
                b_share = b[item] / (b.max() or 1)
                if model == "svd" or b_share > 2 * a_share:
                    out.update(because=None, together=0,
                               reason="Matches the taste of shoppers with a similar history")
                elif b_share > 0.5 * a_share:
                    out["reason"] += " and shoppers with a similar history"
        return out

    # ---- evaluation ----------------------------------------------------
    def evaluate(self, test: pd.DataFrame, models, k=10, max_customers=None):
        """Next-order evaluation: history = all earlier orders, target = items in the
        held-out last order the customer had never bought before."""
        idx = self.cat.index
        t = test.assign(item=test["StockCode"].map(idx))
        targets = t.groupby("CustomerID")["item"].agg(lambda s: set(s.dropna().astype(int)))
        res: dict = {m: dict(hit=[], recall=[], ndcg=[]) for m in models}
        custs = [c for c in targets.index if c in self.history]
        if max_customers:
            custs = custs[:max_customers]
        used = 0
        for c in custs:
            orders = self.history[c]
            seen = {i for o in orders for i in o}
            goal = targets[c] - seen
            if not goal:
                continue
            used += 1
            for m in models:
                recs = self.recommend(m, orders, k)
                hits = [1 if r in goal else 0 for r in recs]
                res[m]["hit"].append(1 if any(hits) else 0)
                res[m]["recall"].append(sum(hits) / len(goal))
                dcg = sum(h / np.log2(p + 2) for p, h in enumerate(hits))
                ideal = sum(1 / np.log2(p + 2) for p in range(min(len(goal), k)))
                res[m]["ndcg"].append(dcg / ideal)
        table = pd.DataFrame({m: {f"HitRate@{k}": np.mean(v["hit"]),
                                  f"Recall@{k}": np.mean(v["recall"]),
                                  f"NDCG@{k}": np.mean(v["ndcg"])}
                              for m, v in res.items()}).T
        return table, used
