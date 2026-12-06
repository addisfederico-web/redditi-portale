# redditi-portale-immobiliare

Redditi e principali variabili IRPEF per comune (dal 2000) e per CAP nelle città divise in più CAP, dal MEF - Dipartimento delle Finanze.

## File

| File | Contenuto |
|---|---|
| `dati/comuni/redditi_comuni_ANNO.csv` | Un file per anno d'imposta, tutte le colonne del MEF (contribuenti, redditi per tipo, fasce di reddito complessivo, imposta netta...) |
| `dati/cap/redditi_cap_ANNO.csv` | Stesse variabili per CAP (anni pubblicati dal MEF) |
| `dati/stato.json` | Impronta, righe e data di download di ogni file |

Colonne aggiunte: `reddito_imponibile_medio` (ammontare / frequenza), `reddito_complessivo_medio`, `reddito_imponibile_per_contribuente`. Il codice Istat del comune è sempre a 6 cifre.

## Aggiornamento

Ogni mese il giorno 7: scarica gli anni d'imposta nuovi e ricontrolla gli ultimi due (il MEF a volte ripubblica i file corretti). Fonte: MEF - Dipartimento delle Finanze, licenza CC-BY 4.0.

## Addizionale comunale IRPEF

| File | Contenuto |
|---|---|
| `dati/addizionale_irpef/addizionale_irpef_<anno>.csv` | Per ogni comune (codice catastale): delibera, sistema di imposizione (aliquota unica o per scaglioni), aliquote, soglia ed eventuali esenzioni. Dal 2001 all'anno successivo a quello in corso |
| `dati/addizionale_irpef/aliquote_sintesi.csv` | Una riga per comune e anno: aliquota minima e massima, progressiva sì/no, soglia di esenzione |

Fonte: MEF - Dipartimento delle Finanze. Aggiornamento settimanale (workflow `addizionale_irpef.yml`): gli ultimi anni vengono ricontrollati a ogni esecuzione.

## Entrate e spese dei comuni (SIOPE)

Bilancio di cassa di ogni comune: quanto incassa (tributi, trasferimenti, entrate extratributarie) e quanto spende (spese correnti, investimenti in conto capitale, rimborso dei prestiti). Utile per valutare la solidità finanziaria del comune e quanto investe sul territorio.

| File | Contenuto |
|---|---|
| `dati/siope/sintesi_comuni.csv` | Una riga per comune e anno: totali per titolo di entrata e di uscita (euro), mesi disponibili |
| `dati/siope/entrate_<anno>.csv.gz`, `uscite_<anno>.csv.gz` | Dettaglio per codice gestionale (euro, somma dei mesi) dal 2017 |
| `dati/siope/codici_gestionali.csv` | Descrizione dei codici gestionali |
| `dati/siope/enti_comuni.csv` | Corrispondenza ente SIOPE - comune (codice Istat, codice fiscale) |

Fonte: MEF - Ragioneria Generale dello Stato, banca dati SIOPE (Banca d'Italia), CC BY 4.0. Aggiornamento settimanale (workflow `siope.yml`); l'anno in corso e il precedente vengono ricontrollati.
