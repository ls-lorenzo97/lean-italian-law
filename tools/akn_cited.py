"""Parse the cited acts (Normattiva AKN, one <act> with <article>s) into the article model.

  python3 -I tools/akn_cited.py      writes data/model/cited/<key>.json for every act
                                     in data/sources-cited.json

Only the articles of the act's <body> count: articles inside <attachments>
belong to annexed texts and are counted apart. Update notes ("AGGIORNAMENTO",
after a line of dashes) are dropped and amendment brackets "((...))" removed,
as for the codes. A repeal stub is recognised with the same rule as the codes
(akn.is_repealed).
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from akn import AKN, _flatten_children, clean_chunk, is_repealed, parse_akn_docs, split_article, squeeze  # noqa: E402
from desig import parse_desig  # noqa: E402
from fetch_cited import SOURCES, folder  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model", "cited")

_NUM = re.compile(r"^\s*(?:Art(?:icolo|\.)?)\s*(.*?)\s*\.?\s*$", re.I)


# Latin ranks above vicies (20), written "vicies semel", "viciesbis", "vicies-ter", ...
_VICIES = {"semel": 21, "bis": 22, "ter": 23, "quater": 24, "quinquies": 25, "sexies": 26, "septies": 27}
_VICIES_RE = re.compile(r"^(\d+)[\s\-]*vicies[\s\-]*(" + "|".join(_VICIES) + r")$", re.I)


def label_desig(num_text: str):
    """("4-bis.1", (4, 2, 1, 0)) from "Art. 4-bis.1."; "unico" counts as art. 1;
    "01", "02" (inserted before art. 1) are (0, 0, 1, 0), (0, 0, 2, 0);
    "69-vicies-semel" is rank 21. Raises ValueError for designations the
    four-part model cannot hold ("60-bis.4-bis")."""
    m = _NUM.match(" ".join(num_text.split()))
    label = (m.group(1) if m else num_text).strip().rstrip(".").strip()
    if label.lower() == "unico":
        return "unico", (1, 0, 0, 0)
    z = re.fullmatch(r"0(\d+)", label)
    if z:
        return label, (0, 0, int(z.group(1)), 0)
    v = _VICIES_RE.match(label)
    if v:
        return label, (int(v.group(1)), _VICIES[v.group(2).lower()], 0, 0)
    return label, parse_desig(label)


def _text(article) -> str:
    """Article body text without update notes, whitespace squeezed."""
    parts: list = []
    for para in article.iter(AKN + "paragraph"):
        ps = para.findall(f"{AKN}content/{AKN}p") or para.findall(f".//{AKN}p")
        if ps and "".join(ps[0].itertext()).strip().startswith("---"):
            break  # update notes follow
        for p in ps:
            if parts:
                parts.append("\n\n")
            _flatten_children(p, parts, [])
    if not parts:  # no paragraph markup: take the article's own text after num and heading
        for ch in article:
            if ch.tag not in (AKN + "num", AKN + "heading"):
                parts.append(clean_chunk("".join(ch.itertext())))
    text, _ = squeeze("".join(parts))
    cut = re.search(r"(?:^|\n)\s*-{5,}", text)
    return text[:cut.start()].rstrip() if cut else text


def _cells_of(el, out: list) -> None:
    """Text of every table cell under el, skipping editorial notes."""
    for ch in el:
        if ch.tag == AKN + "authorialNote":
            continue
        if ch.tag in (AKN + "td", AKN + "th"):
            t = " ".join(clean_chunk(" ".join(ch.itertext())).split())
            if t:
                out.append(t)
            continue
        _cells_of(ch, out)


def _table_cells(article) -> list:
    """Cells of the tables in an article's commi, one string each (the text leaves
    tables out); tables in the update notes are not the article's."""
    out: list = []

    def walk(el) -> bool:  # False once the update notes start
        for ch in el:
            if ch.tag == AKN + "authorialNote":
                continue
            if ch.tag == AKN + "paragraph":
                ps = ch.findall(f"{AKN}content/{AKN}p") or ch.findall(f".//{AKN}p")
                if ps and "".join(ps[0].itertext()).strip().startswith("---"):
                    return False
            if ch.tag == AKN + "table":
                _cells_of(ch, out)
            elif not walk(ch):
                return False
        return True

    walk(article)
    return out


