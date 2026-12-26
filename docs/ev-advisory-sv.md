# Simulerad laddplan (0.3.0, experimentell)

WattNav föreslår en **simulering**, inte en styrsignal. Easees lastbalansering
och befintliga automationer ska fortsätta fungera som vanligt. Ingen
bil-, laddbox-, växelriktar- eller batteristyrning införs.

## Förbered priskällan

Använd en befintlig HA-sensor med kvartsspecifika priser. Välj rätt
elprisområde i priskällan och motsvarande område i WattNav; WattNav kan inte
verifiera områdesvalet från dessa generiska attribut. Kontrollera även att HA:s
tidszon stämmer för marknadsområdet. Två indataformat stöds:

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

Inspektera källans attribut via Utvecklarverktyg → Tillstånd före val. Upp till
300 prisrader läses; saknade perioder förblir saknade. Enbart känd, observerad
prisrevision används; HA:s observationstid är inte publiceringstiden.
Källobservationer äldre än 48 timmar eller från framtiden används inte.
Om alla kända framtida intervall innehåller marginalpris används det; annars
används spotpris konsekvent över hela planen. Spotkostnad är inte elräkningen.

## Konfigurera

1. Tilldela bilen (eller Okänd bil) på varje WattNav-laddbox.
2. Lägg till en ny WattNav-enhet, **EV planning / Laddplanering**. Välj
   prissensor, format, elprisområde, 24 eller 48 timmar och manuell total
   simulerad AC-effektbudget i kW. Detta värde är **inte** beräknad ledig
   effekt från Lastvakten. Ändra inte laddboxarnas verkliga begränsningar.
3. Öppna Laddplanering → Konfigurera → Ange eller bekräfta laddmål. Välj
   en ansluten laddbox. Verifiera själv att rätt bil är tilldelad.
4. Känd bil: ange användbar batterikapacitet, antagen AC-laddverkningsgrad,
   max AC-effekt, önskad batterinivå samt eventuell avresetid. Om en faktiskt
   uppmätt färsk batterinivå saknas, ange en aktuell manuellt bekräftad nivå.
   Den blir en uppskattning. En äldre VW-gräns behandlas konservativt; mål
   över rapporterad gräns avvisas, bilen ändras aldrig. Bekräfta först när
   bilen är ansluten och uppgifterna stämmer.
5. Okänd bil: ange återstående AC-energi i kWh eller motsvarande antal
   timmar vid den angivna maxeffekten. Ingen förmodad SOC eller kapacitet.
6. För obligatoriskt mål ange avresetid med datum och UTC-offset, exempel
   `2027-01-15T07:00+01:00` (kontrollera datum och lokal offset). Utelämna
   avresetid för flexibelt mål över vald horisont. Endast hela kvartstider
   som slutar senast vid avresa planeras. Upprepa för övriga bilar.
7. På nytt efter 45 minuter, observerad frånkoppling, ändrad tilldelning,
   omstart eller osäker anslutning: uppdatera uppgifterna och bekräfta igen.
   Profiler sparas; bekräftelser och manuella SOC-värden föreslås inte på nytt.
   Manuellt uppskattat behov avräknas **inte** automatiskt mot levererad energi.
   Ändra kvarvarande behov efter faktisk laddning.

## Läs planen

Enheten visar Simulerad laddplan, Planerad AC-energi, Beräknad laddkostnad och
Senaste planberäkning. Under attribut för Simulerad laddplan i HA:s
Utvecklarverktyg → Tillstånd finns:

- `assumed_ev_budget_kw` och `equalizer_observation`: vald simuleringsbudget
  samt aktuell HA-observation från Lastvakten (endast när exakt en är vald i
  WattNav). De styr inte beräkningen av fysisk ledig kapacitet.
- `goals`: lokal laddbox/bil, status, energibehov och avresa.
- `unmet_kwh`: resterande energi som inte ryms i simuleringen.
- `price_basis`: `marginal_buy` eller `spot_only`.
- `missing_price_slots` / `usable_price_slots`: täckning i vald horisont.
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

Planen maximerar först sammanlagd levererad obligatorisk energi, därefter
flexibel energi och minimerar sedan kostnaden. Vid otillräcklig budget eller
pristäckning syns underskott per bil; inget enskilt mål garanteras.
Planeraren antar kontinuerligt delbar effekt mellan noll och inställd maxeffekt.
Den räknar inte minsta verkliga laddström, fasfördelning, fysisk ledig
kapacitet, huvudsäkring, hushållsbatteri eller verklig laddboxstyrning.
Lastvaktens sensorer visas separat som underlag för manuell bedömning.
HA-observationer bevisar inte fordonets identitet eller mättid. Resultaten
är lokala, inte styrsignaler. Dela endast nedladdad, redigerad diagnostik;
planattribut innehåller lokala namn och energimål.

## Återställning

Ta bort endast planeringsposten före nedgradering till 0.2.1 eller återställ
en HA-backup från före uppgraderingen. Övriga WattNav-poster påverkas inte
av planeringskonfigurationen. Liveinstallation och verkliga pris-/laddsessioner
behöver verifieras separat efter releasegodkännande.
