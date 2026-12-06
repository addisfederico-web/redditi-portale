"""Addizionale comunale all'IRPEF: aliquote, scaglioni e soglie di esenzione deliberate da
ogni comune, per anno d'imposta (dal 2001). Fonte: Ministero dell'Economia e delle Finanze,
Dipartimento delle Finanze (elenchi generali aggiornati quotidianamente).

Ogni file viene riscritto solo se cambia; gli ultimi anni si ricontrollano a ogni esecuzione
perché i comuni deliberano fino a fine anno e il MEF aggiorna gli elenchi di continuo.
Uscita: dati/addizionale_irpef/addizionale_irpef_ANNO.csv (UTF-8, separatore ',')
        dati/addizionale_irpef/aliquote_sintesi.csv (una riga per comune e anno)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import time
import zipfile
from datetime import date
from pathlib import Path

import requests

URL = "https://www1.finanze.gov.it/finanze2/dipartimentopolitichefiscali/fiscalitalocale/nuova_addcomirpef/download/download.php?anno={anno}"
DATI = Path("dati") / "addizionale_irpef"
STATO = Path("dati") / "stato_addizionale_irpef.json"
VERSIONE = 2
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}


def scarica(anno: int) -> bytes | None:
    for i in range(4):
        try:
            r = requests.get(URL.format(anno=anno), headers=H, timeout=180)
            if r.status_code == 200 and len(r.content) > 2000:
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException as e:
            print(f"  {anno}: {e}")
        time.sleep(10 * (i + 1))
    return None


def testo(b: bytes) -> str:
    if b[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(b))
        nome = next(n for n in z.namelist() if n.lower().endswith((".csv", ".txt")))
        b = z.read(nome)
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_")


def num(v: str) -> str:
    v = (v or "").strip().replace("%", "")
    if re.fullmatch(r"-?[\d.]*,\d+", v):
        v = v.replace(".", "").replace(",", ".")
    return v


def main() -> int:
    DATI.mkdir(parents=True, exist_ok=True)
    stato = json.loads(STATO.read_text()) if STATO.exists() else {}
    if stato.get("versione") != VERSIONE:  # cambiato il formato di uscita: rielabora tutto
        stato = {"versione": VERSIONE}
    ultimo = date.today().year + 1
    sintesi_cambiata = False
    for anno in range(2001, ultimo + 1):
        out = DATI / f"addizionale_irpef_{anno}.csv"
        if out.exists() and anno < date.today().year - 1 and str(anno) in stato:
            continue
        b = scarica(anno)
        if b is None:
            print(f"{anno}: non disponibile")
            continue
        imp = hashlib.sha256(b).hexdigest()
        if out.exists() and stato.get(str(anno), {}).get("sha256") == imp:
            print(f"{anno}: invariato")
            continue
        t = testo(b)
        sep = ";" if t.count(";") > t.count(",") else ","
        righe = [r for r in csv.reader(io.StringIO(t), delimiter=sep) if any(c.strip() for c in r)]
        i_h = next(i for i, r in enumerate(righe) if any("codice" in c.lower() and "catast" in c.lower() for c in r) or (r and norm(r[0]) in ("codice_catastale", "cod_catastale")))
        head = [norm(h) for h in righe[i_h]]
        corpo = [[c.strip() for c in r] + [""] * (len(head) - len(r)) for r in righe[i_h + 1:]]
        corpo = [r[:len(head)] for r in corpo if re.fullmatch(r"[A-Z]\d{3}", r[0])]
        for j, h in enumerate(head):  # aliquote con la virgola (",8") -> punto decimale (0.8)
            if re.fullmatch(r"aliquota(_\d+)?", h):
                for r in corpo:
                    x = num(r[j])
                    r[j] = f"{float(x):g}" if re.fullmatch(r"-?\d*\.?\d+", x) else r[j]
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(corpo)
        stato[str(anno)] = {"sha256": imp, "comuni": len(corpo), "colonne": head, "aggiornato": str(date.today())}
        sintesi_cambiata = True
        print(f"{anno}: {len(corpo)} comuni, {len(head)} colonne")
    if sintesi_cambiata or not (DATI / "aliquote_sintesi.csv").exists():
        sintesi()
    STATO.write_text(json.dumps(stato, indent=1, ensure_ascii=False))
    return 0


def sintesi() -> None:
    """Una riga per comune e anno: aliquota unica o minima/massima tra gli scaglioni, soglia di esenzione."""
    righe = []
    for p in sorted(DATI.glob("addizionale_irpef_*.csv")):
        anno = p.stem.rsplit("_", 1)[1]
        with p.open(encoding="utf-8") as f:
            rd = csv.DictReader(f)
            for r in rd:
                aliq = []
                for k in [k for k in r if k and re.fullmatch(r"aliquota(_\d+)?", k)]:
                    fascia = (r.get(k.replace("aliquota", "fascia")) or "").lower()
                    if "esenzione" in fascia or "esent" in fascia:
                        continue  # riga che descrive la soglia di esenzione, non un'aliquota
                    try:
                        aliq.append(float(num(r[k])))
                    except ValueError:
                        pass
                esenz = num(r.get("importo_esente", ""))
                cod = r.get("codice_catastale") or next(iter(r.values()))
                righe.append([anno, cod, r.get("comune", ""), r.get("pr", r.get("provincia", "")),
                              f"{min(aliq):g}" if aliq else "", f"{max(aliq):g}" if aliq else "",
                              "si" if len(set(aliq)) > 1 else "no", esenz])
    with (DATI / "aliquote_sintesi.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["anno", "codice_catastale", "comune", "provincia", "aliquota_min", "aliquota_max",
                    "progressiva", "soglia_esenzione"])
        w.writerows(righe)
    print(f"sintesi: {len(righe)} righe")


if __name__ == "__main__":
    sys.exit(main())
