#!/bin/bash
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
q() { curl -s -m 300 -G "https://dati.beniculturali.it/sparql" --data-urlencode "query=$1" -H "Accept: text/csv"; echo; }
echo "===== MiC"
q 'SELECT ?p ?o WHERE { <http://dati.beniculturali.it/mibact/luoghi/resource/Address/Indirizzo_della_sede_di_Archivio_di_Stato_di_Firenze_-_Fondo_Coppede_7275> ?p ?o }'
q 'SELECT ?p (COUNT(*) AS ?n) WHERE { GRAPH <http://dati.beniculturali.it/mibact/luoghi> { ?s <http://dati.beniculturali.it/cis/siteAddress> ?a . ?a ?p ?o } } GROUP BY ?p ORDER BY DESC(?n)'
q 'SELECT ?p (COUNT(*) AS ?n) WHERE { GRAPH <http://dati.beniculturali.it/mibact/luoghi> { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; ?p ?o } } GROUP BY ?p ORDER BY DESC(?n)'
q 'SELECT ?p ?o WHERE { GRAPH <http://dati.beniculturali.it/mibact/luoghi> { <http://dati.beniculturali.it/mibact/luoghi/resource/CulturalInstituteOrSite/7275> <https://w3id.org/italia/onto/SM/hasOnlineContactPoint> ?c . ?c ?p ?o } }'
q 'SELECT ?s ?p ?o WHERE { GRAPH <http://dati.beniculturali.it/mibact/luoghi> { { SELECT ?s WHERE { ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ; <http://purl.org/dc/elements/1.1/type> "Area Archeologica" } LIMIT 1 } ?s ?p ?o FILTER(?p != <https://w3id.org/italia/onto/l0/description>) } }'
echo "===== finanzalocale"
for u in "https://finanzalocale.interno.gov.it/banchedati.html" "https://finanzalocale.interno.gov.it/apps/floc.php/in/cod/4" "https://finanzalocale.interno.gov.it/apps/floc.php/in/cod/20"; do echo "-- $u"; curl -sL -m 60 -A "$UA" "$u" -o f.html -w "%{http_code} %{size_download}\n"; grep -oE 'href="[^"]*"' f.html | grep -viE '\.(css|js|png|ico)' | sort -u | head -60; sed 's/<[^>]*>/ /g' f.html | tr -s ' \n' ' ' | head -c 1500; echo; done
echo "===== BDAP catalog"
for u in "https://bdap-opendata.rgs.mef.gov.it/catalog/MUT_SPE_DEB_MTDEB" "https://bdap-opendata.rgs.mef.gov.it/api/3/action/package_search?q=debito" "https://openbdap.rgs.mef.gov.it/it/Home/AnagrafeEnti"; do echo "-- $u"; curl -sL -m 60 -A "$UA" "$u" | sed 's/<[^>]*>/ /g' | tr -s ' \n' ' ' | grep -o 'manutenzione.\{0,200\}\|Debit.\{0,300\}' | head -5; done
echo "===== ISTAT codelist"
curl -s -m 300 "https://esploradati.istat.it/SDMXWS/rest/codelist/IT1/CL_FORZE_LAV" -o cl.xml; python3 - <<'P'
import re
t=open('cl.xml',encoding='utf-8').read()
for m in re.finditer(r'<structure:Code id="([^"]+)"(.*?)</structure:Code>',t,re.S):
    print(m.group(1), re.findall(r'<common:Name xml:lang="it">([^<]+)',m.group(2)))
P
sleep 15; curl -s -m 300 "https://esploradati.istat.it/SDMXWS/rest/codelist/IT1/CL_TIPO_DATO_CENS_POP" | python3 -c "
import re,sys
t=sys.stdin.read()
for m in re.finditer(r'<structure:Code id=\"([^\"]+)\"(.*?)</structure:Code>',t,re.S):
    if 'RESPOP' in m.group(1): print(m.group(1), re.findall(r'<common:Name xml:lang=\"it\">([^<]+)',m.group(2)))
"
echo "===== GU 2004"
for u in "https://www.gazzettaufficiale.it/eli/id/2004/02/18/04A01548/sg" "https://www.gazzettaufficiale.it/atto/serie_generale/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta=2004-02-18&atto.codiceRedazionale=04A01548"; do curl -sL -m 60 -A "$UA" "$u" | sed 's/<[^>]*>/ /g' | tr -s ' \n' ' ' | head -c 600; echo; done
