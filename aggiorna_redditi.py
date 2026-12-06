"""Redditi IRPEF per comune e per CAP (MEF - Dipartimento delle Finanze).

Scarica dal portale "Analisi statistiche" del MEF:
  - redditi e principali variabili IRPEF su base comunale (dal 2000)
  - redditi e principali variabili IRPEF su base subcomunale, cioè per CAP
    (solo alcuni anni, nelle città divise in più CAP)

Gli anni disponibili si leggono dalla pagina open data del MEF. Si scaricano solo
gli anni che mancano; gli ultimi due anni d'imposta vengono ricontrollati a ogni
giro perché il MEF a volte ripubblica i file corretti (si confronta l'impronta SHA-256).

Uscita (UTF-8, separatore virgola, colonne originali del MEF + colonne calcolate):
  dati/comuni/redditi_comuni_ANNO.csv
  dati/cap/redditi_cap_ANNO.csv
  dati/stato.json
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
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://www1.finanze.gov.it/finanze3/analisi_stat/"
INDICE = BASE + "index.php?search_class%5B0%5D=cCOMUNE&opendata=yes"
FILE_URL = BASE + "v_4_0_0/contenuti/{nome}"
TIPI = {
    "comuni": "Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_{anno}.zip",
    "cap": "Redditi_e_principali_variabili_IRPEF_su_base_subcomunale_CSV_{anno}.zip",
}
DATI = Path("dati")
STATO = DATI / "stato.json"
ANNI_DA_RICONTROLLARE = 2

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0",
                  "Referer": INDICE})


def get(url: str, tentativi: int = 4) -> requests.Response:
    for n in range(tentativi):
        try:
            r = S.get(url, timeout=180)
            if r.status_code == 200:
                return r
            print(f"  HTTP {r.status_code} {url}")
        except requests.RequestException as e:
            print(f"  errore {e} ({n + 1}/{tentativi})")
        time.sleep(5 * (n + 1))
    raise RuntimeError(f"download fallito: {url}")


def anni_disponibili(html: str) -> dict[str, list[int]]:
    out = {}
    for tipo, schema in TIPI.items():
        rx = re.escape(schema).replace(re.escape("{anno}"), r"(\d{4})")
        out[tipo] = sorted({int(a) for a in re.findall(rx, html)})
    return out


def decodifica(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def numero(v: str):
    v = (v or "").strip()
    if not v:
        return None
    try:
        return float(v.replace(",", "."))
    except ValueError:
        return None


def colonna(header: list[str], *alternative: str):
    low = [h.strip().lower() for h in header]
    for a in alternative:
        if a.lower() in low:
            return low.index(a.lower())
    return None


def elabora(zip_bytes: bytes, tipo: str, anno: int) -> list[list[str]]:
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    nomi = [n for n in z.namelist() if n.lower().endswith(".csv")]
    if not nomi:
        raise RuntimeError(f"{tipo} {anno}: nessun CSV nello ZIP")
    testo = decodifica(z.read(nomi[0]))
    righe = list(csv.reader(io.StringIO(testo), delimiter=";"))
    header = [h.strip() for h in righe[0]]
    # ultima colonna vuota dovuta al ';' finale
    while header and header[-1] == "":
        header.pop()
    n = len(header)
    i_istat = colonna(header, "Codice Istat Comune", "Codice Istat")
    i_contr = colonna(header, "Numero contribuenti")
    i_imp_f = colonna(header, "Reddito imponibile - Frequenza")
    i_imp_a = colonna(header, "Reddito imponibile - Ammontare in euro", "Reddito imponibile - Ammontare")
    i_com_f = colonna(header, "Reddito complessivo - Frequenza")
    i_com_a = colonna(header, "Reddito complessivo - Ammontare in euro", "Reddito complessivo - Ammontare")
    extra = ["reddito_imponibile_medio", "reddito_complessivo_medio", "reddito_imponibile_per_contribuente"]
    out = [header + extra]
    for r in righe[1:]:
        if not any(c.strip() for c in r):
            continue
        r = [c.strip() for c in r[:n]] + [""] * max(0, n - len(r))
        if i_istat is not None and r[i_istat].isdigit():
            r[i_istat] = r[i_istat].zfill(6)

        def media(a, f):
            if a is None or f is None:
                return ""
            va, vf = numero(r[a]), numero(r[f])
            return f"{va / vf:.0f}" if va is not None and vf else ""

        out.append(r + [media(i_imp_a, i_imp_f), media(i_com_a, i_com_f), media(i_imp_a, i_contr)])
    return out


def scrivi_csv(path: Path, righe: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(righe)
    tmp.replace(path)


def main() -> int:
    stato = json.loads(STATO.read_text(encoding="utf-8")) if STATO.exists() else {}
    disponibili = anni_disponibili(get(INDICE).text)
    print("anni disponibili:", {k: f"{v[0]}-{v[-1]} ({len(v)})" if v else "nessuno" for k, v in disponibili.items()})
    if not disponibili["comuni"]:
        print("ERRORE: pagina MEF senza elenco anni (cambiata?)")
        return 1
    cambiati = 0
    for tipo, anni in disponibili.items():
        recenti = set(anni[-ANNI_DA_RICONTROLLARE:])
        for anno in anni:
            chiave = f"{tipo}_{anno}"
            dest = DATI / tipo / f"redditi_{tipo}_{anno}.csv"
            if dest.exists() and chiave in stato and anno not in recenti:
                continue
            r = get(FILE_URL.format(nome=TIPI[tipo].format(anno=anno)))
            impronta = hashlib.sha256(r.content).hexdigest()
            if dest.exists() and stato.get(chiave, {}).get("sha256") == impronta:
                continue
            righe = elabora(r.content, tipo, anno)
            scrivi_csv(dest, righe)
            stato[chiave] = {"sha256": impronta, "righe": len(righe) - 1,
                             "scaricato": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
            cambiati += 1
            print(f"  {tipo} {anno}: {len(righe) - 1} righe")
            time.sleep(2)
    STATO.parent.mkdir(parents=True, exist_ok=True)
    STATO.write_text(json.dumps(dict(sorted(stato.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"file aggiornati: {cambiati}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
