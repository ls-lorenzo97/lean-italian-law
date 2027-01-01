"""Convert the Centre-South regions, write their provenance and a short report.

  python3 -I tools/regions/cs_report.py [--regions lazio campania puglia abruzzo molise] [--shared]
  python3 -I tools/regions/cs_report.py --report gu-nord [--shared]   # Valle d'Aosta, FVG, Bolzano (from the GU)

For each region: runs its converter (data/raw/regions/<r> -> data/model/regions/<r>.jsonl.gz),
writes data/model/regions/sources/<r>.json (every request: URL, time, status, bytes, SHA-256,
plus the source's licence and notes) and data/model/regions/report-centro-sud.json/.md.
With --shared, copies the models and provenance to {model,sources}/ in the shared folder
($REGIONI_OUT, by default data/raw/regioni).

The numbering check lists, year by year, the law numbers missing between 1 and the highest
number held. The Gazzetta Ufficiale check compares the laws held with the laws the GU 3a Serie
Speciale republished (from 1988): a law the GU has and the region's banca dati lacks is listed.
"""
import argparse
import collections
import gzip
import importlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402

OUT = os.path.join(C.ROOT, "data", "model", "regions")
GU_REGIONS = ("abruzzo", "molise", "valle.d.aosta", "friuli.venezia.giulia", "provincia.bolzano")
APART = ("provincia.bolzano",)  # in the folder "gu": tools/regions/bolzano.py adds from it what the Province's own database lacks
REPORTS = {
    "centro-sud": {"title": "Leggi regionali del Centro-Sud: rapporto",
                   "names": {"lazio": "Lazio", "campania": "Campania", "puglia": "Puglia", "abruzzo": "Abruzzo",
                             "molise": "Molise"},
                   "code": "lazio.py, campania.py, puglia.py, abruzzo.py, molise.py, gu_regioni.py, cs_common.py, cs_report.py"},
    "gu-nord": {"title": "Valle d'Aosta, Friuli Venezia Giulia e Provincia di Bolzano dalla Gazzetta Ufficiale: rapporto",
                "names": {"valle.d.aosta": "Valle d'Aosta", "friuli.venezia.giulia": "Friuli Venezia Giulia",
                          "provincia.bolzano": "Provincia autonoma di Bolzano"},
                "code": "gu_regioni.py, cs_common.py, cs_report.py"},
}

