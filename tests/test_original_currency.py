from operator import itemgetter
from xml.etree import ElementTree

import pytest

from csv2ofx import utils
from csv2ofx.mappings.default import mapping
from csv2ofx.ofx import OFX


@pytest.mark.parametrize("account_type", ["CHECKING", "CREDITLINE"])
def test_original_currency_applies_to_one_posted_transaction(account_type):
    fields = dict(
        mapping,
        original_currency=itemgetter("Original"),
        exchange_rate=itemgetter("Rate"),
    )
    ofx = OFX(fields, def_type=account_type)
    row = {
        "Account": "Example",
        "Date": "2024-02-01",
        "Amount": "-12.50",
        "Reference": "Purchase",
        "Description": "Sample",
    }
    rows = [
        dict(row, Row="A", Original="eur", Rate="1.250000"),
        dict(row, Row="B", Original="", Rate=""),
        dict(row, Row="C"),
    ]
    trxns = ofx.gen_trxns(ofx.gen_groups(rows))
    body = ofx.gen_body(utils.gen_data(ofx.clean_trxns(trxns)))
    text = "".join(ofx.header()) + "".join(body) + "".join(ofx.footer())
    document = ElementTree.fromstring(text[text.index("<OFX>") :])

    assert document.findtext(".//CURDEF") == "USD"
    first, second, third = document.findall(".//STMTTRN")
    assert first.findtext("TRNAMT") == "-12.50"
    assert first.findtext("FITID") == "A"
    assert first[-1].tag == "ORIGCURRENCY"
    assert [(field.tag, field.text) for field in first[-1]] == [
        ("CURRATE", "1.250000"),
        ("CURSYM", "EUR"),
    ]
    assert second.find("ORIGCURRENCY") is None
    assert third.find("ORIGCURRENCY") is None


@pytest.mark.parametrize(
    ("code", "rate"),
    [
        ("EUR", ""),
        ("", "1.25"),
        ("EU", "1.25"),
        ("E&R", "1.25"),
        ("EUR", "-1"),
        ("EUR", "0.00"),
        ("EUR", "NaN"),
        ("EUR", "1<2"),
        ("EUR", "1" * 33),
    ],
)
def test_invalid_original_currency_is_reported(code, rate):
    fields = dict(mapping, original_currency=code, exchange_rate=rate)
    ofx = OFX(fields, def_type="CHECKING")
    row = {"Account": "Example", "Date": "2024-02-01", "Amount": "-12.50"}
    with pytest.raises(ValueError, match="original_currency|exchange_rate"):
        ofx.transaction(**ofx.transaction_data(row))
