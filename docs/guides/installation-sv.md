# WattNav — installation (v0.4.1, experimentell prerelease)

Den här installationsguiden beskriver den experimentella v0.4.1-versionen.
Välj den publicerade taggen 0.4.1 när den finns i Marketplace.

**Experimentell utvecklingsversion / Volkswagen, Peugeot, Easee och Lastvakt (via HA) / valfri opt-in Easee-styrning.**
Avsedd för Home Assistant 2026.11+ (målmiljö 2026.12.2). Kan läggas till som ett anpassat offentligt GitHub-repository; ännu inte listad i den officiella Marketplace-katalogen.
Ingen egen betaltjänst, app, HACS-integration, YAML-hjälpare eller API-nyckel krävs.
En användare behöver ett Volkswagen-konto med behörighet att läsa bilens data.
Volkswagens aktuella villkor och befintlig uppkoppling styr om data levereras.

## Installation via Marketplace

Öppna [WattNav i Home Assistants Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=lillknurra&repository=WattNav&category=integration).
Anslut ditt GitHub-konto i Marketplace vid behov. Lägg till som anpassat repository
av kategorin Integration. Aktivera entiteten Förhandsversion för WattNav under
Inställningar → Enheter och tjänster → Marketplace om den är inaktiverad, och
slå på reglaget. När v0.4.1 har publicerats väljer du taggen 0.4.1, inte ett
commitnummer. Om en commit redan är installerad, välj uppdatering eller
versionsväljaren för att installera taggen uttryckligen. Kontrollera att
installerad och senaste version båda visar 0.4.1.
Installera, starta om Home Assistant och lägg till **WattNav** under Inställningar → Enheter och tjänster.

## Efter uppdatering

Om dashboarden fortfarande visar gammal text eller funktion efter en WattNav-
uppdatering, gör först en hård omladdning av Home Assistant-sidan så att
webbläsaren hämtar frontendfilerna på nytt. I Windows: prova **Ctrl+F5** eller
**Ctrl+Shift+R** (genvägen beror på webbläsaren). På Mac i Chrome eller Edge:
tryck **⌘+Shift+R**. I Safari: öppna **Safari → Inställningar → Avancerat**
och aktivera **Visa funktioner för webbutvecklare** om menyn Utvecklare saknas.
Välj sedan **Utvecklare → Töm cacheminnen** och ladda om sidan med **⌘+R**.

En hård omladdning hämtar om webbläsarens frontendfiler; den ändrar inte
Home Assistants konfiguration eller WattNav-data. Den ersätter inte en
omstart av HA när en uppdatering ändrar integrationens Python-/backendkod.
Starta om Home Assistant normalt om den nya integrationsversionen inte har
laddats eller om HA-loggen visar ett installations-/startfel. För enbart
gammal dashboardtext räcker det normalt med omladdningen.

## Manuell installation (reservväg)

1. Ta en vanlig Home Assistant-backup. Låt Dyness EV Protection, befintlig
   energiloggning och Easee/Solis-integrationerna vara oförändrade.
2. Packa upp ZIP-filen på din Mac. Via en Samba-anslutning
   (Finder → Anslut till server → `smb://<HA-IP>/config`) öppnar du
   Home Assistants `config`-delning.
3. Kopiera endast mappen `custom_components/wattnav` till
   `/config/custom_components/wattnav`.
   Slutresultatet ska innehålla
   `/config/custom_components/wattnav/manifest.json`.
   Rör inga andra mappar. Skriv inte över andra integrationer.
4. Kör `ha core check` i Terminal. En lyckad kontroll verifierar konfigurationen,
   men inte att den nya integrationens inloggning fungerar.
5. Starta om Home Assistant normalt, exempelvis `ha core restart` om terminalen fungerar.
6. Inställningar → Enheter och tjänster → Lägg till integration → **WattNav**.
   Första tillägget skapar automatiskt den separata enheten **WattNav EV planning**.
   Den innehåller priskälla och simulerad effektbudget; laddmål hanteras på
   dashboarden. När en Easee-laddbox lagts till visas även dess opt-in-reglage.