SOURCES = {
    "lazio": {
        "name": "Consiglio regionale del Lazio, banca dati delle leggi regionali (testo coordinato); regolamenti e leggi "
                "statutarie dalla Gazzetta Ufficiale, 3a Serie Speciale (testo originario)",
        "url": "https://www.consiglio.regione.lazio.it/consiglio-regionale/?vw=leggiregionali",
        "licence": "not stated for the texts (the site footer licenses its images under CC BY-NC-SA 2.0)",
        "disclaimer": "Il testo non ha valore legale; rimane, dunque, inalterata l'efficacia degli atti legislativi originari.",
        "raw": ["lazio", "gu-regioni"],
        "missing": [
            "La banca dati del Consiglio ha solo le leggi (la voce \"Regolamenti\" del sito raccoglie i regolamenti "
            "interni del Consiglio). I regolamenti regionali e le leggi statutarie vengono quindi dalla Gazzetta "
            "Ufficiale, 3a Serie Speciale: testo originario, senza modifiche e senza stato (status vuoto), e solo "
            "quelli che la GU ha pubblicato (dal 1988).",
            "Data del testo vigente non indicata dalla fonte (version vuoto): il testo è quello in linea alla data dello scarico.",
            "Leggi abrogate spesso ridotte a \"Omissis\" con la nota di abrogazione: niente testo, stato repealed dalla nota.",
            "Leggi più vecchie senza intestazioni \"Art.\": il testo è un solo pseudo-articolo (n vuoto, d null), "
            "segnalato con no_article_heads; i paragrafi numerati non sono stati presi per articoli.",
            "Allegati pubblicati solo come file (PDF): una parte senza articoli con href.",
        ],
    },
    "campania": {
        "name": "Regione Campania, banca dati Normativa Regione Campania (leggi e regolamenti regionali)",
        "url": "https://www.regione.campania.it/normativa/",
        "licence": "not stated",
        "disclaimer": "",
        "raw": ["campania"],
        "missing": [
            "Leggi abrogate: la pagina ha solo il titolo e il PDF del testo abrogato, quindi niente articoli "
            "(stato repealed dall'etichetta \"(Abrogata)\"; il PDF è in files).",
            "Data del testo vigente non indicata dalla fonte (version vuoto).",
            "Alcuni articoli hanno solo la rubrica \"Rinviato dal Consiglio dei Ministri\": restano senza commi.",
            "Leggi dichiarate illegittime per intero senza \"(Abrogata)\" nell'etichetta: restano live, con la "
            "parola della fonte (nome dell'allegato PDF) in status_note.",
        ],
    },
    "puglia": {
        "name": "Consiglio regionale della Puglia, Bussola Normativa (leggi e regolamenti regionali)",
        "url": "https://bussolanormativa.consiglio.puglia.it/public/Leges/",
        "licence": "not stated",
        "disclaimer": "La presente Banca Dati non riveste carattere di ufficialità",
        "raw": ["puglia"],
        "missing": [
            "Il campo \"Abrogato\" della scheda a volte dice \"No\" mentre le note abrogano la legge o tutti gli articoli: "
            "stato repealed, con status_field (la scheda) e la spiegazione in status_note.",
            "In molti testi la fonte ha perso gli apostrofi (\"dellente\"): lasciati come sono.",
        ],
    },
    "abruzzo": {
        "name": "Gazzetta Ufficiale, 3a Serie Speciale Regioni (testo originario), for the acts of the Regione Abruzzo",
        "url": "https://www.gazzettaufficiale.it",
        "licence": "Istituto Poligrafico e Zecca dello Stato; GU texts are official publications (not stated as a licence on the pages)",
        "disclaimer": "",
        "raw": ["gu-regioni"],
        "missing": [
            "Testo originario, senza le modifiche successive, e senza stato di vigenza (status vuoto): la banca dati "
            "del Consiglio regionale (testo vigente) non è raggiungibile da qui.",
            "Solo le leggi pubblicate nella GU dal 1988 (qualcuna del 1987): l'archivio della 3a Serie Speciale in linea "
            "comincia da quell'anno; le leggi 1971-1987 mancano.",
            "Bilanci e rendiconti: la GU spesso li riduce a \"(Omissis)\" o non ha il testo; segnalati con text_missing.",
            "Regolamenti: solo quelli che la GU ha pubblicato (pochi); dal 2013 l'Abruzzo li emana con decreto del "
            "Presidente (\"n. X/Reg.\"), presi come regolamento.regionale con il campo form.",
            "Statuto (28 dicembre 2006): la GU pubblica solo la promulgazione, il testo è omesso.",
        ],
        "blocked": "Consiglio regionale dell'Abruzzo (www./www2./consiglio.regione.abruzzo.it, crabruzzo.it): "
                   "the connection is closed during the TLS handshake (HTTPS) or the upstream times out (HTTP) from this environment",
    },
    "molise": {
        "name": "Gazzetta Ufficiale, 3a Serie Speciale Regioni (testo originario), for the acts of the Regione Molise",
        "url": "https://www.gazzettaufficiale.it",
        "licence": "Istituto Poligrafico e Zecca dello Stato; GU texts are official publications (not stated as a licence on the pages)",
        "disclaimer": "",
        "raw": ["gu-regioni"],
        "missing": [
            "Testo originario, senza le modifiche successive, e senza stato di vigenza (status vuoto): la banca dati "
            "del Consiglio regionale (testo vigente) blocca le richieste.",
            "Solo le leggi pubblicate nella GU dal 1988 al 2013: l'archivio della 3a Serie Speciale in linea comincia "
            "nel 1988 e l'ultimo atto del Molise che riporta è nella GU del 15 febbraio 2014 (l'indice arriva al "
            "dicembre 2026). Mancano quindi le leggi 1971-1987 e quelle dal 2014 a oggi.",
            "Bilanci e rendiconti: la GU spesso li riduce a \"(Omissis)\" o non ha il testo; segnalati con text_missing.",
            "Regolamenti: solo quelli che la GU ha pubblicato.",
        ],
        "blocked": "Consiglio regionale del Molise (consiglio.regione.molise.it): FortiWeb 'Web Page Blocked!' (HTTP 500, Attack ID "
                   "20000018) on every page; www.consiglio.regione.molise.it presents a self-signed FortiWeb certificate; "
                   "www.regione.molise.it resets the connection and for bur.regione.molise.it the proxy could not open a connection (502)",
    },
}

