"""An act is kept under its own Region, whatever page it was read from."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "regions"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gu_catalog  # noqa: E402
import gu_regioni  # noqa: E402


def entry(code, issuer, head, title):
    return {"gu_date": "1994-03-05", "gu_num": "9", "code": code, "emettitore": issuer, "head": head, "title": title}


def test_a_law_of_another_region_is_not_in_the_catalogue():
    idx = {"acts": [entry("093R0848", "REGIONE VENETO", "LEGGE REGIONALE 12 agosto 1993 , n. 36", "Delimitazione dell'area metropolitana di Venezia."),
                    entry("093R0813", "REGIONE VENETO", "LEGGE REGIONALE 5 agosto 1993 , n. 36", "Interventi straordinari a sostegno della cooperazione agricola."),
                    entry("095R0667", "REGIONE VENETO", "LEGGE REGIONALE 8 aprile 1995 , n. 19", "Istituzione dell'addizionale regionale")]}
    assert [a["key"] for a in gu_catalog.catalogue("veneto", idx)] == ["legge.regionale.veneto:1993-08-12;36"]


def test_a_law_of_another_region_is_not_taken_with_its_text(monkeypatch, tmp_path):
    raw = tmp_path / gu_regioni.NAME
    (raw / "acts").mkdir(parents=True)
    acts = [entry("095R0754", "REGIONE VALLE D'AOSTA", "LEGGE 11 aprile 1995 , n. 34", "Individuazione delle aziende ospedaliere"),
            entry("095R0755", "REGIONE VALLE D'AOSTA", "LEGGE REGIONALE 11 aprile 1995 , n. 8", "Norme")]
    (raw / "index.json").write_text(json.dumps({"acts": acts}))
    for a in acts:
        page = '<div id="testa_atto_preview"><h1>REGIONE</h1><pre>Norme.</pre></div><div class="wrapper_pre"><PRE>Art. 1.\n  1. La Regione promuove.\n</PRE></div>'
        (raw / "acts" / f"{a['gu_date']}_{a['code']}.html").write_text(page)
    monkeypatch.setattr(gu_regioni.C, "RAW", str(tmp_path))
    laws, problems, _ = gu_regioni.convert_region("valle.d.aosta", write=False)
    assert [a["key"] for a in laws] == ["legge.regionale.valle.d.aosta:1995-04-11;8"]
    assert [(p["code"], p["problem"]) for p in problems] == [("095R0754", "an act of sicilia, filed under valle.d.aosta; not taken")]
