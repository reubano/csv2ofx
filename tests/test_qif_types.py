from csv2ofx.mappings.default import mapping
from csv2ofx.qif import QIF


def test_custom_account_types():
    """The first matching QIF type wins, even for built-in keywords."""
    types = {"Cash": ("checking", "purse"), "Bank": ("checking",)}
    qif = QIF(dict(mapping, account_types=types), def_type="Oth A")
    row = {"Date": "2024-01-20", "Amount": "10.50", "Account": "My Checking"}
    assert qif.transaction_data(row)["account_type"] == "Cash"
    row["Account"] = "VISA"
    assert qif.transaction_data(row)["account_type"] == "Oth A"


def test_empty_rules_and_default_rules_are_distinct():
    """An explicit empty dictionary disables matching for this mapping only."""
    row = {"Date": "2024-01-20", "Amount": "10.50", "Account": "VISA"}
    custom = QIF(dict(mapping, account_types={}), def_type="Bank")
    assert custom.transaction_data(row)["account_type"] == "Bank"
    assert QIF(mapping).transaction_data(row)["account_type"] == "CCard"
