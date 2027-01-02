# Laddplan och valfri Easee-styrning (0.4.2, experimentell)

WattNavs laddplan är en lokal simulering. I 0.4.2 kan ägaren separat aktivera
automatisk uppföljning av planen med två uttryckligen valda Home Assistant-
åtgärder per Easee-laddbox. Styrning är avstängd som standard. Easees och
anläggningens befintliga skydd fortsätter vara auktoritativa; WattNav ändrar
inte skydd, laddboxgränser, Equalizer, andra HA-automationer eller scheman.

## v0.3.4: dashboard och lokala planeringskontroller

Se [dashboardens installations- och kontrollguide](./dashboard-ev-planning-sv.md).
Den paketerade HA-strategin skapar en dashboard med native-kort. Den kan ändra
WattNav-utkast, spara fordonsprofil,
byta manuell laddbox-/biltilldelning, bekräfta/förnya/ta bort ett simulerat mål
samt ändra planeringsbudget och horisont. Dessa åtgärder skriver endast
WattNavs lokala alternativ/inställningar; de anropar inga Easee-, bil-, Solis-,
Dyness- eller Lastvaktskommandon. Redigering av ett utkast aktiverar inte ett
laddmål; använd bekräftelseknappen efter att anslutning och tilldelning har
kontrollerats.

Tilldelningarna lagras i en gemensam atomisk WattNav-store. En redan tilldelad
känd bil flyttas/byts sammanhållet till den valda laddboxen; fordonsprofilen
följer bilen, medan laddboxens simuleringsgräns följer laddboxen. Aktiva mål
och manuella SOC-värden är sessionsdata, inte fordonsprofil. En
tilldelningsändring ökar generationen och gör gammalt mål/utkast ogiltigt.
Gästbilens kvarvarande energibehov flyttas aldrig mellan laddboxar.

Strategierna är **Ekonomisk**, **Färdig senast** och **Snarast möjligt**. Vid
blandning skyddas först obligatorisk energileverans, sedan maximeras tidig
ASAP-leverans, därefter ekonomisk energi; tidigaste ASAP-intervall väljs före
kostnadsminimering. Saknade priser fortsätter vara okända och aldrig noll.
Detta är en simuleringsprioritet, inte fysisk laddstyrning.

Gästbilens **Snarast möjligt** kan bekräftas utan uppskattat behov. Det är en
öppen simuleringsavsikt: planeringen använder de tidigaste pris-kända kvartar
inom horisonten, begränsade av den manuella site-budgeten och gästboxens
antagna maxeffekt. Ingen uppskattad totalenergi, batterikapacitet, SOC eller
färdigtid skapas. Ekonomiska och deadline-bundna gästplaner kräver fortfarande
att ägaren anger återstående energi eller tid.

## Valfri, opt-in start/stopp för Easee (v0.4.2)

1. På varje WattNav Easee-post: öppna **Konfigurera → Easee-åtgärder** och välj
   en befintlig startåtgärd och en stoppåtgärd. Varje val måste vara exakt ett
   direkt HA-serviceanrop med ett enda entitetsmål på samma HA-enhet som
   laddboxens valda källor. Script, automationer, scener, mallar, flera mål och
   service-data avvisas. WattNav skapar eller ändrar inte åtgärderna.
2. På posten **EV planning / Laddplanering**: öppna **Konfigurera → Automatisk
   Easee-styrning** och slå på reglaget. Det globala reglaget är av som standard.
   För varje laddbox som ingår krävs båda åtgärderna; saknad eller felmatchad
   konfiguration ger ingen tjänsteanrop.
3. Bekräfta laddmålet som vanligt. När kontrollen är aktiv visar kortet en
   generell varning om att Easee-scheman eller andra HA-automationer kan
   motverka planen. HA kan inte upptäcka alla sådana regler och WattNav lämnar
   dem orörda.