def _gu_source(name: str, missing: list, blocked: str) -> dict:
    return {"name": "Gazzetta Ufficiale, 3a Serie Speciale Regioni (testo originario), for the acts of " + name,
            "url": "https://www.gazzettaufficiale.it",
            "licence": "Istituto Poligrafico e Zecca dello Stato; GU texts are official publications (not stated as a licence on the pages)",
            "disclaimer": "", "raw": ["gu-regioni"], "blocked": blocked,
            "missing": ["Testo originario, senza le modifiche successive, e senza stato di vigenza (status vuoto).",
                        "Bilanci e rendiconti: la GU spesso li riduce a \"(Omissis)\" o non ha il testo; segnalati con text_missing.",
                        "Avvisi di rettifica della GU non applicati al testo."] + missing}


SOURCES.update({
    "valle.d.aosta": _gu_source("the Regione Valle d'Aosta", [
        "Solo gli atti pubblicati nella GU dal 1988: le leggi 1948-1987 mancano.",
        "Decreti del Presidente il cui titolo non dice \"regolamento\": kind decreto.presidente.regione."],
        "Consiglio Valle (www.consiglio.vda.it/app/leggieregolamenti): the connection is reset by the server"),
    "friuli.venezia.giulia": _gu_source("the Regione Friuli Venezia Giulia", [
        "Solo gli atti pubblicati nella GU dal 1988: le leggi 1964-1987 mancano.",
        "I regolamenti sono decreti del Presidente della Regione (\"n. 0123/Pres.\"): kind regolamento.regionale "
        "quando il titolo dice \"regolamento\", altrimenti decreto.presidente.regione; l'intestazione resta nel campo form.",
        "Le voci con intestazione provinciale archiviate dalla GU sotto il Friuli Venezia Giulia non sono prese (other_level)."],
        "Regione FVG, banca dati Leggi regionali (lexview-int.regione.fvg.it): the connection is reset by the server"),
    "provincia.bolzano": _gu_source("the Provincia autonoma di Bolzano", [
        "Serve solo per gli atti, e per i testi, che la banca dati della Provincia non ha (bolzano.py, che legge questo file "
        "nella cartella gu). Solo gli atti pubblicati nella GU dal 1988.",
        "I regolamenti sono decreti del Presidente della Provincia: kind regolamento.provinciale quando il titolo dice "
        "\"regolamento\", altrimenti decreto.presidente.provincia; l'intestazione resta nel campo form.",
        "La GU archivia sotto Bolzano anche atti della Regione Trentino-Alto Adige (leggi regionali, decreti del "
        "Presidente della Regione): non presi qui (other_level).",
        "Chiave: legge.provinciale.provincia.bolzano:aaaa-mm-gg;n, issuer provincia.bolzano (nome del formato comune)."],
        ""),
})


def provenance(region: str, laws: list) -> dict:
    meta = dict(SOURCES[region])
    raws = meta.pop("raw")
    log = []
    for r in raws:
        path = os.path.join(C.RAW, r, "fetch-log.jsonl")
        if os.path.exists(path):
            with open(path) as f:
                log.extend(json.loads(line) for line in f)
    sources = set(l["source"] for l in laws)
    acts = []
    for l in laws:  # acts taken from the GU: the POST and the file kept
        if "gu" not in l:
            continue
        p = os.path.join(C.RAW, "gu-regioni", "acts", f"{l['gu']['date']}_{l['gu']['code']}.html")
        if os.path.exists(p):
            with open(p, "rb") as f:
                b = f.read()
            acts.append({"key": l["key"], "request": "POST https://www.gazzettaufficiale.it/atto/stampa/regioni/originario "
                         f"dataPubblicazioneGazzetta={l['gu']['date']} codiceRedazionale={l['gu']['code']}",
                         "bytes": len(b), "sha256": C.sha256(b)})
    if region in GU_REGIONS:
        lists = [r for r in log if "ricercaArchivioCompleto" in r["url"] or "caricaDettaglio?" in r["url"]]
    else:
        for r in log:
            if r["url"] in sources and r.get("status") == 200:
                acts.append({"url": r["url"], "t": r["t"], "bytes": r["bytes"], "sha256": r["sha256"]})
        lists = [r for r in log if r["url"] not in sources and r["url"] != "https://www.gazzettaufficiale.it/atto/stampa/regioni/originario"]
    tls = os.path.join(C.RAW, region, "tls.json")
    out = {"region": region, **meta,
           "retrieved": {"first": log[0]["t"] if log else None, "last": log[-1]["t"] if log else None},
           "requests": len(log), "bytes": sum(r.get("bytes", 0) for r in log),
           "statuses": dict(collections.Counter(str(r.get("status")) for r in log)),
           "errors": [r for r in log if r.get("error")][:50],
           "lists": lists, "acts": acts}
    if os.path.exists(tls):
        out["tls"] = json.load(open(tls))
    return out


