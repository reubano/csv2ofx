import itertools
import os
import pathlib
import shlex
import subprocess
import time

import freezegun
import pytest

import csv2ofx.main
from csv2ofx.ofx import OFX

samples = [
    (["-oq"], "default.csv", "default.qif"),
    (["-oq", "-m split_account"], "default.csv", "default_w_splits.qif"),
    (["-oqc Description", "-m xero"], "xero.csv", "xero.qif"),
    (["-oq", "-m mint"], "mint.csv", "mint.qif"),
    (["-oq", "-m mint_extra"], "mint_extra.csv", "mint_extra.qif"),
    (["-oq", "-m mint_headerless"], "mint_headerless.csv", "mint.qif"),
    (["-oqs20150613", "-e20150614", "-m mint"], "mint.csv", "mint_alt.qif"),
    (["-oe 20150908"], "default.csv", "default.ofx"),
    (["-o", "-m split_account"], "default.csv", "default_w_splits.ofx"),
    (["-o", "-m mint"], "mint.csv", "mint.ofx"),
    (["-oq", "-m creditunion"], "creditunion.csv", "creditunion.qif"),
    (
        ["-o", "-m stripe", "-e", "20210505"],
        "stripe-default.csv",
        "stripe-default.ofx",
    ),
    (
        ["-o", "-m stripe", "-e", "20210505"],
        "stripe-all.csv",
        "stripe-all.ofx",
    ),
    (["-oq", "-m stripe"], "stripe-default.csv", "stripe-default.qif"),
    (["-oq", "-m stripe"], "stripe-all.csv", "stripe-all.qif"),
    (
        ["-E windows-1252", "-m gls", "-e 20171111", "-o"],
        "gls.csv",
        "gls.ofx",
    ),
    (
        ["-o", "-m pcmastercard", "-e 20190120"],
        "pcmastercard.csv",
        "pcmastercard.ofx",
    ),
    (
        # N.B. input file obtained by pre-processing with
        #    bin/csvtrim ubs-ch-fr.csv > ubs-ch-fr_trimmed.csv
        ["-oq", "-m ubs-ch-fr"],
        "ubs-ch-fr_trimmed.csv",
        "ubs-ch-fr.qif",
    ),
    (
        ["-o", "-m ingesp", "-e 20221231"],
        "ingesp.csv",
        "ingesp.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking.csv",
        "schwab-checking.ofx",
    ),
    (
        ["-o", "-M", "-m schwabchecking", "-e 20220905"],
        "schwab-checking.csv",
        "schwab-checking-msmoney.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case1.csv",
        "schwab-checking-baltest-case1.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case2.csv",
        "schwab-checking-baltest-case2.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case3.csv",
        "schwab-checking-baltest-case3.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case4.csv",
        "schwab-checking-baltest-case4.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case5.csv",
        "schwab-checking-baltest-case5.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case6.csv",
        "schwab-checking-baltest-case6.ofx",
    ),
    (
        ["-o", "-m schwabchecking", "-e 20220905"],
        "schwab-checking-baltest-case7.csv",
        "schwab-checking-baltest-case7.ofx",
    ),
    (
        ["-o", "-m amazon", "-e 20230604"],
        "amazon.csv",
        "amazon.ofx",
    ),
    (
        ["-o", "-m payoneer", "-e 20220905"],
        "payoneer.csv",
        "payoneer.ofx",
    ),
    (
        ['-m', 'n26', "-e 20250406"],
        'n26-fr.csv',
        'n26.ofx',
    ),
    (
        ['-o', '-m c24', "-e 20260118"],
        'c24.csv',
        'c24.ofx',
    ),
    (
        ['-o', '-m macys', "-e 20260205"],
        'macys.csv',
        'macys.ofx',
    ),
    (
        ['-o', '-a CREDITLINE', '-m macys', "-e 20260205"],
        'macys.csv',
        'macys-cc.ofx',
    ),
    (
        ['-o', '-M', '-a CREDITLINE', '-m macys', "-e 20260205", "-B 1018.19"],
        'macys.csv',
        'macys-cc-msmoney.ofx',
    ),
    (
        # N.B. several accounts, each with its own balances
        ['-o', '-m boursorama', "-e 20260131"],
        'boursorama.csv',
        'boursorama.ofx',
    ),
]