WattNav följer simulerade kvartstilldelningar automatiskt. Vid en planerad
kvartgräns kan den anropa vald start- eller stoppåtgärd. För att anropa krävs
aktuella status- och effektvärden samt tillräcklig aktuell anslutningsdata
(inklusive pilot/online när de är konfigurerade). Saknat, otillgängligt,
felmatchat eller gammalt underlag blockerar åtgärden; gamla observationsvärden
fortsätter att kunna stödja lokal simulering men är inte bevis för fysisk
anslutning. När pris/plan saknas eller ett mål tagits bort planeras ett stopp
vid nästa kvartgräns för tidigare styrda laddboxar; redan påbörjat aktuellt
kvartal bevaras tills dess.

**Skickat är inte samma sak som genomfört.** Diagnostiksensorn
**Automatisk laddstyrning** skiljer mellan skickad begäran och senare observerad
laddning/stopp. Om observationen uteblir eller motsäger begäran visas ett
fel-/återkopplingsläge. WattNav gör ingen automatisk omprövning eller retry av
ett misslyckat/osäkerhetsmarkerat kommando. Det går inte att garantera att en
HA-tjänst, Easee eller en extern automation inte ändrar tillståndet efteråt.

För omedelbar avstängning: slå av **Automatisk Easee-styrning** på
Laddplanering. När reglaget är av skickas inga fler start- eller stoppanrop;
WattNav skickar inte heller ett dolt stoppkommando vid avstängning. Om boxen
redan laddar ska ägaren stoppa den genom befintlig HA/Easee-kontroll. För
rollback till tidigare version, slå först av reglaget, välj föregående
godkända WattNav-version och kontrollera sedan den rapporterade laddningen i
HA. Ingen fysisk laddare testas av automatiserade regressionstester.

## Förbered priskällan

**Rekommenderat: officiell Nord Pool-integration i HA.** I WattNav väljer du
prisformat Nord Pool och elprisområde (t.ex. SE4). Om ett enda område finns
förvalt väljs det automatiskt. Lämna Prissensor tom. WattNav identifierar exakt
en aktiv Nord Pool-konfigurationspost för det valda området, hämtar kvartspriser
via `nordpool.get_prices_for_date` för idag och imorgon, begär SEK, och dividerar
SEK/MWh med 1000. Ingen egen automation, YAML eller input_select behövs.
Behåll dina befintliga automationer oförändrade. Dagens prisdata används även
om morgondagen ännu saknas. Läsning sker normalt högst en gång per timme och
datum, med separat återförsök efter 15–30 minuter. Vid transportfel kan en
tidigare giltig revision användas i upp till tre timmar; saknade eller
ogiltiga rader blir aldrig noll. Om Nord Pool inte är aktiv eller området
saknas, välj rätt område och försök igen. Kontrollera HA:s tidszon.

För att byta från 0.3.0 utan att ta bort enheten: öppna Laddplanering →
Konfigurera → Priskälla och effektbudget, välj Nord Pool och spara.

Två tidigare generiska sensorformat stöds också. Välj en kompatibel HA-sensor
med kvartsspecifika priser och rätt område; WattNav kan inte verifiera
områdesvalet från generiska attribut.

- **Explicit WattNav-format**: attributet `wattnav_price_unit: SEK/kWh` och
  `wattnav_prices` som lista av objekt. Varje objekt har `start`, `end`
  (ISO 8601 med UTC-offset), `spot_sek_kwh` (spot exklusive moms), valfritt
  `buy_sek_kwh` (marginal inköpskostnad, inklusive relevanta rörliga kostnader).
- **raw_today/raw_tomorrow**: två listor med objekt med `start`, `end`, `value`,
  explicit enhet `SEK/kWh` eller `öre/kWh`. Välj detta alternativ endast om
  prisvärdena verkligen är spotpris exklusive moms. Alla intervall måste vara
  15 minuter. Ingen automatisk konvertering av timpriser eller antagande om
  skatt/moms görs. Kompatibilitet med din prisintegration behöver verifieras.

Exempel på syntetiska sensorattribut för det explicita formatet (inte faktiska priser):

