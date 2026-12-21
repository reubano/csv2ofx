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

The CSV carries neither the account type nor the statement period,
so supply them on the command line: ``-a CREDITLINE`` emits a
credit card statement, and ``-s``/``-e`` set the statement's start
and end dates (which also bound the transactions included). For
example, for a statement covering January 9 through February 8:

    MACYS_ACCOUNT=XXXXXXXXXXXX1234 csv2ofx -o -a CREDITLINE -m macys \\
        -s 2026-01-09 -e 2026-02-08 02-05-2026.csv macys-2026-02-05.ofx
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


def filter(row):
    return bool(convert_amount(row['column_2']))


mapping = {
    'has_header': False,
    'is_split': False,
    'delimiter': '\t',
    'bank': "Macy's",
    'currency': 'USD',
    'account': ACCOUNT,
    'account_id': os.environ.get('MACYS_ACCOUNT', md5(ACCOUNT)),
    'date': date,
    'amount': amount,
    'payee': payee,
    'desc': desc,
    'notes': lambda row: row['column_4'],
    'filter': filter,
}
