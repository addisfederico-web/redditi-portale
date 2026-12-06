"""Entrate e spese di cassa dei comuni (SIOPE): incassi e pagamenti di ogni comune per anno e per
codice gestionale, più una sintesi per titolo di bilancio (tributi, trasferimenti, spese correnti,
investimenti, rimborso prestiti...). Fonte: MEF - Ragioneria Generale dello Stato, banca dati SIOPE
gestita da Banca d'Italia (www.siope.it), licenza CC BY 4.0.

Formato della fonte: SIOPE_ENTRATE.<anno>.zip / SIOPE_USCITE.<anno>.zip, CSV senza intestazione
(codice_ente, anno, mese, codice_gestionale, importo in centesimi, mensile non cumulato) e
SIOPE_ANAGRAFICHE.zip (enti e descrizioni dei codici).

Uscite:
  dati/siope/<tipo>_<anno>.csv.gz       codice_istat, codice_gestionale, importo_euro, mesi
  dati/siope/sintesi_comuni.csv         una riga per comune e anno, totali per titolo
  dati/siope/codici_gestionali.csv      descrizione dei codici (comparto comuni)
  dati/siope/enti_comuni.csv            codice ente SIOPE -> comune
L'anno in corso e il precedente si ricontrollano a ogni esecuzione (dati mensili in arrivo).
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import sys
import time
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import requests

BASE = "https://www.siope.it/documenti/siope2/open/last/"
DATI = Path("dati") / "siope"
STATO = DATI / "stato.json"
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
PRIMO_ANNO = 2017  # dal 2017 codifica armonizzata (D.M. 9/6/2016)
TITOLI = {
    "entrate": {"1": "tributarie", "2": "trasferimenti_correnti", "3": "extratributarie", "4": "conto_capitale",
                "5": "riduzione_attivita_finanziarie", "6": "accensione_prestiti", "7": "anticipazioni_tesoriere",
                "9": "conto_terzi_partite_giro", "0": "da_regolarizzare"},
    "uscite": {"1": "spese_correnti", "2": "spese_conto_capitale", "3": "incremento_attivita_finanziarie",
               "4": "rimborso_prestiti", "5": "chiusura_anticipazioni", "7": "conto_terzi_partite_giro",
               "0": "da_regolarizzare"},
}


def scarica(nome: str) -> bytes | None:
    for i in range(4):
        try:
            r = requests.get(BASE + nome, headers=H, timeout=(30, 900))
            if r.status_code == 404:
                return None
            if r.status_code == 200 and r.content[:2] == b"PK":
                return r.content
        except requests.RequestException as e:
            print(f"  {nome}: {e}")
        time.sleep(20 * (i + 1))
    return None


def righe_zip(b: bytes, prefisso: str = ""):
    z = zipfile.ZipFile(io.BytesIO(b))
    nome = next(n for n in z.namelist() if n.upper().startswith(prefisso.upper()) and n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        yield from csv.reader(io.TextIOWrapper(fh, encoding="latin-1", newline=""))


def anagrafiche() -> dict[str, dict]:
    b = scarica("SIOPE_ANAGRAFICHE.zip")
    if b is None:
        raise RuntimeError("anagrafiche SIOPE non disponibili")
    enti = {}
    for r in righe_zip(b, "ANAG_ENTI_SIOPE"):
        if len(r) != 9:
            continue
        cod, dal, al, cf, den, com, prov, pop, tipo = (x.strip() for x in r)
        if tipo.upper() != "COMUNE" or not com.isdigit() or not prov.isdigit():
            continue
        if cod in enti and enti[cod]["al"] >= al:
            continue
        enti[cod] = {"codice_istat": prov.zfill(3) + com.zfill(3), "comune": den, "codice_fiscale": cf,
                     "popolazione": pop, "dal": dal, "al": al}
    with (DATI / "enti_comuni.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codice_ente_siope", "codice_istat", "comune", "codice_fiscale", "popolazione", "valido_dal", "valido_al"])
        for cod, e in sorted(enti.items()):
            w.writerow([cod, e["codice_istat"], e["comune"], e["codice_fiscale"], e["popolazione"], e["dal"], e["al"]])
    codici = {}
    for tipo, pref in (("entrate", "ANAG_CODGEST_ENTRATE"), ("uscite", "ANAG_CODGEST_USCITE")):
        for r in righe_zip(b, pref):
            if len(r) != 5:
                continue
            cod, comparto, desc, dal, al = (x.strip() for x in r)
            if not cod.isdigit() or not desc:
                continue
            k = (tipo, cod)
            # preferenza al comparto dei comuni (PRO), poi alla versione più recente
            rango = (comparto == "PRO", dal)
            if k not in codici or rango > codici[k][0]:
                codici[k] = (rango, desc, comparto)
    codici = [[t, c, v[1], v[2]] for (t, c), v in codici.items()]
    if codici:
        with (DATI / "codici_gestionali.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tipo", "codice_gestionale", "descrizione", "comparto"])
            w.writerows(sorted(codici))
    print(f"anagrafiche: {len(enti)} enti comunali, {len(codici)} codici")
    return enti


def elabora(tipo: str, anno: int, enti: dict, stato: dict) -> bool:
    nome = f"SIOPE_{tipo.upper()}.{anno}.zip"
    out = DATI / f"{tipo}_{anno}.csv.gz"
    chiave = f"{tipo}_{anno}"
    if out.exists() and chiave in stato and anno < date.today().year - 1:
        return False
    b = scarica(nome)
    if b is None:
        print(f"{nome}: non disponibile")
        return False
    imp = hashlib.sha256(b).hexdigest()
    if out.exists() and stato.get(chiave, {}).get("sha256") == imp:
        print(f"{nome}: invariato")
        return False
    acc: dict[tuple, list] = defaultdict(lambda: [0, set()])
    for r in righe_zip(b):
        if len(r) != 5:
            continue
        cod, a, mese, cg, importo = (x.strip() for x in r)
        e = enti.get(cod)
        if e is None or a != str(anno):
            continue
        try:
            v = int(importo)
        except ValueError:
            continue
        x = acc[(e["codice_istat"], cg)]
        x[0] += v
        x[1].add(int(mese))
    with gzip.open(out, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "codice_gestionale", "importo_euro", "mesi"])
        for (ist, cg), (v, mesi) in sorted(acc.items()):
            w.writerow([ist, cg, f"{v / 100:.2f}", len(mesi)])
    stato[chiave] = {"sha256": imp, "righe": len(acc), "comuni": len({k[0] for k in acc}), "aggiornato": str(date.today())}
    print(f"{nome}: {stato[chiave]['comuni']} comuni, {len(acc)} righe")
    return True


def sintesi() -> None:
    tot: dict[tuple, dict] = defaultdict(lambda: defaultdict(float))
    mesi: dict[tuple, int] = {}
    for p in sorted(DATI.glob("*_*.csv.gz")):
        tipo, anno = p.name[:-7].split("_")
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                k = (r["codice_istat"], anno)
                titolo = TITOLI[tipo].get(r["codice_gestionale"][:1], "altro")
                tot[k][f"{tipo}_{titolo}"] += float(r["importo_euro"])
                mesi[k] = max(mesi.get(k, 0), int(r["mesi"]))
    colonne = [f"{t}_{n}" for t in ("entrate", "uscite") for n in TITOLI[t].values()]
    with (DATI / "sintesi_comuni.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "anno", "mesi_disponibili"] + colonne)
        for (ist, anno), v in sorted(tot.items()):
            w.writerow([ist, anno, mesi[(ist, anno)]] + [f"{v.get(c, 0):.2f}" for c in colonne])
    print(f"sintesi: {len(tot)} righe")


def main() -> int:
    DATI.mkdir(parents=True, exist_ok=True)
    stato = json.loads(STATO.read_text()) if STATO.exists() else {}
    enti = anagrafiche()
    cambiato = False
    for anno in range(PRIMO_ANNO, date.today().year + 1):
        for tipo in ("entrate", "uscite"):
            cambiato |= elabora(tipo, anno, enti, stato)
            STATO.write_text(json.dumps(stato, indent=1))
    if cambiato or not (DATI / "sintesi_comuni.csv").exists():
        sintesi()
    return 0


if __name__ == "__main__":
    sys.exit(main())