```yaml
wattnav_price_unit: SEK/kWh
wattnav_prices:
  - start: "2027-01-15T00:00:00+01:00"
    end: "2027-01-15T00:15:00+01:00"
    spot_sek_kwh: 0.40
    buy_sek_kwh: 1.10
  - start: "2027-01-15T00:15:00+01:00"
    end: "2027-01-15T00:30:00+01:00"
    spot_sek_kwh: 0.25
    buy_sek_kwh: 0.91
```

För sensorformat: inspektera källans attribut via Utvecklarverktyg → Tillstånd före val. Upp till
300 prisrader läses; saknade perioder förblir saknade. Enbart känd, observerad
prisrevision används; HA:s observationstid är inte publiceringstiden.
En gammal HA-observation av prissensorn kan fortfarande innehålla framtida
kvartsintervall. WattNav kontrollerar därför intervallens tider mot
planeringshorisonten i stället för att underkänna hela sensorn efter 48 timmar;
intervall som saknas eller redan passerat fylls inte i och blir aldrig noll.
Tidsstämplar i framtiden avvisas. Om alla kända framtida intervall innehåller
marginalpris används det; annars används spotpris konsekvent över hela planen.
Spotkostnad är inte elräkningen.

## Konfigurera

1. Tilldela bilen (eller Okänd bil) på varje WattNav-laddbox.
2. Lägg till eller konfigurera **EV planning / Laddplanering**. Välj
   Nord Pool (eller kompatibel sensor), elprisområde, 24 eller 48 timmar och manuell total
   simulerad AC-effektbudget i kW. Detta värde är **inte** beräknad ledig
   effekt från Lastvakten. Ändra inte laddboxarnas verkliga begränsningar.
3. Öppna Laddplanering → Konfigurera → Ange eller bekräfta laddmål. Välj
   en ansluten laddbox. Verifiera själv att rätt bil är tilldelad.
4. Känd bil: ange användbar batterikapacitet, antagen AC-laddverkningsgrad,
   max AC-effekt, önskad batterinivå samt eventuell avresetid. Planen använder
   senaste giltiga rapporterade SOC även när källan saknar mättid, och räknas
   om när en ny giltig nivå kommer. Om giltig rapporterad SOC saknas kan en
   aktuell manuellt bekräftad nivå användas som reserv; den blir en
   uppskattning. En äldre VW-gräns behandlas konservativt; mål
   över rapporterad gräns avvisas, bilen ändras aldrig. Bekräfta först när
   WattNav har ett giltigt senast känt laddboxunderlag och uppgifterna stämmer.
   Det kan vara gammalt; då visas det inte som aktuell fysisk anslutning.
5. Gästbil/okänd bil: ingen batterikapacitet eller SOC ska anges. På
   laddboxkortet väljer du **Återstående energi** och anger kWh, eller väljer
   **Återstående tid** och anger timmar vid angiven maxeffekt. Behovsfälten kan
   fyllas i även när anslutningen är okänd eller observationerna är gamla.
   Bekräftelsen skapar endast ett lokalt simulerat mål; den startar inte laddning.
6. För obligatoriskt mål välj lokalt datum och klockslag i datum-/tidsväljaren.
   Tvetydiga eller ogiltiga tider vid sommartidsomställning avvisas. Utelämna
   avresetid för flexibelt mål över vald horisont. Endast hela kvartstider
   som slutar senast vid avresa planeras. Upprepa för övriga bilar.
7. Bekräfta på nytt efter ändrad tilldelning, omstart eller utgången
   bekräftelse. Ålder på källvärden kräver inte en ny bekräftelse; manuellt bekräftade
   SOC-uppskattningar och gästbilar kräver förnyelse efter 45 minuter. För ett
   mål som följer rapporterad SOC gäller i stället målets bekräftelse i upp
   till 48 timmar (eller avresetiden), även när SOC-rapporten är äldre än
   färskhetsgränsen eller saknar mättid. Manuell SOC är reserv och
   används inte efter sin 45-minutersgräns; om SOC tillfälligt saknas pausas
   planen och den kan återupptas med samma mål när giltig SOC kommer tillbaka,
   så länge målet fortfarande är giltigt. Om bekräftelsen för rapporterad SOC
   löper ut krävs ny manuell bekräftelse även om senare mätvärden kommer.
   Fordonsprofilen sparar kapacitet,
   effekt, verkningsgrad, mål, prioritet och lokal avresetid som förslag nästa
   gång; inga nya sessioner skapas automatiskt. Manuella SOC-värden återanvänds inte.
   Manuellt uppskattat behov avräknas **inte** automatiskt mot levererad energi.
   Ange kvarvarande gästenergi eller tid på nytt vid varje bekräftelse; ändra kvarvarande behov efter faktisk laddning.

