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

Honors the ``MACYS_ACCOUNT`` environment variable as the account
name (default "Macy's Credit Card").
"""

import os
import re

from csv2ofx.utils import convert_amount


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


def filter(row):
    return bool(convert_amount(row['column_2']))


mapping = {
    'has_header': False,
    'is_split': False,
    'delimiter': '\t',
    'bank': "Macy's",
    'currency': 'USD',
    'account': os.environ.get('MACYS_ACCOUNT', "Macy's Credit Card"),
    'date': date,
    'amount': amount,
    'payee': payee,
    'desc': desc,
    'notes': lambda row: row['column_4'],
    'filter': filter,
}
