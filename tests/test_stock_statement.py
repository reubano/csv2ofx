import xml.etree.ElementTree as ET

import pytest

from csv2ofx.main import run

MAPPING = """
from operator import itemgetter
mapping = dict(
    ofx_investment="CASH_STOCK", broker_id="example.test", currency="USD",
    account_id=itemgetter("Account"), date=itemgetter("Date"), id=itemgetter("ID"),
    category=itemgetter("Action"), shares=itemgetter("Units"), price=itemgetter("Price"),
    amount=itemgetter("Net"), commission=itemgetter("Commission"),
    security_id_type="CUSIP", security_id=itemgetter("Security"),
    security_name=itemgetter("Name"), symbol=itemgetter("Ticker"),
)
"""
FIELDS = "Date,Account,ID,Action,Security,Name,Ticker,Units,Price,Commission,Net\n"
BUY = "2024-01-02,Demo,001,BUY,TEST00001,A & B,TEST,1.250,8.0000,0.125,-10.125\n"
SELL = "2024-01-03,Demo,002,SELL,TEST00001,A & B,TEST,-0.25,8.0000,,2.00\n"
OTHER = "2024-01-04,Demo,003,BUY,TEST00002,É <二>,,3,5,0,-15\n"


def convert(tmp_path, rows, *options, config=MAPPING):
    """Run a custom mapping on fictional cash trades, e.g. BUY + SELL."""
    mapping = tmp_path / "mapping.py"
    mapping.write_text(config, encoding="utf-8")
    source = tmp_path / "in.csv"
    source.write_text(FIELDS + rows, encoding="utf-8")
    dest = tmp_path / "out.ofx"
    with pytest.raises(SystemExit) as result:
        run(["-x", str(mapping), "-D", "20240201", *options, str(source), str(dest)])
    return result.value.code, dest


def test_stock_trades_and_security_list(tmp_path):
    """Repeated trades reference a single security even across write chunks."""
    code, dest = convert(tmp_path, BUY + SELL + OTHER, "-C", "1", "-e", "20240131")
    assert code == 0
    text = dest.read_text(encoding="utf-8")
    assert '<?OFX OFXHEADER="200" VERSION="220"' in text
    assert "<BANKMSGSRSV1>" not in text
    root = ET.fromstring(text)
    statement = root.find("INVSTMTMSGSRSV1/INVSTMTTRNRS/INVSTMTRS")
    assert statement.findtext("DTASOF") == "20240201000000"
    assert statement.findtext("CURDEF") == "USD"
    assert statement.findtext("INVACCTFROM/ACCTID") == "Demo"
    assert statement.findtext("INVACCTFROM/BROKERID") == "example.test"
    trades = statement.find("INVTRANLIST")
    assert trades.findtext("DTEND") == "20240131"
    assert trades.findtext("BUYSTOCK/BUYTYPE") == "BUY"
    assert trades.findtext("SELLSTOCK/SELLTYPE") == "SELL"
    buy, other = trades.findall("BUYSTOCK/INVBUY")
    sell = trades.find("SELLSTOCK/INVSELL")
    assert buy.findtext("INVTRAN/FITID") == "001"
    assert buy.findtext("INVTRAN/DTTRADE") == "20240102000000"
    assert buy.findtext("UNITPRICE") == "8.0000"
    assert buy.findtext("COMMISSION") == "0.125"
    assert buy.findtext("UNITS") == "1.250"
    assert buy.findtext("TOTAL") == "-10.125"
    assert sell.findtext("UNITS") == "-0.25"
    assert sell.findtext("TOTAL") == "2.00"
    assert sell.find("COMMISSION") is None
    first, second = root.findall("SECLISTMSGSRSV1/SECLIST/STOCKINFO/SECINFO")
    assert first.findtext("SECNAME") == "A & B"
    assert first.findtext("TICKER") == "TEST"
    assert second.findtext("SECNAME") == "É <二>"
    assert second.find("TICKER") is None
    for element in (buy, sell, first):
        assert element.findtext("SECID/UNIQUEID") == "TEST00001"
        assert element.findtext("SECID/UNIQUEIDTYPE") == "CUSIP"
    assert other.findtext("SECID/UNIQUEID") == second.findtext("SECID/UNIQUEID")
    for trade in (buy, sell, other):
        assert trade.findtext("SUBACCTSEC") == trade.findtext("SUBACCTFUND") == "CASH"


