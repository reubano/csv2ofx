"""Opt-in OFX 2.2 statements for cash purchases and sales of stock."""

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal


def _fields(parent, **values):
    """Append ordered leaf elements, omitting absent optional fields."""
    for name, value in values.items():
        if value is not None:
            ET.SubElement(parent, name).text = value


def _field(ofx, row, name, limit, optional=False):
    """Read a mapped value without falling back to a generated identifier."""
    value = getattr(ofx, name, None)
    if callable(value):
        try:
            value = value(row)
        except KeyError as exc:
            raise ValueError(f"Missing CSV field for stock {name}: {exc}") from exc
    text = str(value).strip() if value is not None else ""
    if optional and not text:
        return None
    if callable(value) or not text or len(text) > limit or not text.isprintable():
        raise ValueError(f"Invalid or missing stock {name}")
    return text


def _number(ofx, row, name, optional=False):
    """Preserve decimal precision and reject non-numeric or exponential input."""
    value = _field(ofx, row, name, 32, optional)
    if value is not None and not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError(f"Invalid stock {name}")
    return value


def _trade(ofx, row, date, trades, securities, ids):
    """Write a BUY or SELL with the signed shares and net total from the CSV."""
    action = _field(ofx, row, "category", 32).upper()
    if action not in {"BUY", "SELL"}:
        raise ValueError("Expected a BUY or SELL stock trade")
    fitid = _field(ofx, row, "id", 255)
    if fitid in ids:
        raise ValueError("Duplicate stock transaction id")
    ids.add(fitid)

    key = _field(ofx, row, "security_id", 32), _field(ofx, row, "security_id_type", 10)
    info = _field(ofx, row, "security_name", 120), _field(ofx, row, "symbol", 32, True)
    if securities.setdefault(key, info) != info:
        raise ValueError("Conflicting stock names or tickers for the same security")

    units = _number(ofx, row, "shares")
    price = _number(ofx, row, "price")
    total = _number(ofx, row, "amount")
    commission = _number(ofx, row, "commission", True)
    if Decimal(price) <= 0 or (commission and commission.startswith("-")):
        raise ValueError("Expected positive stock price and non-negative commission")
    # OFX 2.2 section 13.3.3 signs both values from the account's perspective.
    if action == "BUY":
        valid = Decimal(units) > 0 > Decimal(total)
    else:
        valid = Decimal(units) < 0 < Decimal(total)
    if not valid:
        raise ValueError("Stock shares and net amount must match the trade direction")

    trade = ET.SubElement(trades, action + "STOCK")
    details = ET.SubElement(trade, "INV" + action)
    _fields(
        ET.SubElement(details, "INVTRAN"),
        FITID=fitid,
        DTTRADE=date.strftime("%Y%m%d%H%M%S"),
    )
    _fields(ET.SubElement(details, "SECID"), UNIQUEID=key[0], UNIQUEIDTYPE=key[1])
    _fields(details, UNITS=units, UNITPRICE=price, COMMISSION=commission, TOTAL=total)
    _fields(details, SUBACCTSEC="CASH", SUBACCTFUND="CASH")
    ET.SubElement(trade, action + "TYPE").text = action


def stock_statement(ofx, records, date, language):
    """Build a complete cash stock statement before opening the output file.

    A custom mapping selects this writer with ofx_investment="CASH_STOCK".
    Use the original rows so QIF's inferred values and bank escaping do not
    change the signed amounts or security identifiers.
    """
    for field in ("date", "id", "category", "security_id", "shares", "price", "amount"):
        if not callable(getattr(ofx, field, None)):
            raise TypeError(f"Map stock {field} from the CSV")

    trades = ET.Element("INVTRANLIST")
    _fields(
        trades, DTSTART=ofx.start.strftime("%Y%m%d"), DTEND=ofx.end.strftime("%Y%m%d")
    )
    securities = {}
    ids = set()
    account = None
    for row in filter(ofx.filter, records):
        # A partial date must never pick up today's month or day.
        trade_date = datetime.strptime(
            _field(ofx, row, "date", 64), ofx.parse_fmt or "%Y-%m-%d"
        )
        if not ofx.start <= trade_date <= ofx.end:
            continue
        broker = _field(ofx, row, "broker_id", 22)
        identifier = _field(ofx, row, "account_id", 22)
        currency = _field(ofx, row, "currency", 3)
        if account and account != (broker, identifier, currency):
            raise ValueError("Stock trades must share one broker, account and currency")
        account = broker, identifier, currency
        _trade(ofx, row, trade_date, trades, securities, ids)

    if not account:
        raise ValueError("No stock trades in the selected date range")
    broker, identifier, currency = account
    if not all(re.fullmatch("[A-Z]{3}", code) for code in (currency, language)):
        raise ValueError("Expected three-letter currency and language codes")

    root = ET.Element("OFX")
    timestamp = date.strftime("%Y%m%d%H%M%S")
    signon = ET.SubElement(ET.SubElement(root, "SIGNONMSGSRSV1"), "SONRS")
    _fields(ET.SubElement(signon, "STATUS"), CODE="0", SEVERITY="INFO")
    _fields(signon, DTSERVER=timestamp, LANGUAGE=language)
    response = ET.SubElement(ET.SubElement(root, "INVSTMTMSGSRSV1"), "INVSTMTTRNRS")
    _fields(response, TRNUID="0")
    _fields(ET.SubElement(response, "STATUS"), CODE="0", SEVERITY="INFO")
    statement = ET.SubElement(response, "INVSTMTRS")
    _fields(statement, DTASOF=timestamp, CURDEF=currency)
    _fields(ET.SubElement(statement, "INVACCTFROM"), BROKERID=broker, ACCTID=identifier)
    statement.append(trades)

    listing = ET.SubElement(ET.SubElement(root, "SECLISTMSGSRSV1"), "SECLIST")
    for (uid, kind), (name, ticker) in securities.items():
        stock = ET.SubElement(ET.SubElement(listing, "STOCKINFO"), "SECINFO")
        _fields(ET.SubElement(stock, "SECID"), UNIQUEID=uid, UNIQUEIDTYPE=kind)
        _fields(stock, SECNAME=name, TICKER=ticker)

    ET.indent(root, space="\t")
    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<?OFX OFXHEADER="200" VERSION="220" SECURITY="NONE" '
        'OLDFILEUID="NONE" NEWFILEUID="NONE"?>\n'
    )
    # Character references keep redirected output valid UTF-8 on legacy consoles.
    xml = ET.tostring(root, encoding="ascii", xml_declaration=False)
    return header + xml.decode("ascii") + "\n"