## Easee-status, senaste värde och simulering

**Väntar på laddstart**, **Väntar på lastbalansering**, **Väntar på
schemalagd laddning** och **Väntar på behörighet** är olika rapporterade
laddboxstatusar. De är inte samma sak som anslutning. **Ansluten, ej laddning**
är ett separat statusvärde; raden **Anslutning** redovisar den aktuella
anslutningsindikatorn separat.

WattNav använder det senast rapporterade giltiga värdet i en lokal simulering
oavsett ålder, även efter ett tillfälligt källbortfall under samma körning.
Samma princip gäller observerad SOC och HA-priser: gamla men giltiga framtida
prisintervall kan användas, medan saknade intervall förblir saknade. HA:s
`last_reported` eller `last_updated` är observationstid, inte en fysisk mättid.
Värdet och dess ursprungliga observationstid behålls och märks som senast
rapporterat/inaktuellt; det påstår inte att bilen är ansluten eller laddar nu.
Gamla status-, Pilot- eller Online-värden hindrar inte att ägaren bekräftar ett
lokalt mål eller att simuleringen räknar på det. En aktuell rapport om
frånkoppling (Status `disconnected` eller Pilot `a`) stoppar däremot
bekräftelsen; en aktuell Online-rapport `false` lämnar anslutningen okänd.
Saknade, ogiltiga, framtidsdaterade och aldrig observerade värden förblir
okända. Lokal planering är inte ett laddkommando och ändrar inte laddboxens
eller lastvaktens skydd.

Dashboarden visar även senast kända, giltiga Equalizer/Lastvakt-mätvärden utan
att nollställa dem efter tio minuter. Datakvaliteten och HA-observationstiden
finns i Diagnostik. Online-status redovisas separat och döljer inte ett senast
känt mätvärde. Faktisk total
laddeffekt summerar senaste giltiga effektvärde från varje laddbox och markeras
som senast känd om minst ett värde är gammalt. På standardkortet visas senaste
giltiga, källkopplade anslutningsklassning utan tidsgräns: att en observation
passerar tio minuter eller blir gammal ändrar inte i sig **Inkopplad** eller
**Urkopplad** till **Okänd**. En nyare giltig status ersätter klassningen
direkt. Om underlaget blir gammalt eller tillfälligt otillgängligt behåller
kortet den senaste säkra klassningen; vid kallstart kan en gammal men giltig
HA-status användas för samma visningsändamål. Diagnostik visar fortfarande
ursprunglig observationstid och aktuell källorsak och kan därför visa att
underlaget är gammalt/otillgängligt medan kortet behåller anslutningsstatusen.
Om ingen giltig klassning finns, eller källan saknas/felmatchas/är ogiltig
utan säkert kopplad historik, visas **Okänd**. Den visade klassningen är inte
färsk återkoppling och kan inte godkänna, trigga eller bekräfta ett
Easee-start-/stoppanrop. Historik hålls endast i runtime-minnet och återställs
vid omstart om HA-källorna då inte innehåller en giltig senast rapporterad
klassning.

På Diagnostik-vyn finns **Anslutningsdiagnostik** per Easee-laddbox. Den visar
aktuell bedömning, vilka konfigurerade källfält som saknas, är otillgängliga,
felmatchade eller inaktuella, deras HA-observationstider samt den senaste
ändringen av bedömning/status under den här HA-körningen. En ändring till
**Okänd** beskriver rapporteringsunderlaget, inte att bilen säkert kopplats ur.
Diagnostiken visar både aktuell bedömning och eventuell senast bekräftad
anslutningsklassificering så att den kan jämföras med laddboxkortet.
Övergångsnoteringen och anslutningshistoriken hålls endast i integrationens
minne och försvinner vid omstart eller omladdning av integrationen; WattNav
sparar ingen permanent övergångshistorik. Om källan inte längre finns går det inte att fastställa
orsaken till en äldre övergång enbart från skärmbilder eller den aktuella
ögonblicksbilden.

