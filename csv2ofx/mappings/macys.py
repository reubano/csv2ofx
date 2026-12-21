"""
Import transactions from Macy's credit card statements
(https://www.macys.com/my-credit/gateway), as downloaded
in CSV format.

The files are tab-delimited with no header and a leading
byte-order mark. Columns are date, amount, description, and
activity type (purchase, return, payment, interest charged).
Charges are positive and credits negative, so amounts are
negated to reflect the effect on the account.

Rows with a zero amount (such as the "Interest Charge" lines
present on every statement) are omitted.

Honors the ``MACYS_ACCOUNT`` environment variable as the OFX
account id, such as the card number masked to its last four digits
(e.g. ``XXXXXXXXXXXX1234``). Financial tools use this id to associate
statements with an account. If unspecified, defaults to a hash of the
account name.
"""

import os
import re

from csv2ofx import md5
from csv2ofx.utils import convert_amount

ACCOUNT = "Macy's Credit Card"


def date(row):
    return row['column_1'].lstrip('\ufeff')


def amount(row):
    return -convert_amount(row['column_2'])


def desc(row):
    return ' '.join(row['column_3'].split())


def payee(row):
    """
    The description is the merchant name padded to a fixed width,
    followed by city and state; keep just the merchant.
    """
    return re.split(r'\s{2,}', row['column_3'].strip())[0]


def account_id(row):
    return os.environ.get('MACYS_ACCOUNT') or md5(ACCOUNT)


def filter(row):
    return bool(convert_amount(row['column_2']))


mapping = {
    'has_header': False,
    'is_split': False,
    'delimiter': '\t',
    'bank': "Macy's",
    'currency': 'USD',
    'account': ACCOUNT,
    'account_id': account_id,
    'date': date,
    'amount': amount,
    'payee': payee,
    'desc': desc,
    'notes': lambda row: row['column_4'],
    'filter': filter,
}
