import hashlib
import json
from operator import itemgetter


def find_type(transaction):
    amount = float(transaction.get("Amount (EUR)"))
    return "credit" if amount > 0 else "debit"


def gen_transaction_id(transaction):
    hasher = hashlib.sha256()
    stringified = json.dumps(transaction).encode("utf-8")
    hasher.update(stringified)
    return hasher.hexdigest()


mapping = {
    "has_header": True,
    "is_split": False,
    "bank": "N26",
    "currency": "EUR",
    "delimiter": ",",
    "account": "N26 checking",
    "type": find_type,
    "date": lambda row: row.get("Booking Date") or row.get("Date", ""),
    "amount": itemgetter("Amount (EUR)"),
    "payee": lambda row: row.get("Payee") or row.get("Partner Name", ""),
    "notes": lambda row: (
        row.get("Payment reference") or row.get("Payment Reference", "")
    ),
    # 'desc': itemgetter('Payment reference'),
    "class": itemgetter("Category"),
    "id": gen_transaction_id,
    # 'check_num': itemgetter('Field'),
}
