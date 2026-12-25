"""The first thing a new user hits: downloading, unzipping and reading the workbook.

The real file is 23 MB from UCI, so these tests stand in a two-row workbook in the
same zip shape and check the loader end to end, without network access.
"""
import io
import os
import sys
import zipfile

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import data_prep

COLUMNS = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
           "UnitPrice", "CustomerID", "Country"]

RAW = pd.DataFrame([
    {"InvoiceNo": 536365, "StockCode": "85123A", "Description": "WHITE HANGING HEART",
     "Quantity": 6, "InvoiceDate": "2010-12-01 08:26:00", "UnitPrice": 2.55,
     "CustomerID": 17850.0, "Country": "United Kingdom"},
    {"InvoiceNo": "C536379", "StockCode": "D", "Description": "Discount",
     "Quantity": -1, "InvoiceDate": "2010-12-01 09:41:00", "UnitPrice": 27.5,
     "CustomerID": 14527.0, "Country": "United Kingdom"},
])


def workbook_zip() -> bytes:
    xlsx = io.BytesIO()
    RAW.to_excel(xlsx, index=False, engine="openpyxl")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("Online Retail.xlsx", xlsx.getvalue())
    return buffer.getvalue()


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


@pytest.fixture()
def offline(monkeypatch):
    calls = []

    def fake_urlopen(url, timeout=None):
        calls.append((url, timeout))
        return FakeResponse(workbook_zip())

    monkeypatch.setattr(data_prep.urllib.request, "urlopen", fake_urlopen)
    return calls


def test_download_reads_the_workbook_out_of_the_zip(offline):
    df = data_prep.download_raw()
    assert list(df.columns) == COLUMNS
    assert len(df) == 2
    assert offline and offline[0][0] == data_prep.URL
    assert offline[0][1] == 120


def test_load_writes_the_clean_file_and_reads_it_back(offline, tmp_path, monkeypatch):
    target = tmp_path / "clean.csv.gz"
    monkeypatch.setattr(data_prep, "CLEAN", str(target))
    monkeypatch.setattr(data_prep, "DATA_DIR", str(tmp_path))

    df = data_prep.load(force=True)

    assert target.exists()
    # the cancellation row is dropped and the real purchase survives
    assert len(df) == 1
    assert df.iloc[0]["StockCode"] == "85123A"
    assert df.iloc[0]["Description"] == "White Hanging Heart"
    assert str(df["InvoiceDate"].dtype).startswith("datetime64")


def test_load_reuses_an_existing_clean_file(offline, tmp_path, monkeypatch):
    target = tmp_path / "clean.csv.gz"
    monkeypatch.setattr(data_prep, "CLEAN", str(target))
    monkeypatch.setattr(data_prep, "DATA_DIR", str(tmp_path))
    data_prep.load(force=True)
    offline.clear()

    df = data_prep.load()          # no force: must not download again
    assert not offline
    assert len(df) == 1
