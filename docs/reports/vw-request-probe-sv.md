# Undersökning av att skapa en VW EU Data Act-dataförfrågan

## Verifierade fynd 2026-12-25

Följande GET-anrop stöds av referensimplementationen:

| Metod | URL-sökväg | Funktion |
|---|---|---|
| GET | /proxy_api/consent/me/vehicles | Fordonslista |
| GET | /proxy_api/euda-apim/datarequest/vehicles/{vin}/metadata/partial | Läser befintlig förfrågnings metadata/Identifier |
| GET | /proxy_api/euda-apim/datadelivery/vehicles/{vin}/{identifier}/list | Listar ZIP |
| GET | /proxy_api/euda-apim/datadelivery/vehicles/{vin}/{identifier}/download | Hämtar ZIP |

Referenskod: https://github.com/TommiG1/HA_VAG-EU-Data-Act
VW-portalen: https://eu-data-act.vwgroup-datahub.com/

Inget verifierat POST/PUT/PATCH-anrop för att skapa en kontinuerlig
förfrågan hittades i den undersökta koden eller dokumentationen.
Vi gissar inte endpoint, JSON-payload, samtycke, CSRF-token eller andra krav.
VW säger även att bara en anpassad förfrågan kan vara aktiv samtidigt.
Inget befintligt avtal eller aktiv förfrågan ska ersättas automatiskt.

## Första liveprov

1. Starta WattNav i HA, logga in och välj bilen.
2. När installationssteget visar portalvägen öppnar du den i Safari.
3. Logga in i VW-portalen först, före inspelningen. Öppna Webbinspektören
   (Safari → Inställningar → Avancerat → Visa funktioner för webbutvecklare;
   sedan Utvecklare → Visa webbinspektör → Nätverk).
4. Rensa nätverkslistan efter att du loggat in. När du själv vill skapa
   förfrågan, välj bil, All Data, kontinuerlig leverans, 15 minuter.
   Om en förfrågan finns, kontrollera den och ersätt den inte för testets skull.
5. Exportera nätverksloggen lokalt som HAR. Safari kan skilja sig mellan
   versioner; nätverkspanelen har normalt en exportfunktion.
6. Kör den medföljande analysen lokalt på Mac. Exempel, med aktuella sökvägar:

   ```bash
   python3 tools/vw_request_probe.py ~/Downloads/vw-request.har ~/Downloads/vw_request_probe.json
   ```

   Kör från den uppackade ZIP-mappen eller ange full sökväg till scriptet.
7. Öppna JSON-rapporten och kontrollera att den inte innehåller personliga
   uppgifter. Ladda endast upp den rapporten. **Ladda aldrig upp HAR-filen**;
   en HAR innehåller ofta aktiva sessioner trots att inspelningen börjat
   efter inloggning. Rapporten innehåller metod, redigerad route, HTTP-status
   samt begränsad JSON-form. Okända fältnamn/värden redigeras av försiktighet.
8. Slutför HA-konfigurationen och kontrollera att metadata och datapaket
   börjar dyka upp. Dela gärna maskerad skärmbild av data request status
   och battery data quality.

Nästa versionsgrind: med strukturell evidens identifiera skapandeanropet,
kontrollera vilka legitima behörigheter/samtycken som krävs, verifiera att
automatisering är tillåten, utforma uttrycklig användarbekräftelse och
idempotenskontroll. Förfrågan får aldrig skapas, raderas eller förnyas
i bakgrunden utan användarens val.