def parse_act_xml(xml_bytes: bytes) -> dict:
    root = ET.fromstring(xml_bytes)
    act = root.find(AKN + "act")
    urn = next((a.get("value") for a in root.iter(AKN + "FRBRalias") if a.get("name") == "urn:nir"), None)
    body = act.find(AKN + "body")
    atts = act.find(AKN + "attachments")
    arts, anomalies = [], []
    for el in body.iter(AKN + "article") if body is not None else []:
        num = el.find(AKN + "num")
        num_text = "".join(num.itertext()) if num is not None else ""
        try:
            label, d = label_desig(num_text)
        except ValueError:
            eid = (el.get("eId") or "").removeprefix("art_")
            try:
                label, d = label_desig(eid)
            except ValueError:
                anomalies.append({"eId": el.get("eId"), "num": num_text,
                                  "problem": "designation the four-part model cannot hold; left out"})
                continue
            anomalies.append({"eId": el.get("eId"), "num": num_text, "problem": "designation from eId"})
        h = el.find(AKN + "heading")
        heading = " ".join(clean_chunk("".join(h.itertext())).split()) if h is not None else None
        text = _text(el)
        arts.append({"label": label, "desig": list(d), "eId": el.get("eId"), "heading": heading,
                     "text": text, "repealed": is_repealed(f"Art. {label}.\n" + text),
                     "table_cells": _table_cells(el)})
    n_att = sum(1 for _ in atts.iter(AKN + "article")) if atts is not None else 0
    annexes = _annexes(atts, anomalies) if atts is not None else {}
    body_text = " ".join(a["text"] for a in arts)
    approval = (len(arts) <= 2 and len(annexes) == 1 and re.search(r"\bapprovat[oa]\b", body_text, re.I)
                and re.search(r"\ballegat|\bunit[oa]\b", body_text, re.I))
    return {"urn": urn, "articles": arts, "attachment_articles": n_att + sum(len(x) for x in annexes.values()),
            "annexes": annexes, "approval_decree": bool(approval), "anomalies": anomalies}


_ANNEX_ART = re.compile(r"^(.*?)\s*-\s*art\.\s*(.+)$", re.I)


def _annexes(atts, anomalies: list) -> dict:
    """Annexed texts made of articles: Normattiva gives one <doc> per article, named
    "<annex>-art. N" (the TULPS, the legge fallimentare, Allegato 1 of a decree)."""
    out: dict = {}
    for d in parse_akn_docs(ET.tostring(atts)):
        m = _ANNEX_ART.match(d["name"])
        if not m:
            continue
        annex = " ".join(m.group(1).split())
        try:
            label, desig = label_desig(m.group(2))
        except ValueError:
            anomalies.append({"eId": d["name"], "num": m.group(2), "annex": annex,
                              "problem": "designation the four-part model cannot hold; left out"})
            continue
        text = re.sub(r"^\s*" + r"\s*".join(map(re.escape, d["name"].split())) + r"\s*",  # the name for a label
                      f"Art. {m.group(2)}\n", d["text"], count=1)  # "Regolamento di polizia veterinaria- art. 38"
        _, heading, body = split_article(text)
        out.setdefault(annex, []).append({"label": label, "desig": list(desig), "eId": d["name"], "heading": heading,
                                          "text": body, "repealed": is_repealed(text)})
    return out


def main(argv: list) -> None:
    os.makedirs(MODEL, exist_ok=True)
    sources = json.load(open(SOURCES))["acts"]
    for s in sources:
        if "file" not in s:
            continue
        act = parse_act_xml(open(os.path.join(ROOT, s["file"]), "rb").read())
        act.update(key=s["key"], requested=s["requested"])
        with open(os.path.join(MODEL, folder(s["key"]) + ".json"), "w") as f:
            json.dump(act, f, ensure_ascii=False, indent=0)
        arts = act["articles"]
        print(f"{s['key']}: {len(arts)} articles, {sum(a['repealed'] for a in arts)} repealed, "
              f"{act['attachment_articles']} in attachments, {len(act['anomalies'])} anomalies")


if __name__ == "__main__":
    main(sys.argv[1:])
