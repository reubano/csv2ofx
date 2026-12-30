import io
from contextlib import redirect_stdout

import pytest

import csv2ofx.main


@pytest.mark.parametrize("encoding", ["windows-1252", "cp1252"])
def test_windows_1252_ofx_output(tmp_path, encoding):
    """Use the 1.02 charset header without MS Money's date or balance rules."""
    source = tmp_path / "bank.csv"
    dest = tmp_path / "bank.ofx"
    source.write_text(
        "Date,Description,Amount,Account\n2015-02-08,Café €,10,Checking\n",
        encoding="utf-8",
    )
    args = ["--source-encoding", "utf-8", "-E", encoding, str(source), str(dest)]
    with pytest.raises(SystemExit) as exc:
        csv2ofx.main.run(args)
    assert exc.value.code == 0
    output = dest.read_bytes()
    header, body = output.split(b"<OFX>", 1)
    assert header.splitlines() == [
        b"OFXHEADER:100",
        b"DATA:OFXSGML",
        b"VERSION:102",
        b"SECURITY:NONE",
        b"ENCODING:USASCII",
        b"CHARSET:1252",
        b"COMPRESSION:NONE",
        b"OLDFILEUID:NONE",
        b"NEWFILEUID:NONE",
        b"",
    ]
    assert b"<NAME>Caf\xe9 \x80</NAME>" in body
    assert b"<DTPOSTED>20150208000000</DTPOSTED>" in body


@pytest.mark.parametrize(
    "source_codec, stream_codec, marker",
    [
        ("utf-8", "cp1252", b"CHARSET:1252"),
        ("cp1252", "utf-8", b"ENCODING:UTF-8"),
    ],
)
def test_ofx_header_uses_stdout_encoding(tmp_path, source_codec, stream_codec, marker):
    source = tmp_path / "bank.csv"
    source.write_text(
        "Date,Description,Amount,Account\n2015-02-08,Café,10,Checking\n",
        encoding=source_codec,
    )
    stream = io.BytesIO()
    with io.TextIOWrapper(stream, encoding=stream_codec, write_through=True) as output:
        with redirect_stdout(output), pytest.raises(SystemExit) as exc:
            csv2ofx.main.run(["-E", source_codec, str(source)])
        assert exc.value.code == 0
        assert marker in stream.getvalue()
        assert "<NAME>Café</NAME>".encode(stream_codec) in stream.getvalue()
