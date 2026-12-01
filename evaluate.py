"""Offline evaluation: predict each customer's last order from their earlier orders."""
import data_prep
from recsys import Recommender, split_last_order

if __name__ == "__main__":
    df = data_prep.load()
    train, test, held = split_last_order(df)
    rec = Recommender(train)
    models = ["popularity", "svd", "cobuy", "hybrid"]
    table, n = rec.evaluate(test, models, k=10)
    print(f"{n} customers evaluated (new items only)\n")
    print(table.round(4).to_string())
    table.round(4).to_csv("data/eval_results.csv")
