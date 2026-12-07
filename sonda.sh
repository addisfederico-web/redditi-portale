#!/bin/bash
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
pip install -q openpyxl requests >/dev/null 2>&1
echo "===== BDAP"
curl -sL -m 60 -A "$UA" "https://openbdap.rgs.mef.gov.it/it/FET/Analizza" -o fet.html
grep -oE '(href|data-url|url)="[^"]*"' fet.html | grep -vE '\.(css|js|png|svg|ico)' | sort -u | head -150
python3 - <<'P'
import re
t=open('fet.html',encoding='utf-8',errors='ignore').read()
t=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
s=re.sub(r'<[^>]+>',' ',t); s=re.sub(r'\s+',' ',s)
i=s.find('Lavora sui dati'); print(s[i-200:i+3000])
P
curl -sL -m 60 -A "$UA" "https://bdap-opendata.rgs.mef.gov.it/catalog/MUT_SPE_DEB_MTDEB" | sed 's/<[^>]*>/ /g' | tr -s ' \n' | head -c 1500; echo
curl -sI -m 60 -A "$UA" "https://openbdap.rgs.mef.gov.it/Data/FET/Enti%20Locali%20-%20Gestione%20del%20Conto%20del%20Patrimonio%20-%20Attivita%20e%20Passivita.zip" | head -8
echo "===== ISTAT censimento condizione professionale"
sleep 15; curl -s -m 300 -H "Accept: application/vnd.sdmx.data+csv;version=1.0.0" "https://esploradati.istat.it/SDMXWS/rest/data/DF_DCSS_ISTR_LAV_PEN_2_TV_3/A.090047.........?" | head -40
sleep 15; curl -s -m 300 "https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/DF_DCSS_ISTR_LAV_PEN_2_TV_3/latest?references=all" -o st.xml; python3 - <<'P'
import re
t=open('st.xml',encoding='utf-8').read()
print(re.findall(r'<structure:Dimension [^>]*id="([^"]+)"',t))
for cl in re.finditer(r'<structure:Codelist [^>]*id="([^"]+)"[^>]*>(.*?)</structure:Codelist>',t,re.S):
    codes=re.findall(r'<structure:Code id="([^"]+)"[^>]*>\s*<common:Name xml:lang="it">([^<]+)',cl.group(2))
    if len(codes)<60: print(cl.group(1),codes)
    else: print(cl.group(1),len(codes),'codici')
P
for f in DF_DIPS_SIR_IND_TERR_DRT_OCC_RBI_SLL_1 DF_DIPS_SIR_IND_TERR_DRT_SLL_1; do sleep 15; echo "-- $f"; curl -s -m 300 -H "Accept: application/vnd.sdmx.data+csv;version=1.0.0" "https://esploradati.istat.it/SDMXWS/rest/data/$f" | head -5; done
echo "===== SLL xlsx"
curl -sL -m 120 -A "$UA" "https://www.istat.it/wp-content/uploads/2024/07/SLL-Stime-occupati-e-disoccupati-2006-2023.xlsx" -o sll.xlsx; python3 - <<'P'
import openpyxl
wb=openpyxl.load_workbook('sll.xlsx',read_only=True)
for ws in wb.worksheets:
    print('##',ws.title,ws.max_row,ws.max_column)
    for i,r in enumerate(ws.iter_rows(values_only=True)):
        if i<9: print(r[:16])
P
curl -sL -m 60 -A "$UA" "https://www.istat.it/tavole-di-dati/occupati-residenti-e-persone-in-cerca-di-occupazione-nei-sll/" | grep -oE 'href="[^"]*\.(xlsx|zip|pdf)"' | sort -u
echo "===== MiC"
q() { curl -s -m 180 -G "https://dati.beniculturali.it/sparql" --data-urlencode "query=$1" -H "Accept: text/csv"; echo; }
q 'SELECT ?t (COUNT(*) AS ?n) WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; <http://purl.org/dc/elements/1.1/type> ?t } GROUP BY ?t ORDER BY DESC(?n)'
q 'SELECT ?d (COUNT(*) AS ?n) WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; <http://dati.beniculturali.it/cis/hasDiscipline> ?d } GROUP BY ?d ORDER BY DESC(?n) LIMIT 40'
q 'SELECT ?g (COUNT(DISTINCT ?s) AS ?n) WHERE { GRAPH ?g { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> } } GROUP BY ?g'
q 'SELECT ?x ?p ?o WHERE { <http://dati.beniculturali.it/mibact/luoghi/resource/CulturalInstituteOrSite/7275> <http://dati.beniculturali.it/cis/hasSite> ?x . { ?x ?p ?o } UNION { ?x ?q ?y . ?y ?p ?o . BIND(?y AS ?x2) } } LIMIT 80'
q 'SELECT ?s ?p ?o WHERE { { SELECT ?s WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; <http://purl.org/dc/elements/1.1/type> "Museo, galleria e/o raccolta" } LIMIT 1 } ?s ?p ?o }' | head -40
q 'SELECT ?a ?p ?o WHERE { { SELECT ?a WHERE { ?a a <https://w3id.org/italia/onto/CLV/Address> } LIMIT 2 } ?a ?p ?o }'
echo "===== CIPE testo completo"
curl -sL -m 60 -A "$UA" "https://regione.lazio.it/sites/default/files/documentazione/CAS_DGR_87_13_11_2003_CIPE.pdf" -o cipe.pdf
sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1; pdftotext -layout cipe.pdf cipe.txt; grep -v '^\s*$' cipe.txt
