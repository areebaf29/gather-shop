"""Download and clean the UCI Online Retail dataset (CC BY 4.0)."""
import io
import os
import urllib.request
import zipfile

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CLEAN = os.path.join(DATA_DIR, "clean.csv.gz")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep real purchases of real products by known customers."""
    df = raw.dropna(subset=["CustomerID", "Description"]).copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype(str)
    df = df[~df["InvoiceNo"].str.startswith("C")]          # cancellations
    df = df[(df["Quantity"] > 0) & (df["UnitPrice"] > 0)]
    df["StockCode"] = df["StockCode"].astype(str).str.upper()
    # real products have 5 digits plus an optional letter; the rest are
    # postage, fees, manual adjustments, samples and so on
    df = df[df["StockCode"].str.match(r"^\d{5}[A-Z]{0,2}$")]
    df["CustomerID"] = df["CustomerID"].astype(int)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    df["Description"] = df["Description"].astype(str).str.strip().str.title()
    return df[["InvoiceNo", "StockCode", "Description", "Quantity",
               "InvoiceDate", "UnitPrice", "CustomerID", "Country"]]


def download_raw() -> pd.DataFrame:
    print("Downloading Online Retail dataset from UCI (about 23 MB)...")
    with urllib.request.urlopen(URL, timeout=120) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    with z.open("Online Retail.xlsx") as f:
        return pd.read_excel(f, engine="openpyxl")


def load(force: bool = False) -> pd.DataFrame:
    """Return the cleaned purchase log, building it on first use."""
    if force or not os.path.exists(CLEAN):
        os.makedirs(DATA_DIR, exist_ok=True)
        df = clean(download_raw())
        df.to_csv(CLEAN, index=False, compression="gzip")
    return pd.read_csv(CLEAN, parse_dates=["InvoiceDate"])


if __name__ == "__main__":
    d = load(force=True)
    print(d.shape, d.CustomerID.nunique(), "customers",
          d.StockCode.nunique(), "products", d.InvoiceNo.nunique(), "orders")