@pytest.fixture(autouse=True)
def mappings_env(monkeypatch):
    # for Amazon import; excludes transaction 3/3
    monkeypatch.setenv("AMAZON_EXCLUDE_CARDS", "9876")
    # clear the purchases account if set
    monkeypatch.delenv("AMAZON_PURCHASES_ACCOUNT", raising=False)
    # clear the Macy's account if set
    monkeypatch.delenv("MACYS_ACCOUNT", raising=False)


data = pathlib.Path('data')


def flatten_opts(opts):
    return [param for group in opts for param in shlex.split(group)]


@pytest.mark.parametrize(['opts', 'in_filename', 'out_filename'], samples)
@freezegun.freeze_time("2016-10-31 11:29:08")
def test_sample(opts, in_filename, out_filename, capsys, monkeypatch):
    monkeypatch.setattr(csv2ofx.main, '_time_from_file', lambda path: time.time())
    arguments = [str(data / 'test' / in_filename)]
    command = list(itertools.chain(['csv2ofx'], flatten_opts(opts), arguments))
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run(command[1:])
    # Success - exit code 0
    assert exc.value.code == 0

    expected = data.joinpath("converted", out_filename).read_text(encoding='utf-8')
    assert capsys.readouterr().out == expected, (
        f"Unexpected output from {subprocess.list2cmdline(command)}"
    )


def test_help():
    """
    Assert help command completes and is present in the README.
    """
    out = subprocess.check_output(['csv2ofx', '--help'], text=True)
    assert out


@pytest.mark.xfail("sys.version_info < (3, 13)")
def test_help_in_readme():
    env = {**os.environ, "NO_COLOR": "1"}
    out = subprocess.check_output(['csv2ofx', '--help'], text=True, env=env)
    readme = pathlib.Path('README.md').read_text()
    assert out in readme, "README help is stale, please update."


@pytest.mark.parametrize("options", [[], ["-c", "Description"]])
@pytest.mark.parametrize(
    "csv_data",
    [
        "Description,Amount,Account\nExample,10,Checking\n",
        "Date,Description,Amount,Account\n2147483648-01-01,Example,10,Checking\n",
    ],
)
def test_invalid_date_reports_mapping_problem(tmp_path, capsys, options, csv_data):
    """Missing and overflowing dates report mapping errors, e.g. year 2147483648."""
    source = tmp_path / "invalid-date.csv"
    source.write_text(csv_data, encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([*options, str(source)])
    message = str(exc.value.code)
    assert "transaction date" in message
    assert "date mapping" in message
    assert "Try again with `-c`" not in message
    assert "Traceback" not in capsys.readouterr().err


def test_account_type_option_applies_to_bank_ofx(tmp_path, capsys):
    source = tmp_path / "bank.csv"
    source.write_text(
        "Row,Num,Date,Reference,Description,Amount,Account,Category,Notes\n"
        "1,,2026-08-25,,Deposit,100.00,Reserve,,\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([
            "-a",
            "SAVINGS",
            "-e",
            "20260825",
            "-D",
            "20260825120000",
            str(source),
        ])
    assert exc.value.code == 0

    output = capsys.readouterr().out
    assert "<BANKMSGSRSV1>" in output
    assert "<ACCTTYPE>SAVINGS</ACCTTYPE>" in output


def test_creditline_split_account_keeps_bank_transfer_ofx(tmp_path, capsys):
    source = tmp_path / "split.csv"
    source.write_text(
        "Row,Num,Date,Reference,Description,Amount,Account,Category,Notes\n"
        "1,,2026-08-25,,Coffee,-4.50,My Card,Expenses,\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([
            "-a",
            "CREDITLINE",
            "-m",
            "split_account",
            "-e",
            "20260825",
            "-D",
            "20260825120000",
            str(source),
        ])
    assert exc.value.code == 0

    output = capsys.readouterr().out
    assert "<BANKMSGSRSV1>" in output
    assert "<INTRATRNRS>" in output
    assert "<CREDITCARDMSGSRSV1>" not in output


