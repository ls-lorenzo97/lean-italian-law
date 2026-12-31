"""Download the act Normattiva holds under the number and year of a citation whose other details are wrong.

  python3 -I tools/fetch_held.py      writes data/sources-held.json and data/raw/held/

A citation names an act by type, date and number. When Normattiva has no act of that type and
date (tools/fetch_cited.py), or has one of that date and number but of another type, the act it
holds under the same number and year is what the citation's number names: the official
collection numbers acts in one series per year (laws, decree-laws, legislative decrees and
regulations alike). For each such citation this records Normattiva's search on number and year
(how many acts it finds, and the hash of its answer) and downloads the act found, as AKN, like
the cited acts. tools/generate_cited.py turns the two identities into Lean data, and the kernel
lists where they differ.
"""
import argparse
import glob
import io
import json
import os
import shutil
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from actref import ActId  # noqa: E402
from fetch import API, safe_extract, sha256  # noqa: E402
from fetch_cited import (ATTRIBUTION, ROOT, SOURCES, TYPES, act_of_urn, call, export, family, folder, now,  # noqa: E402
                         request_body, urn_of)

RAW = os.path.join(ROOT, "data", "raw", "held")
HELD = os.path.join(ROOT, "data", "sources-held.json")
_KIND = {name: kind for kind, (_, name) in TYPES.items()}


def _kind(key: str) -> str:
    return key.split(":", 1)[0]


def wanted(sources: list) -> list:
    """Requested keys whose act is not on Normattiva under the cited type and date while Normattiva
    names an act under the same number and year, or is there under its date and number with another type."""
    out = []
    for s in sources:
        if "error" in s and "Normattiva's act n." in s["error"]:
            out.append(s["requested"])
        elif "key" in s and family(_kind(s["requested"])) != family(_kind(s["key"])):
            out.append(s["requested"])
    return sorted(out)


def held_of(answer: dict):
    """(acts found, the act) for Normattiva's answer to a search on number and year; the act only when it is one."""
    hits = answer.get("numeroAttiTrovati") or 0
    if hits != 1:
        return hits, None
    a = answer["listaAtti"][0]
    return 1, ActId(kind=_KIND[a["denominazioneAtto"]], year=int(a["annoProvvedimento"]),
                    number=int(a["numeroProvvedimento"]), date=a["dataEmanazione"][:10])


def search(number: int, year: int):
    body = {"numeroProvvedimento": number, "annoProvvedimento": year, "titoloContainsType": "ALL_WORDS",
            "testoContainsType": "ALL_WORDS", "limitaAnniVigenza": False,
            "paginazione": {"paginaCorrente": 1, "numeroElementiPerPagina": 10}}
    st, _, b = call("POST", API + "/ricerca/avanzata", body)
    if st != 200:
        raise RuntimeError(f"ricerca/avanzata {number}/{year}: {st}")
    return body, b


def download(act: ActId, cited: dict) -> dict:
    """The act's AKN file: the cited acts' copy when there is one, else a new download."""
    for s in cited:
        if s.get("key") == act.key and "file" in s and os.path.exists(os.path.join(ROOT, s["file"])):
            return {k: s[k] for k in ("key", "urn", "file", "url", "token", "request", "retrieved", "sha256",
                                      "bytes", "xml_sha256")}
    body = request_body(act, typed=True)
    token, url, blob, status = export(body)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        xmls = [i.filename for i in z.infolist() if i.filename.endswith(".xml")]
        if len(xmls) != 1:
            raise RuntimeError(f"{act.key}: {len(xmls)} acts in the answer")
        dest = os.path.join(RAW, folder(act.key))
        shutil.rmtree(dest, ignore_errors=True)
        os.makedirs(dest)
        safe_extract(z, dest)
    path = glob.glob(os.path.join(dest, "**", "*.xml"), recursive=True)[0]
    urn = urn_of(path)
    if act_of_urn(urn) != act:
        raise RuntimeError(f"{act.key}: Normattiva answered {urn}")
    return {"key": act.key, "urn": urn, "file": os.path.relpath(path, ROOT), "url": url, "token": token,
            "request": {"url": API + "/ricerca-asincrona/nuova-ricerca", "body": body}, "retrieved": now(),
            "sha256": sha256(blob), "bytes": len(blob), "xml_sha256": sha256(open(path, "rb").read()),
            "status": status}


def main(argv: list) -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    cited = json.load(open(SOURCES))["acts"]
    out = []
    for key in wanted(cited):
        kind, rest = key.split(":", 1)
        year, number = int(rest[:4]), int(rest.split(";")[1])
        body, raw = search(number, year)
        os.makedirs(os.path.join(RAW, folder(key)), exist_ok=True)
        path = os.path.join(RAW, folder(key), "search.json")
        with open(path, "wb") as f:
            f.write(raw)
        answer = json.loads(raw)
        hits, act = held_of(answer)
        row = {"cited": key, "search": {"url": API + "/ricerca/avanzata", "body": body, "retrieved": now(),
                                        "file": os.path.relpath(path, ROOT), "sha256": sha256(raw), "hits": hits,
                                        "found": [a.get("descrizioneAtto") for a in answer.get("listaAtti") or []]}}
        if act is None:
            row["error"] = f"{hits} acts under n. {number} of {year}"
        else:
            try:
                row["held"] = download(act, cited)
            except (RuntimeError, ValueError, zipfile.BadZipFile) as e:
                row["error"] = str(e)
        print(f"{key}: {hits} act(s); " + (row["held"]["urn"] if "held" in row else row["error"]))
        out.append(row)
    with open(HELD, "w") as f:
        json.dump({"attribution": ATTRIBUTION, "acts": out}, f, indent=1, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