def test_stock_filters_apply_to_trades_and_securities(tmp_path):
    """Skip excluded securities and honor an explicit trade date format."""
    config = (
        MAPPING
        + """
mapping.update(parse_fmt='%d.%m.%Y', filter=lambda row: row['ID'] != '003')
"""
    )
    rows = (
        BUY.replace("2024-01-02", "02.01.2024")
        + SELL.replace("2024-01-03", "03.01.2024")
        + OTHER
    )
    code, dest = convert(tmp_path, rows, "-s", "20240103", config=config)
    assert code == 0
    root = ET.parse(dest)
    assert [e.text for e in root.findall(".//FITID")] == ["002"]
    assert [e.text for e in root.findall(".//SECINFO/SECID/UNIQUEID")] == ["TEST00001"]


@pytest.mark.parametrize(
    ("field", "replacement", "message"),
    [
        ("TEST00001", "", "security_id"),
        ("TEST00001", "x" * 33, "security_id"),
        ("SELL", "", "category"),
        ("SELL", "DIVIDEND", "BUY or SELL"),
        ("002", "", "stock id"),
        ("002", "001", "Duplicate"),
        ("A & B", "Other", "Conflicting"),
        ("Demo", "Other", "one broker"),
        ("-0.25", "0.25", "direction"),
        ("-0.25", "", "shares"),
        ("2.00\n", "-2.00\n", "direction"),
        ("2.00\n", "\n", "amount"),
        ("8.0000", "NaN", "price"),
        ("8.0000", "8e0", "price"),
        ("8.0000", "", "price"),
        ("8.0000", "0", "price"),
        ("8.0000,,", "8.0000,-0.00,", "commission"),
        ("2024-01-03", "2024", "format"),
    ],
)
def test_invalid_trade_preserves_destination(tmp_path, field, replacement, message):
    """A bad second trade must not leave a partial statement or truncate a file."""
    dest = tmp_path / "out.ofx"
    dest.write_bytes(b"existing")
    code, _ = convert(tmp_path, BUY + SELL.replace(field, replacement), "-o")
    assert message in str(code)
    assert dest.read_bytes() == b"existing"


@pytest.mark.parametrize(
    "options",
    [("-M",), ("-B", "0"), ("-q",), ("-a", "Bank"), ("-c", "ID"), ("-E", "cp1252")],
)
def test_incompatible_options(tmp_path, options):
    code, dest = convert(tmp_path, BUY, *options)
    assert code != 0
    assert not dest.exists()


@pytest.mark.parametrize(
    "config",
    [
        "ofx_investment='OTHER'",
        "id='abc'",
        "security_id=None",
        "category='BUY'",
        "is_split=True",
        "commission=itemgetter('Missing')",
        "currency='US'",
        "broker_id=''",
        "security_id_type=''",
    ],
)
def test_invalid_stock_mapping(tmp_path, config):
    code, dest = convert(tmp_path, BUY, config=MAPPING + f"mapping.update({config})")
    assert code != 0
    assert not dest.exists()


def test_stock_statement_needs_one_account_and_currency(tmp_path):
    config = (
        MAPPING + "mapping['currency'] = lambda r: 'USD' if r['ID']=='001' else 'CAD'"
    )
    code, dest = convert(tmp_path, BUY + SELL, config=config)
    assert "one broker, account and currency" in str(code)
    assert not dest.exists()


def test_empty_selection_is_reported(tmp_path):
    code, dest = convert(tmp_path, BUY, "-s", "20240201")
    assert "No stock trades" in str(code)
    assert not dest.exists()


@pytest.mark.parametrize(
    ("options", "marker"), [((), "<BANKMSGSRSV1>"), (("-q",), "!Type:")]
)
def test_stock_fields_alone_do_not_select_investment_ofx(tmp_path, options, marker):
    code, dest = convert(
        tmp_path, BUY, *options, config=MAPPING + "del mapping['ofx_investment']"
    )
    assert code == 0
    assert marker in dest.read_text(encoding="utf-8")