@pytest.mark.parametrize(
    ("account_type", "expected"), [("Bank", "CHECKING"), ("Cash", "MONEYMRKT")]
)
def test_qif_account_type_maps_to_ofx(tmp_path, capsys, account_type, expected):
    """QIF-only account types are translated to an OFX ACCTTYPE."""
    source = tmp_path / "bank.csv"
    source.write_text(
        "Row,Num,Date,Reference,Description,Amount,Account,Category,Notes\n"
        "1,,2026-08-25,,Deposit,100.00,Reserve,,\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run(["-a", account_type, "-e", "20260825", str(source)])
    assert exc.value.code == 0
    assert f"<ACCTTYPE>{expected}</ACCTTYPE>" in capsys.readouterr().out


@pytest.mark.parametrize("account_type", csv2ofx.main.TYPES)
def test_account_types_are_valid_for_ofx(account_type):
    """Every type accepted by -a yields a valid OFX ACCTTYPE."""
    ofx_type = csv2ofx.main.QIF_TO_OFX_TYPES.get(account_type, account_type)
    assert ofx_type in OFX().account_types


def test_source_encoding_is_independent_of_output(tmp_path):
    source = tmp_path / "bank.csv"
    dest = tmp_path / "bank.ofx"
    source.write_text(
        "Date,Description,Amount,Account\n2015-02-08,Café,10,Checking\n",
        encoding="windows-1252",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run(["--source-encoding", "windows-1252", str(source), str(dest)])
    assert exc.value.code == 0
    assert "Café" in dest.read_text(encoding="utf-8")


MAIN = [
    "2026-01-05;Rent;-500,00;Main;1500.00",
    "2026-01-09;Salary;200,00;Main;1700.00",
]
JOINT = [
    "2026-01-03;Gift;50,00;Joint;50.00",
    "2026-01-08;Groceries;-10,00;Joint;40.00",
]
# two transactions on one day, with balances that don't tell which came last
UNCLEAR = [
    "2026-01-09;Coffee;1,00;Main;10.00",
    "2026-01-09;Lunch;1,00;Main;30.00",
]
MAIN_END = ("Main", "1700.00", "20260109000000")
JOINT_END = ("Joint", "40.00", "20260108000000")


def get_field(content, tag):
    """Return the first value of an OFX tag, or an empty string."""
    return content.partition(f"<{tag}>")[2].partition("<")[0]


@pytest.mark.parametrize("options", [[], ["-a", "CREDITLINE"]])
@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param(MAIN, [MAIN_END], id="one account"),
        pytest.param(MAIN + JOINT, [JOINT_END, MAIN_END], id="oldest first"),
        pytest.param(
            MAIN[::-1] + JOINT[::-1], [JOINT_END, MAIN_END], id="newest first"
        ),
        pytest.param(
            [MAIN[0], JOINT[0], MAIN[1], JOINT[1]],
            [JOINT_END, MAIN_END],
            id="interleaved",
        ),
        pytest.param(
            UNCLEAR + JOINT, [JOINT_END, ("Main", "", "")], id="unclear balance"
        ),
    ],
)
def test_ending_balance_per_account(tmp_path, capsys, options, rows, expected):
    """Each account ends with the balance and date of its own transactions."""
    source = tmp_path / "bank.csv"
    header = "dateOp;label;amount;accountNum;accountbalance"
    source.write_text("\n".join([header, *rows, ""]), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([*options, "-m", "boursorama", "-e", "20260131", str(source)])
    assert exc.value.code == 0

    statements = capsys.readouterr().out.split("<CURDEF>")[1:]
    assert [
        tuple(get_field(statement, tag) for tag in ("ACCTID", "BALAMT", "DTASOF"))
        for statement in statements
    ] == expected
