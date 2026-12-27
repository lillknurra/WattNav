# WattNav-dashboard (v0.3.4, experimentell)

WattNav 0.3.4 paketerar en Home Assistant Custom Dashboard Strategy i själva
integrationen. Den använder HA:s Community dashboards-dialog för att skapa en
dashboard och dess vanliga namn-, URL-, ikon-, sidomeny- och admininställningar.
Ingen `.storage`-fil eller `configuration.yaml` skrivs av WattNav. Kräver HA
2026.11.0 eller senare. Inga externa kort eller manuellt installerade resurser
krävs.

## Skapa dashboarden

1. Installera eller uppdatera WattNav och starta om Home Assistant. Aktivera
   minst en WattNav-konfigurationspost. Integrationen registrerar sin paketerade
   strategi via Home Assistants statiska HTTP-resurs och frontendregistrering.
2. Öppna **Settings → Dashboards → Add dashboard → New dashboard from a
   strategy** (ordalydelsen kan variera något mellan HA-versioner).
3. Välj **WattNav** under **Community dashboards**. HA:s egen dialog föreslår
   namnet **WattNav** och ikonen `mdi:ev-station`; välj URL, synlighet i
   sidomenyn och om den bara ska visas för administratörer i samma dialog.
   Dessa inställningar tillhör HA:s dashboard och användarbehörigheter.
4. Skapa dashboarden. WattNav läser endast de nödvändiga entity-registry-ID:na
   via en autentiserad Home Assistant WebSocket. Den mappar mot integrationens
   stabila unique_id och konfigurationspost, aldrig visningsnamn eller gissade
   entity_id. Användarens dashboarddata skapas av HA:s strategi-UI.

## Innehåll och uppdatering

Strategin använder WattNavs gemensamma Python-generator, även använd av det
bibehållna CLI-verktyget. HA kör strategin när dashboarden laddas och när
entity-registret ändras; därför uppdateras mappningen när WattNav-entiteter
tillkommer eller tas bort utan en manuell entity-map. Tillståndsändringar i sig
regenererar inte layouten. Efter en WattNav-uppdatering ladda HA-frontendens
resurs om genom att uppdatera sidan omedelbart efter omstart.

Den genererar inbyggda HA-kort: en kompakt gemensam
energiöversikt, laddboxsektioner (högst tre kolumner på bred skärm), en
simulerad plan, kvartstabell, fordonsprofiler och diagnostik. SOC visas kompakt
med kvalitetsinformation; status, manuell tilldelning och fysisk anslutning är
åtskilda. Lastvaktens tillgängliga värden visas som observationer, aldrig som
ny laddkapacitet. Saknade värden fabriceras inte som noll.

När WattNav får nya konfigurerade enheter regenererar HA dashboarden efter att
entity-registret ändras och vid nästa dashboardladdning. Om användaren tar över
dashboarden för manuell redigering sparar HA vanliga kort i dashboarden; den
är då inte längre dynamiskt genererad från strategin och ändras inte vid
WattNav-uppdatering. Granska dashboarden och gör ändringar själv efter
uppdatering eller enhetsändring.

## Kompatibilitet, behörighet och livscykel

Den paketerade JavaScript-resursen serveras från WattNav-integrationen med
HA:s dokumenterade statiska HTTP-resurs och registreras som extra frontend-JS
så länge minst en WattNav-post är laddad. Flera poster använder samma resurs;
den tas bort från frontendregistreringen när den sista posten laddas ur.
Integrationen raderar inte dashboarden vid omladdning, omstart eller
avinstallation. Om strategin inte längre finns efter avinstallation kan en
redan skapad dashboard finnas kvar i HA, men strategin kan inte generera om den
förrän WattNav installeras igen.

Dashboardskapande och redigering följer HA:s ordinarie behörighetsmodell.
Sidomenydöljning är inte åtkomstkontroll. Admin-only-inställningen begränsar
visningen enligt HA:s dashboardfunktion, men ger inte WattNav möjlighet att
kringgå användarbehörigheter. WebSocket-kommandot är HA-autentiserat och
returnerar endast mappningsdata för WattNav-entiteter.

## Befintlig dashboard från v0.3.3

v0.3.4 upptäcker, ändrar eller skriver inte över tidigare YAML-/manuellt
importerade dashboards. De behandlas som användarägda. Skapa en ny dashboard
med en ledig URL om den gamla finns kvar. Ta inte bort eller redigera den gamla
om du vill behålla dess innehåll. WattNav raderar aldrig andra dashboards och
ändrar inte deras namn, URL, ikon, ordning eller sidomenyinställningar.

## Felsökning och återställning

- Om WattNav inte visas bland Community dashboards: kontrollera att minst en
  WattNav-post är laddad, starta om HA och gör en hård omladdning av webbläsaren.
- Om en laddbox saknar nödvändiga registerentiteter visas den inte som en
  användbar kontrollsektion; kontrollera att dess WattNav-post och entiteter är
  aktiva. Namnändrade entity_id hanteras via unique_id i registret.
- Om planeringspost eller Lastvakt saknas utelämnas motsvarande mappning och
  värden. Strategin visar inte falska nollor.
- För återställning, ta bort den skapade dashboarden själv från HA:s
  dashboardinställningar. WattNav avinstalleras inte automatiskt någon
  användardashboard. En dashboard som tagits över manuellt återställs via HA:s
  egen dashboardeditor eller en HA-backup.

## CLI-verktyg

Det äldre verktyget finns kvar för offline-/utvecklingsbruk och använder samma
paketerade generator; det är inte nödvändigt för normal installation:

```sh
python3 tools/render_dashboard.py --config /private/local/wattnav-dashboard-map.json --output /private/local/wattnav-dashboard.json
```

Entity-map ska endast innehålla syntetiska ID:n i repo. Lokala mappar och
genererad data med privata entity_id:n får inte checkas in eller delas.

## Verifieringsstatus

Generator- och registryadaptertester använder syntetiska data/mocks. De bevisar
inte faktisk HA-installation, frontendrendering, mobilresponsivitet, tema eller
HA-behörighetsruntime. Isolerad HA-testmiljö och visuell verifiering ska
redovisas separat; de får inte härledas från gröna enhetstester.