7. Välj **Fordon → Volkswagen** i WattNavs **Lägg till enhet**-flöde och logga in med Volkswagen ID (land `se`, språk `sv`).
   Öppna inte portalen i förväg. Om Volkswagen kräver en kontoåtgärd, granska
   samtycket eller villkoren själv i den officiella portalen och försök sedan
   igen i WattNav. Välj bilen från listan när inloggningen lyckats.
8. I steget *Kontinuerlig dataleverans* kan du öppna VW-portalen i en separat
   flik, själv välja All Data och kontinuerlig leverans var 15:e minut, och
   sedan bekräfta inställningarna. Integrationen kontrollerar att en identifierare
   finns. Portalen stöder bara en anpassad förfrågan åt gången — ändra inte
   en befintlig utan att först kontrollera den.
9. Om portalens förfrågan inte finns än, markera *Slutför även om dataleveransen
   inte är verifierad*. Integrationen väntar i läsläge och kontrollerar
   metadata igen ungefär var 15:e minut. Vid ny dataleverans kan sensorer få
   värden automatiskt. Första datapaketet kan dröja betydligt längre än 15 min.

Ingen styrning av bilen eller det elektriska systemet ingår. Om du vill avinstallera
testet, ta först bort konfigurationsposten i UI, ta sedan bort enbart
`custom_components/wattnav` och starta om HA normalt.

## Lägg till Easee och tilldela bil

1. Kontrollera att den befintliga Easee-integrationen i HA visar laddboxarna.
2. Inställningar → Enheter och tjänster → WattNav → Lägg till enhet → **Laddboxar och Lastvakt → Easee (HA)**.
3. Ange ett lokalt namn på laddboxen. Välj Easees Status och Effekt för samma
   box samt, om de finns, Sessionsenergi, Pilotläge (Pilot Mode) och Online.
   Välj inte Lastvakt/Equalizer, kretsström eller livstidsenergi.
4. Upprepa för varje laddbox. Öppna Konfigurera på respektive WattNav-post för
   laddboxen. Välj Tilldela bil och en tidigare tillagd VW/Peugeot, Gäst (okänd bil) eller ingen
   tilldelning. En känd bil kan bara tilldelas en box åt gången; rensa den gamla
   tilldelningen innan bilen flyttas.
5. Kontrollera laddboxens rapporterade status, kabelstatus, laddning, effekt
   och eventuell sessionsenergi. Bilens namn visas i tilldelningssensorns
   attribut. Tilldelningen sparas lokalt men måste kontrolleras när en bil
   ansluts; den identifierar inte bilen automatiskt.