def gu_laws(region_names: list) -> dict:
    """(date, number) -> GU entry for the laws of a region in the GU 3a Serie Speciale."""
    path = os.path.join(C.RAW, "gu-regioni", "index.json")
    if not os.path.exists(path):
        return {}
    import gu_regioni as G
    idx = json.load(open(path))
    out = {}
    for a in idx["acts"]:
        if a["emettitore"] not in region_names:
            continue
        m = G._HEAD.match(a["head"])
        if not m or G.KINDS.get(" ".join(m.group(1).upper().split())) != "legge.regionale":
            continue
        d = C.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
        out.setdefault((d, m.group(5).rstrip(".,;")), a)
    return out


GU_NAMES = {"lazio": ["REGIONE LAZIO"], "campania": ["REGIONE CAMPANIA"], "puglia": ["REGIONE PUGLIA"],
            "abruzzo": ["REGIONE ABRUZZO"], "molise": ["REGIONE MOLISE"], "valle.d.aosta": [], "friuli.venezia.giulia": [],
            "provincia.bolzano": []}  # the last three come from the GU itself


_LEFT = re.compile(r"\s\(\d+[a-z]?\)(?=[\s.;,:\]]|$)")


def href_forms(commi: list) -> list:
    """The shapes of the links the source marks in the text (digits as N), most frequent first,
    with an example of each: what tools/regions/region_refs.py has to read."""
    forms, ex = collections.Counter(), {}
    for c in commi:
        for _, _, h in c["r"]:
            f = re.sub(r"\d+", "N", h)
            forms[f] += 1
            ex.setdefault(f, h)
    return [{"form": f, "count": n, "example": ex[f]} for f, n in forms.most_common(25)]


