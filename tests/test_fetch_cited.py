import json

import fetch_cited as fc
from actref import ActId


def test_an_act_that_failed_before_is_tried_again(tmp_path, monkeypatch):
    act = ActId(kind="legge", date="1990-01-01", year=1990, number=1)
    src = tmp_path / "sources.json"
    src.write_text(json.dumps({"acts": [{"requested": act.key, "error": "timeout", "retrieved": "t"}]}))
    monkeypatch.setattr(fc, "SOURCES", str(src))
    monkeypatch.setattr(fc, "wanted", lambda: [act])
    monkeypatch.setattr(fc, "fetch_one", lambda a: {"requested": a.key, "key": a.key, "urn": "u", "bytes": 1})
    fc.main([])
    assert json.loads(src.read_text())["acts"] == [{"requested": act.key, "key": act.key, "urn": "u", "bytes": 1}]


def _zip_without_acts():
    import io
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("readme.txt", "")
    return b.getvalue()


def test_an_act_not_found_names_the_act_with_that_number(monkeypatch):
    # "legge 28 marzo 1983, n. 78": no law of that date; n. 78 of 1983 is the law of 23 March
    # (28 March is the date of the Gazzetta Ufficiale that published it)
    import pytest
    act = ActId(kind="legge", date="1983-03-28", year=1983, number=78)
    monkeypatch.setattr(fc, "export", lambda body: ("t", "u", _zip_without_acts(), {}))
    calls = []

    def call(method, url, body=None, attempts=5):
        calls.append((method, url, body))
        return 200, {}, json.dumps({"numeroAttiTrovati": 1, "listaAtti": [
            {"descrizioneAtto": "LEGGE 23 marzo 1983, n. 78", "dataGU": "1983-03-28"}]}).encode()
    monkeypatch.setattr(fc, "call", call)
    with pytest.raises(RuntimeError) as e:
        fc.fetch_one(act)
    assert "Normattiva's act n. 78 of 1983 is the LEGGE 23 marzo 1983, n. 78 (Gazzetta Ufficiale of 1983-03-28)" in str(e.value)
    (method, url, body), = calls
    assert url.endswith("/ricerca/avanzata") and body["numeroProvvedimento"] == 78 and body["annoProvvedimento"] == 1983
    assert "giornoProvvedimento" not in body and "filtriMap" not in body
