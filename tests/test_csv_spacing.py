import pytest

import csv2ofx.main


@pytest.mark.parametrize(
    "options, payee",
    [([], "<NAME>  Store, Ltd</NAME>"), (["-q"], "P  Store, Ltd")],
)
def test_spaced_headers_in_custom_mapping(tmp_path, capsys, options, payee):
    source = tmp_path / "bank.csv"
    source.write_text(
        "Posted Account, Posted Transactions Date, Description1, Amount\n"
        'Checking, 2022-01-04, "  Store, Ltd", 12.50\n',
        encoding="utf-8",
    )
    mapping = tmp_path / "bank.py"
    mapping.write_text(
        "from operator import itemgetter\n"
        "mapping = {\n"
        "    'skipinitialspace': True,\n"
        "    'account': itemgetter('Posted Account'),\n"
        "    'date': itemgetter('Posted Transactions Date'),\n"
        "    'payee': itemgetter('Description1'),\n"
        "    'amount': itemgetter('Amount'),\n"
        "}\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([*options, "-x", str(mapping), str(source)])
    assert exc.value.code == 0
    assert payee in capsys.readouterr().out


def test_spaces_in_unquoted_fields_are_kept_by_default(tmp_path, capsys):
    source = tmp_path / "bank.csv"
    source.write_text(
        "Date,Description,Amount,Account\n2022-01-04,  Store,12.50,Checking\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run([str(source)])
    assert exc.value.code == 0
    assert "<NAME>  Store</NAME>" in capsys.readouterr().out