def stats(region: str, laws: list, problems: list) -> dict:
    arts = [a for l in laws for p in l["parts"] for a in p["articles"]]
    commi = [c for a in arts for c in a["c"]]
    kinds = collections.Counter(l["kind"] for l in laws)
    status = collections.Counter((l["kind"], l["status"] or "unknown") for l in laws)
    dates = sorted(l["date"] for l in laws if l["date"])
    gaps = {}
    by_year = collections.defaultdict(list)
    for l in laws:
        if l["kind"] in ("legge.regionale", "legge.provinciale") and re.match(r"^\d+$", str(l["number"])):
            by_year[l["date"][:4]].append(int(l["number"]))
    for y, nums in sorted(by_year.items()):
        miss = [n for n in range(1, max(nums) + 1) if n not in set(nums)]
        if miss:
            gaps[y] = miss
    reg_gaps, reg_years = {}, collections.defaultdict(list)
    for l in laws:
        if l["kind"] in ("regolamento.regionale", "regolamento.provinciale") and re.match(r"^\d+$", str(l["number"])) \
                and not l.get("form"):
            reg_years[l["date"][:4]].append(int(l["number"]))
    for y, nums in sorted(reg_years.items()):
        miss = [n for n in range(1, max(nums) + 1) if n not in set(nums)]
        if miss:
            reg_gaps[y] = miss
    held = set((l["date"], str(l["number"])) for l in laws if l["kind"] == "legge.regionale")
    gu = gu_laws(GU_NAMES[region])
    by_year_number = collections.defaultdict(list)
    for d, n in held:
        by_year_number[(d[:4], n)].append(d)
    gu_missing = sorted(k for k in gu if k not in held and not by_year_number.get((k[0][:4], k[1])))
    gu_date_differs = sorted([f"{d};{n}", by_year_number[(d[:4], n)]] for d, n in gu
                             if (d, n) not in held and by_year_number.get((d[:4], n)))
    extra = {}
    if region == "campania":
        import campania
        crc = campania.consiglio_list()
        allheld = set((l["kind"], l["date"], str(l["number"])) for l in laws)
        extra = {"consiglio_acts": len(crc), "consiglio_period": [min(k[1] for k in crc), max(k[1] for k in crc)] if crc else None,
                 "consiglio_acts_missing_here": [f"{k};{d};{n}" for k, d, n in sorted(crc) if (k, d, n) not in allheld]}
    return {
        "region": region, "acts": len(laws), "kinds": dict(kinds),
        "status": {f"{k}:{s}": n for (k, s), n in sorted(status.items())},
        "period": [dates[0], dates[-1]] if dates else None,
        "articles": len(arts), "articles_repealed": sum(1 for a in arts if a.get("x")),
        "articles_without_text": sum(1 for a in arts if not a["c"] and not a.get("x")),
        "articles_without_number": sum(1 for a in arts if a["d"] is None),
        "acts_without_articles": sum(1 for l in laws if not any(p["articles"] for p in l["parts"])),
        "live_acts_without_articles": [l["key"] for l in laws if l["status"] == "live"
                                       and not any(p["articles"] for p in l["parts"])],
        "commi": len(commi), "commi_repealed": sum(1 for c in commi if c.get("x")),
        "references": sum(len(c["r"]) for c in commi),
        "href_forms": href_forms(commi),
        "articles_with_notes": sum(1 for a in arts if a.get("notes")),
        "commi_with_notes": sum(1 for c in commi if c.get("notes")),
        "parts_gone": sum(len(p.get("gone", [])) for l in laws for p in l["parts"]),
        "markers_left_in_text": sum(len(_LEFT.findall(c["t"])) for c in commi),
        "numbering_gaps": gaps, "numbering_gaps_total": sum(len(v) for v in gaps.values()),
        "regolamenti_numbering_gaps": reg_gaps, "regolamenti_numbering_gaps_total": sum(len(v) for v in reg_gaps.values()),
        "sources_used": dict(collections.Counter(_host(l["source"]) for l in laws)),
        "text_missing": dict(collections.Counter(l["text_missing"] for l in laws if l.get("text_missing"))),
        "decree_regolamenti": sum(1 for l in laws if l.get("form")),
        "gu_laws_1988_on": len(gu), "gu_laws_missing_here": [f"{d};{n}" for d, n in gu_missing],
        "gu_date_differs": gu_date_differs,
        "problems": problems, **extra,
    }


def _host(url: str) -> str:
    return re.sub(r"^https?://([^/]+).*$", r"\1", url)


_NOTICES = ("date_conflict", "listed twice", "errata", "GU: errata")


def _n(x) -> str:
    return f"{x:,}".replace(",", ".") if isinstance(x, int) else str(x)