## Läs planen

Enheten visar Simulerad laddplan, Planerad AC-energi, Beräknad laddkostnad och
Senaste planberäkning samt Pristäckning (% av vald horisont med kända priser, även innan ett laddmål skapas). Under attribut för Simulerad laddplan i HA:s
Utvecklarverktyg → Tillstånd finns:

- `assumed_ev_budget_kw` och `equalizer_observation`: vald simuleringsbudget
  samt aktuell HA-observation från Lastvakten (endast när exakt en är vald i
  WattNav). De styr inte beräkningen av fysisk ledig kapacitet.
- `goals`: lokal laddbox/bil, status, energibehov och avresa.
- `connection_state` i `goals` och `goal_summary`: planens bedömning av
  anslutningen för det aktuella målet. `connected` betyder att anslutningen
  bedöms vara giltig. `unknown` används när planen saknar den bedömningen.
- `goal_summary`: planerad/återstående energi, beräknad kostnad och
  första/sista simulerade laddkvart per planmål. `charger_id` är laddboxens
  stabila lokala config-entry-ID för dashboarduppslag; det tidigare `charger`-
  namnattributet behålls för kompatibilitet. Identifieraren ingår inte i den
  delbara anonymiserade diagnostiken.
- `unmet_kwh`: resterande energi som inte ryms i simuleringen.
- `price_basis`: `marginal_buy` eller `spot_only`.
- `missing_price_slots` / `usable_price_slots`: täckning i vald horisont.
- `price_summary`: antal kända/saknade kvartar, pristäckning, min/max/medel
  för kända spotpriser, antal negativa priser och senaste/äldsta observation
  för prisrevisioner som faktiskt används. Observationen är tid för lyckad
  hämtning från Nord Pool eller HA-källans observation, inte marknadens
  publiceringstid. Cache kan innebära att tiden är äldre än planberäkningen.
- `timeline`: den aktuella planens kvartstidslinje med priser och planerad
  energi per bil. Dashboarden använder den för grafen och kvartstabellen.
  Från 0.3.13 undantar WattNav detta attribut från Home Assistants Recorder.
  Planstatus, mål och plansammanfattning kan fortsatt sparas enligt din
  Recorder-konfiguration.
- `schedule`: rader per aktiv kvart räknat från `slot_start_utc`.
  `slot_columns` beskriver kolumnerna (pris samt kWh per anonym plats).
  Visningsvärden avrundas; de är inte strömbörvärden.

Du kan valfritt lägga till ett Markdown-kort på HA:s dashboard. Byt
entitets-ID i exemplet till ditt faktiska plansensor-ID (exemplet är inte
runtime-verifierat):

```yaml
type: markdown
title: Simulerad laddplan
content: |
  {% set e = 'sensor.wattnav_ev_planning_simulated_charging_plan' %}
  {% set start = state_attr(e, 'slot_start_utc') %}
  {% set schedule = state_attr(e, 'schedule') or {} %}
  {% set cols = state_attr(e, 'slot_columns') or [] %}
  {% if start and schedule %}
  | Tid | {{ cols | join(' | ') }} |
  | --- | {% for c in cols %} --- | {% endfor %}
  {% for idx, row in schedule.items() %}
  | {{ (as_timestamp(start) + (idx | int) * 900) | timestamp_custom('%d/%m %H:%M', true) }} | {{ row | join(' | ') }} |
  {% endfor %}
  {% else %}
  Ingen simulerad laddperiod tillgänglig.
  {% endif %}
```

