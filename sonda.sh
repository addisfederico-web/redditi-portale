#!/bin/bash
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
echo "===== ISTAT dataflow"
curl -s -m 300 -A "$UA" "https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/all/latest" -o df.xml; ls -la df.xml
python3 - <<'P'
import re
t=open('df.xml',encoding='utf-8',errors='ignore').read()
for m in re.finditer(r'<structure:Dataflow [^>]*id="([^"]+)"[^>]*>(.*?)</structure:Dataflow>',t,re.S):
    n=re.findall(r'<common:Name xml:lang="it">([^<]+)',m.group(2)); n=n[0] if n else ''
    if re.search(r'disoccup|forze di lavoro|condizione professionale|sistem[ai] local|occupat|in cerca',n,re.I):
        print(m.group(1),'|',n)
P
echo "===== ISTAT pagine SLL"
for u in "https://www.istat.it/it/archivio/276024" "https://www.istat.it/tag/sistemi-locali-del-lavoro/" "https://www.istat.it/?s=sistemi+locali+del+lavoro+occupati+residenti"; do echo "-- $u"; curl -sL -m 60 -A "$UA" "$u" | grep -oE 'href="[^"]*(\.xlsx|\.zip|\.xls|tavole-di-dati/[^"]*)"' | sort -u | head -30; done
echo "===== MiC SPARQL"
Q='PREFIX cis: <http://dati.beniculturali.it/cis/> SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a cis:CulturalInstituteOrSite }'
curl -s -m 120 -G "https://dati.beniculturali.it/sparql" --data-urlencode "query=$Q" -H "Accept: text/csv"; echo
Q='SELECT ?p (COUNT(*) AS ?n) WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; ?p ?o } GROUP BY ?p ORDER BY DESC(?n) LIMIT 40'
curl -s -m 120 -G "https://dati.beniculturali.it/sparql" --data-urlencode "query=$Q" -H "Accept: text/csv"; echo
Q='SELECT ?s ?p ?o WHERE { { SELECT ?s WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> } LIMIT 2 } ?s ?p ?o }'
curl -s -m 120 -G "https://dati.beniculturali.it/sparql" --data-urlencode "query=$Q" -H "Accept: text/csv" | head -60; echo
echo "-- opendata REST"
curl -s -m 60 -A "$UA" "https://opendata.beniculturali.it/searchPlace?modulo=luoghi&regione=sardegna&comune=olbia" | head -c 1500; echo
echo "===== CIPE 87/2003"
curl -sL -m 60 -A "$UA" "https://regione.lazio.it/sites/default/files/documentazione/CAS_DGR_87_13_11_2003_CIPE.pdf" -o cipe.pdf; ls -la cipe.pdf; file cipe.pdf
sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1; pdftotext -layout cipe.pdf cipe.txt; wc -l cipe.txt; sed -n '1,25p;200,240p' cipe.txt; tail -40 cipe.txt
echo "===== BDAP"
for u in "https://bdap-opendata.rgs.mef.gov.it/" "https://bdap-opendata.rgs.mef.gov.it/catalog/" "https://openbdap.rgs.mef.gov.it/it/FET/Analizza" "https://openbdap.rgs.mef.gov.it/it/Debito/Analizza" "https://openbdap.rgs.mef.gov.it/it/FET/Esplora"; do echo "-- $u"; curl -sL -m 60 -A "$UA" "$u" -o p.html -w "%{http_code} %{size_download}\n"; grep -oE 'href="[^"]*"' p.html | grep -iE 'zip|csv|data/|opendata|catalog|debit|mutu|rendic|patrim|indicat' | sort -u | head -40; done