WattNav läser HA:s cachade tillstånd var 30:e sekund och skickar inga kommandon
om inte ägaren separat aktiverar den opt-in-styrning som beskrivs i
[styrningsguiden](ev-advisory-sv.md#valfri-opt-in-startstopp-för-easee-v040).
Den läser inga nya data från Easee. Kortets **Status** visar senaste kända
begripliga status; ett gammalt värde förses inte med en åldersetikett på
standardvyn. Utan tidigare giltigt värde visas **Status okänd**. Okänd faktisk
effekt visas som **Okänd**. Observationstid och källkvalitet finns i WattNavs
**Diagnostik**-vy. Med valt Pilotläge kan en redan bekräftad simulerad
plan fortsätta så länge pilot och status visar en obruten anslutning. Online
visar boxens tillgänglighet. Vid bortfall eller motstridiga signaler gäller
[reglerna för paus och återupptagning](ev-advisory-sv.md#easee-anslutning-och-paus).
HA-observationstid och fysisk mättid är separata uppgifter.
Vid omdöpning av källentiteter: öppna Konfigurera → Ändra källentiteter.
Lastvakt och befintligt ladd-/batteriskydd behåller full kontroll.

## Lägg till Lastvakten (Easee Equalizer)

1. WattNav → Lägg till enhet → **Laddboxar och Lastvakt → Easee Equalizer / Lastvakt (HA)**.
2. Välj Lastvaktens **Importerad effekt** och **Exporterad effekt** (aktiv effekt).
3. Välj om möjligt **Ström**, **Spänning**, **Max kontinuerlig gräns** samt
   **Online** från samma Easee-enhet. Aktivera Ström och Spänning i Easee om
   de är inaktiverade. WattNav läser L1/L2/L3 ur originalsensorernas fasattribut,
   inte deras skalära maxvärde. Spänningen avser fas–neutral.
4. Välj inte mallhjälpare för faserna, reaktiv effekt, Power Balance, energiräknare
   eller Överskottsladdning. Inga reglage behövs. Om huvudladdboxen har entiteten
   Equalizer-begränsning kan den väljas separat i laddboxens konfiguration.
   Detta är en rapporterad laddboxgräns, inte ledig ström i huset.

Data blir otillgängliga när källorna saknas, är för gamla eller är offline.
Ingen beräkning av säkert strömutrymme eller styrning av Equalizer ingår.

## Lägg till energiindata

Välj en kategori i **Lägg till enhet**. Varje WattNav-post samlar relaterade
signaler från en Home Assistant-enhet; de blir inte en separat WattNav-post per
sensor.

- **Solproduktion**: välj AC-effekt i W eller kW. Negativa eller felaktigt
  enhetsmärkta värden blir otillgängliga, inte noll.
- **Batteri**: välj SOC i procent och valfritt batteri-effektvärde i W/kW.
  Detta lägger inte till eller ändrar batteristyrning.
- **Hushållslast**: välj en AC-effektsensor som uttryckligen exkluderar EV-
  laddning. Om källans betydelse är okänd, använd den inte.

De valda sensorentiteterna behöver inte tillhöra samma Home Assistant-enhet.
Även sensorer utan enhetskoppling kan väljas, så länge de är registrerade
sensorentiteter och deras enheter/värden följer resursens datakontrakt.

Källans mättid kan väljas separat om HA-sensorn rapporterar den. WattNav håller
den mättiden åtskild från HA:s observationstid. Om mättid saknas visas den som
okänd; HA:s uppdateringstid ersätter den inte. Mappningen tillför värden men
ändrar ännu inte EV-planens tilldelning eller faktiska laddning. Sol-, batteri-
och hushållssensorer förblir endast lästa.

## Ändra källentiteter

Öppna Konfigurera på WattNav-posten för Peugeot, Lastvakt eller laddbox. På
laddboxen väljer du Ändra källentiteter (Tilldela bil är ett separat menyval).
Välj om eller lägg till en entitet från samma ursprungliga enhet. Rensa
valfria fält om de inte ska användas. Befintliga identifierare, fordonstilldelning
och användarinaktiverade entiteter bevaras; posten laddas om automatiskt.
Om dialogen visar tekniska fältnamn efter uppdatering, följ instruktionen
[Efter uppdatering](#efter-uppdatering) ovan. Om problemet kvarstår, rapportera
skärmbild och HA-version.

## Sensorer

Entitets-ID genereras av HA baserat på bilens namn. Sök på enheten WattNav i HA; inte på förväntade hårdkodade ID:n.

| Sensor | Innehåll |
|---|---|
| Battery level | SOC 0–100 %, aldrig laddstart-SOC som aktuell SOC |
| Electric range | km, endast när ett konkret fält kan paras med en känd enhet |
| Cable connected | Ansluten/inte ansluten om data finns och kan tolkas |
| Charging | VW:s rapporterade laddstatus; felstatus = laddar inte, ingen slutsats om kabel |
| Vehicle charge limit | Bilens inställda laddgräns (%) |
| Remaining charging time | Återstående laddtid enligt bilen (min) |
| Vehicle charging power | Rapporterad HV-batterieffekt (kW), inte laddboxens AC-effekt |
| Vehicle charged energy | Rapporterad laddenergi (kWh), inte livstidsräknare |
| Charge type / AC charge current setting | AC/DC/off respektive reduced/maximum |
| Charge mode / Charging scenario / Charging error code | Diagnostiska uppgifter |
| Data request status | request_not_detected, waiting_for_data, data_received, no_supported_fields eller consent_required |
| Data request detected | Identifierare hittad. Inte bevis för 15-minutersintervall eller giltighet. |
| Battery data quality | fresh, estimated_timestamp, unknown_timestamp, stale, invalid_timestamp, ambiguous, missing |
| Battery data timestamp | Tid för mätvärdet, om känd. Kan vara ungefärlig rapporttid. |
| Battery data confirmed fresh | True endast med egen mätvärdestidsstämpel, entydig SOC, högst 45 min gammal och data_received. |
| Last portal check | Senaste lyckade kontroll |
| Latest dataset timestamp | Tid för ZIP i portalens listning, inte bilens mättid |

Telemetrisensorer skapas först när bilen levererar ett tolkningsbart värde.
Kabel och räckvidd kan därför saknas i enhetsvyn. Upptäckta sensorer behåller
sina ID:n över uppdateringar och blir otillgängliga vid senare dataluckor.
Entiteter som användaren själv inaktiverat förblir inaktiverade.
Enheternas tillstånd kan vara okända eller otillgängliga (ingen uppskattning till noll).
En preliminär 45-minutersgräns används för datakvalitet, inte som en laddregel.
Datakvalitet beräknas vid coordinator-uppdateringar; en framtida optimerare måste
alltid kontrollera faktiska tidsstämplar när ett beslut tas. SOC kan sakna egen
tidsstämpel: en entydig rapporttid visas som estimated_timestamp. Flera olika
rapporter utan säker koppling till fältet ger unknown_timestamp. Filens
leveranstid är aldrig en egen mättid. Senast kända SOC får visas, men inte som
bekräftat färsk om den saknas i senaste leveransen. Om mätvärdet är gammalt får det inte betraktas som aktuell bilstatus.
Vissa enum-värden/räckviddsformat är medvetet inte tolkade i denna version.

## Dataskydd och belastning

- Egen cookiesession i HA. Volkswagen-ID och lösenord sparas i HA:s vanliga
  config entry; hantera HA-backuper som känsliga. Ingen extern relätjänst.
- Läser metadata och ZIP-listning ungefär var 15:e minut per vald bil,
  laddar bara ned senaste nya icke-tomma filen. Flera sensorer delar resultatet.
- Begränsad ZIP-storlek (8 MiB mottaget, 16 MiB JSON), parsning utanför eventloopen.
- Ingen rå ZIP, HAR, VIN i diagnostik, GPS eller användar-ID lagras av integrationen
  som historik. HA lagrar nödvändig konfiguration och kan själv spara
  sensorhistorik. Rådata passerar tillfälligt i processminnet.
- Ingen väckning av bilen, ingen fjärrstyrning, inga automatiska förändringar av
  samtycken eller villkor. Kontoägarens egna godkännanden görs i webbläsaren.
- Tidvis API-fel backar till 30–60 minuter. Feltext och diagnostik redigeras
  för att inte lämna ut cookies, VIN eller lösenord.
- Observera att VW EU Data Act:s interna webb-API kan förändras; inte officiellt
  dokumenterat eller garanterat för generella tredjepartsklienter.
  Ingen kostnad för separat WattNav-tjänst, men vi kan inte lova
  tillgänglighet för VW-tjänsten i alla länder/kontotyper.

## Utveckling / Marketplace

Repositoryt använder domänen `wattnav`. Koden finns under MIT, med
bevarade upstream-licenstexter. Källkod, GitHub Releases och Marketplace-metadata
är avsedda att fungera tillsammans. Den officiella kataloglistningen är en
separat framtida granskningsprocess.

Transport/protokollmodulen ligger separat från HA-kopplingen, kan senare flyttas
till ett eget PyPI-bibliotek. Inga obligatoriska externa HA-integrationer.
Peugeot stöds via befintliga HA-entiteter. Easee, Solis, Nord Pool, styrning, optimerare och loggar är framtida moduler.

## Källor / licens

Transporten är anpassad från
[TommiG1/HA_VAG-EU-Data-Act](https://github.com/TommiG1/HA_VAG-EU-Data-Act)
version 0.7.0 (main inspekterad 2026-12-25), MIT. Licensmeddelandet ligger
i `providers/volkswagen/LICENSE.upstream`. Fält-ID-listan är ett begränsat
urval från samma projekts publicerade ordbok. Inloggningskoden har ändrats
för begränsning till Volkswagen-värdar, inga automatiska villkorsgodkännanden,
ingen rå debugloggning och storleksbegränsning. Ny kod för HA-onboarding,
datamodell, reader och validering utvecklad för WattNav.
WattNavs nya kod licensieras under MIT (se LICENSE i repositoryroten).

Upstream blob-id:n:
- api.py: 43e3b1a9a2964e09ce86eb4d4f06a04e9a873519
- const.py: 7d4b1d48d53c1ea29d94775d6e461a86b5ff98b4
- brands.py: 82c981a40df967d7aed75b0f509e11d25fcf4f77
- data_dictionary.json: e8b809cb8e297e7bb42b9df050fd432ef6bcf0a8

## Verifiering

Kör lokalt i källpaketet: `python3 -m unittest discover -s tests -v`
(Python 3.14 och aiohttp krävs för transporttesterna).
Syntetiska fixtures och mockad klient, inga riktiga fordonsuppgifter.
Kompilering av Python-kod och JSON-validering har utförts.
Ingen faktisk Volkswagen-inloggning eller HA-runtime-verifiering i utvecklingsmiljön.
Liveprov i en riktig Home Assistant-installation är nästa teststeg.
Vid inloggningsfel: öppna Inställningar → System → Loggar och välj
Home Assistant Core. Sök efter `custom_components.wattnav.providers.volkswagen.api.auth`.
Dela enbart den nya WattNav-raden, exempel (syntetiskt):

```text
Volkswagen login: stage=consent_landing outcome=flow_changed http=302 redirect=standard target=identity_other callback_cookie=not_checked identity_host=classic identity_route=signin-service/v2/login/redacted identity_query=relayState+other
```

- `stage`: steg där flödet befinner sig; `consent_landing`, `identity_callback`,
  `portal_login`, `callback` eller annat fast steg.
- `http`: numerisk status för det steget, `none` om inget HTTP-svar mottogs.
- `redirect`: `standard` (301/302/303), `preserve_method` (307/308),
  `other` (övrigt 3xx) eller `none`.
- `target`: fast kategori, exempelvis `identity_callback`, `portal_login`,
  `callback`, `owner_action`, `identity_other`, `portal_other`, `blocked`,
  `missing` (omdirigering utan Location) eller `none`.
- `callback_cookie`: `missing`, `present` eller `not_checked`.
- `identity_host`: `classic`, `group` eller `none`.
- `identity_route`: endast fasta, kända ord från sökvägen; okända delar blir
  `redacted` och tomma delar `empty`. Ingen faktisk URL skrivs ut.
- `identity_query`: enbart förekomst av kända parameternamn (t.ex. `code`,
  `state`, `relayState`), `other` för okända namn samt `fragment`/`params` om sådana delar finns.
  `oversize` anger att gränsen för diagnostiken överskridits. Inga värden,
  okända parameternamn, fragmentinnehåll, cookie-värden eller svarstexter loggas.

`flow_changed` är inte bevis för fel lösenord eller att nytt samtycke krävs.
Enbart en serverutfärdad omdirigering från den passiva, exakt matchade
samtyckessidan till en känd OAuth-adress får följas även vid 307/308
([RFC 9110, §§15.4.8–15.4.9](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.8)).
Den kända klassiska Identity-callbacken och dess exakta `/success`-fortsättning
tillåter en avslutande slash. Fortsättningen hämtas endast med GET; framgång
kräver fortfarande portalens sessionscookie. Andra okända omdirigeringar
blockeras. Inga lösenords-POST:ar skickas om automatiskt. Den verkliga
Volkswagen-inloggningen är ännu inte verifierad.
Dela aldrig config entries, rå HAR, inloggningsadresser, cookies eller autentiseringsuppgifter.
Testa autentiseringen innan någon databegäran skapas eller ändras.
Vid behov återställ en HA-backup från före testet eller installera föregående
godkända version 0.1.5 om det är lämpligt för installationen.
Se [`docs/reports/vw-request-probe-sv.md`](../reports/vw-request-probe-sv.md) för undersökning av själva skapandeförfrågan.


## Peugeot / Stellantis (0.1.9)

1. Installera [Stellantis Vehicles](https://github.com/andreadegiovine/homeassistant-stellantis-vehicles)
   separat i Home Assistant och genomför själv dess kontoinloggning.
2. Kontrollera att bilen visas och att högvoltsbatteriets procentvärde finns.
3. Öppna Inställningar → Enheter och tjänster → WattNav → Lägg till enhet.
4. Välj **Peugeot / Stellantis (HA)**. Namnge bilen och välj batterinivå (%).
   Välj om möjligt även elektrisk räckvidd (km/mi), laddning och laddkabel
   (binära sensorer). Alla källor måste tillhöra samma Stellantis-enhet.
   Välj inte 12 V-batteriet eller laddhastighet (km/h).
5. Bekräfta och kontrollera den nya WattNav-enheten. Den tidigare VW-enheten
   påverkas inte. Inga VW- eller Peugeot-uppgifter ska lämnas i denna dialog.

WattNav läser befintliga HA-tillstånd en gång per minut och skickar inga
kommandon. HA:s observationstid är inte bilens mättid. Batterinivån visas som
senast rapporterad; alla andra signaler blir otillgängliga när observationen
är äldre än 45 minuter. Okänd mättid får aldrig användas som bekräftat aktuell
fordonsdata. Om källan tappar kontakt visas saknad data. Om entitets-ID ändras,
uppdatera källmappningen via Konfigurera (från 0.2.1). Enheten och dess historik bevaras.

VW:s återstående laddtid visas endast när giltig laddstatus indikerar aktiv
laddning. Rapporterad laddningstyp och felkod kan gälla en tidigare laddning.
VW:s separata fångsttider kan inte kopplas säkert till de enskilda mätvärdena
i nuvarande export; okänd mättid är därför avsiktligt. Ingen fysisk
laddstatus verifieras av filens leveranstid.

Direkt Stellantis-API kräver appregistrering och tillgång på begäran.
Kostnadsfri kontinuerlig direktanslutning är inte verifierad. WattNav har
ingen extra betaltjänst men kan inte garantera den externa integrationens
åtkomst eller eventuella avgifter. Liveprov för Peugeot återstår.

## Laddplanering och valfri Easee-styrning (experimentell v0.4.1)

Se [laddplanering, prisformat och kontrollregler](ev-advisory-sv.md) samt den
[nya native-dashboardmallen](dashboard-ev-planning-sv.md). Dashboardstrategin
ingår i den experimentella versionen. Easee-styrning är avstängd som standard;
granska dess begränsningar och avstängnings-/rollback-instruktioner innan den
aktiveras. Den här guiden och CI använder endast syntetiska/mokade åtgärder,
inte fysisk laddutrustning.