Planen maximerar först sammanlagd obligatorisk energi. Från 0.3.3 maximeras
därefter Snarast möjligt-energi, sedan Ekonomisk energi; tidigaste
ASAP-fördelning väljs och kostnaden minimeras sist. Vid otillräcklig budget eller
pristäckning syns underskott per bil; inget enskilt mål garanteras.
Planeraren antar kontinuerligt delbar effekt mellan noll och inställd maxeffekt.
Den räknar inte minsta verkliga laddström, fasfördelning, fysisk ledig
kapacitet, huvudsäkring, hushållsbatteri eller verklig laddboxstyrning.
Lastvaktens sensorer visas separat som underlag för manuell bedömning.
HA-observationer bevisar inte fordonets identitet eller mättid. Resultaten
är lokala, inte styrsignaler. Dela endast nedladdad, redigerad diagnostik;
planattribut innehåller lokala namn och energimål.

## Verifiera med diagnostik

Öppna Laddplaneringens enhet och välj **Ladda ner diagnostikdata**. Från 0.3.2
innehåller WattNav-delen följande även utan mål:

- `price_summary` med källa, område, start i UTC, antal kvartar och statistik.
- `spot_sek_kwh` och `buy_sek_kwh`: validerade priser i kvartordning från
  `slot_start_utc`. Index 0 är första hela kvart, index 1 nästa. Saknade
  värden är null, inte noll. Nord Pool levererar spot exklusive moms.
- `plan`: simulerad budget, vald prisbas, total energi och kostnad, anonym
  sammanställning per EV 1/EV 2 osv. samt `schedule_kwh_by_slot` (0-baserade
  kvartindex). `deadline_slot_exclusive` är antal hela kvartar före avresa,
  begränsat till horisonten. Ingen exakt avrese- eller bekräftelsetid sparas i
  rapporten. Kostnad/planerad energi är null när underlag för beräkning saknas.

Jämför kända spotpriser med HA-åtgärdens `nordpool.get_prices_for_date`
svar för samma elprisområde och datum, dividerat med 1000. Kontrollera att
luckor inte innehåller allokeringar; varje kvarts sammanlagda kWh får högst
vara den simulerade budgeten gånger 0,25. Kontrollera per bil energibehov,
underskott, kostnad och att inga kvartar ligger efter vald avresa.
Börja med en ansluten bil, följ sedan upp med flera faktiska anslutningar.
Ingen verklig laddning behöver ändras för att verifiera simuleringen.

Rapporten innehåller inte lokala fordons-/laddboxnamn, konfigurations-ID,
uppmätt SOC eller Lastvaktens mätvärden. Planerad energi, relativa tider och
eventuella egna marginalpriser kan ändå avslöja laddvanor. Granska filen före
delning; lägg aldrig en verklig diagnostikfil i det publika repot.

## Återställning

0.3.3 läser befintliga v0.3.2 tilldelningar som migrationsfallback och ändrar
inte fordons-/laddboxarnas entity unique IDs. Nya tilldelningsbyten skrivs i
WattNavs separata lokala HA Store; nya profil-/strategiinställningar och
laddboxens simuleringsgräns sparas lokalt. Ta en HA-backup före uppgradering.
Vid nedgradering till 0.3.2 ska du återställa backupen för att återställa
tidigare tilldelningar och options; radera eller ändra inte `.storage` manuellt.
Vid nedgradering till 0.3.1 återkommer det kända
menyfelet. Efter uppgradering starta om HA och gör hård omladdning av
webbläsaren för att ladda de uppdaterade översättningarna. Om råa fältnamn
fortfarande visas, rapportera HA/frontend-version och skärmbild.

Byt tillbaka till tidigare sensorformat innan nedgradering till 0.3.0, eller ta bort endast planeringsposten före nedgradering till 0.2.1 eller återställ
en HA-backup från före uppgraderingen. Övriga WattNav-poster påverkas inte
av planeringskonfigurationen. Liveinstallation och verkliga pris-/laddsessioner
behöver verifieras separat efter releasegodkännande.

Efter uppgradering, starta om HA och gör hård omladdning av webbläsaren om råa fältnamn visas. Lokalisering och datumväljare behöver verifieras i verklig HA.