def write_md(report: dict, path: str, which: str = "centro-sud") -> None:
    """The short report of each download, in Italian: how many acts, how many live, the period,
    what is missing and why, the link forms."""
    names = REPORTS[which]["names"]
    out = ["# " + REPORTS[which]["title"], "",
           ", ".join(names.values()) + ". Dati in model/<regione>.jsonl.gz, "
           "provenienza (ogni richiesta con URL, ora, stato, byte, SHA-256) in sources/<regione>.json. "
           f"Codice: tools/regions/ ({REPORTS[which]['code']}), solo libreria standard.", ""]
    out += ["| Regione | Fonte | Atti | Vigenti | Abrogati | Senza stato | Periodo | Articoli | Commi |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in names:
        if r not in report:
            continue
        s = report[r]
        st = collections.Counter()
        for k, n in s["status"].items():
            st[k.split(":")[1]] += n
        src = "Gazzetta Ufficiale, testo originario" if r in GU_REGIONS else SOURCES[r]["url"]
        if r == "lazio" and "www.gazzettaufficiale.it" in s.get("sources_used", {}):
            src += " (leggi); Gazzetta Ufficiale, testo originario (regolamenti e leggi statutarie)"
        out.append(f"| {names[r]} | {src} | {_n(s['acts'])} | {_n(st['live'])} | {_n(st['repealed'])} | "
                   f"{_n(st['unknown'])} | {' / '.join(s['period'] or [])} | {_n(s['articles'])} | {_n(s['commi'])} |")
    for r in names:
        if r not in report:
            continue
        s, meta = report[r], SOURCES[r]
        out += ["", f"## {names[r]}", "", f"Fonte: {meta['name']} ({meta['url']}). Licenza: {meta['licence']}."]
        if meta.get("blocked"):
            out.append(f"Banca dati regionale non usata: {meta['blocked']}. Il blocco non è stato aggirato.")
        out += ["", f"- Atti: {_n(s['acts'])} ({', '.join(f'{k}: {_n(v)}' for k, v in s['kinds'].items())}); "
                f"stato: {', '.join(f'{k}: {_n(v)}' for k, v in s['status'].items())}.",
                f"- Articoli: {_n(s['articles'])}, di cui abrogati {_n(s['articles_repealed'])}, senza testo "
                f"{_n(s['articles_without_text'])}, senza numero (allegati, testi senza \"Art.\") {_n(s['articles_without_number'])}; "
                f"atti senza articoli: {_n(s['acts_without_articles'])} (vigenti: {len(s['live_acts_without_articles'])}).",
                f"- Commi: {_n(s['commi'])}, abrogati {_n(s['commi_repealed'])}; note redazionali su "
                f"{_n(s['commi_with_notes'])} commi e {_n(s['articles_with_notes'])} articoli; parti abrogate per intero "
                f"senza articoli (part[\"gone\"]): {_n(s['parts_gone'])}; richiami di nota rimasti nel testo perché la nota "
                f"manca nella fonte: {_n(s['markers_left_in_text'])}.",
                f"- Fonti dei testi: {', '.join(f'{h} {_n(n)}' for h, n in s.get('sources_used', {}).items())}.",
                f"- Numerazione delle leggi: {_n(s['numbering_gaps_total'])} numeri mancanti fra 1 e il più alto di ogni anno"
                + (f" ({'; '.join(f'{y}: ' + ', '.join(map(str, v[:12])) + ('…' if len(v) > 12 else '') for y, v in list(s['numbering_gaps'].items())[:8])}"
                   + ("; …" if len(s['numbering_gaps']) > 8 else "") + ")" if s["numbering_gaps"] else "") + ".",
                ]
        if s.get("text_missing"):
            out.append("- Atti senza testo nella fonte: " + "; ".join(f"{k}: {_n(v)}" for k, v in s["text_missing"].items())
                       + " (chiave, titolo e data ci sono; parts vuoto).")
        if s.get("decree_regolamenti"):
            out.append(f"- Regolamenti emanati con decreto del Presidente (campo form): {_n(s['decree_regolamenti'])}.")
        if s.get("regolamenti_numbering_gaps_total"):
            g = s["regolamenti_numbering_gaps"]
            out.append(f"- Numerazione dei regolamenti: {_n(s['regolamenti_numbering_gaps_total'])} numeri mancanti fra 1 e il "
                       f"più alto di ogni anno ({'; '.join(f'{y}: ' + ', '.join(map(str, v[:8])) + ('…' if len(v) > 8 else '') for y, v in list(g.items())[:6])}"
                       + ("; …" if len(g) > 6 else "") + ").")
        if s["gu_laws_1988_on"] and r not in GU_REGIONS:
            miss = s["gu_laws_missing_here"]
            dd = s.get("gu_date_differs", [])
            out.append(f"- Confronto con la Gazzetta Ufficiale (3a Serie Speciale, dal 1988): {_n(s['gu_laws_1988_on'])} leggi "
                       f"nella GU; {len(miss)} non trovate qui con lo stesso anno e numero"
                       + (f" ({', '.join(miss[:15])}{'…' if len(miss) > 15 else ''})" if miss else "")
                       + (f"; {len(dd)} con la stessa legge (anno e numero) ma una data diversa fra GU e fonte"
                          f" (es. {', '.join(f'GU {a} / fonte {b[0]}' for a, b in dd[:4])})" if dd else "") + ".")
        if "consiglio_acts" in s:
            miss = s["consiglio_acts_missing_here"]
            out.append(f"- Confronto con l'elenco del Consiglio regionale (www.cr.campania.it; le voci con data e numero nel titolo, "
                       f"{' / '.join(s.get('consiglio_period') or [])}): {_n(s['consiglio_acts'])} leggi, "
                       f"{len(miss)} non trovati qui" + (f" ({', '.join(miss[:15])}{'…' if len(miss) > 15 else ''})" if miss else "") + ".")
        if s["href_forms"]:
            out.append("- Forma dei link nel testo (cifre come N): " + "; ".join(
                f"`{h['form']}` ({_n(h['count'])}, es. `{h['example']}`)" for h in s["href_forms"][:5]) + ".")
        else:
            out.append("- La fonte non marca link nel testo.")
        failed = [p for p in s["problems"] if not p["problem"].startswith(_NOTICES)]
        errata = [p for p in s["problems"] if p["problem"].endswith("errata, not an act")]
        notices = [p for p in s["problems"] if p["problem"].startswith(_NOTICES) and p not in errata]
        if errata:
            out.append(f"- Avvisi di rettifica ed errata-corrige nella GU (non sono atti; le correzioni non sono applicate "
                       f"al testo): {len(errata)} ({', '.join(str(p.get('code') or p.get('id')) for p in errata[:12])}"
                       f"{'…' if len(errata) > 12 else ''}).")
        if failed:
            out.append(f"- Atti non convertiti: {len(failed)} (" + "; ".join(
                f"{p.get('id') or p.get('code')}: {p['problem']}" for p in failed[:10]) + ").")
        if notices:
            out.append(f"- Dati della fonte corretti o da verificare: {len(notices)} (" + "; ".join(
                f"{p.get('id') or p.get('code')}: {p['problem']}" for p in notices[:12]) + ").")
        out += ["", "Cosa manca e perché:"] + [f"- {m}" for m in meta.get("missing", [])]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def out_of(region: str) -> str:
    """The folder of a Region's model."""
    return os.path.join(OUT, "gu") if region in APART else OUT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", choices=sorted(REPORTS), default="centro-sud")
    ap.add_argument("--regions", nargs="+", default=None)
    ap.add_argument("--shared", action="store_true")
    args = ap.parse_args()
    regions = args.regions or list(REPORTS[args.report]["names"])
    report = {}
    for r in regions:
        if r in GU_REGIONS:
            import gu_regioni
            laws, problems, _ = gu_regioni.convert_region(r, out_of(r))
        else:
            laws, problems = importlib.import_module(r).convert(argparse.Namespace(out=OUT))
        prov = provenance(r, laws)
        os.makedirs(os.path.join(out_of(r), "sources"), exist_ok=True)
        with open(os.path.join(out_of(r), "sources", f"{r}.json"), "w") as f:
            json.dump(prov, f, ensure_ascii=False, indent=1)
        report[r] = stats(r, laws, problems)
        s = report[r]
        print(f"{r}: {s['acts']} acts {s['kinds']} {s['status']} period {s['period']} "
              f"gaps {s['numbering_gaps_total']} gu-missing {len(s['gu_laws_missing_here'])}", flush=True)
    path = os.path.join(OUT, f"report-{args.report}.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(report)
    with open(path, "w") as f:
        json.dump(old, f, ensure_ascii=False, indent=1)
    md = os.path.join(OUT, f"rapporto-{args.report}.md")
    write_md(old, md, args.report)
    if args.shared:
        for sub in ("model", "sources"):
            os.makedirs(os.path.join(C.SHARED, sub), exist_ok=True)
        for r in regions:
            shutil.copyfile(os.path.join(out_of(r), f"{r}.jsonl.gz"), os.path.join(C.SHARED, "model", f"{r}.jsonl.gz"))
            shutil.copyfile(os.path.join(out_of(r), "sources", f"{r}.json"), os.path.join(C.SHARED, "sources", f"{r}.json"))
        shutil.copyfile(md, os.path.join(C.SHARED, os.path.basename(md)))
        shutil.copyfile(path, os.path.join(C.SHARED, "sources", os.path.basename(path)))


if __name__ == "__main__":
    main()
