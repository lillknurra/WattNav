# WattNav-dashboard (v0.4.2, experimentell prerelease)

WattNav 0.4.2 paketerar en Home Assistant Custom Dashboard Strategy i själva
integrationen. Den använder HA:s Community dashboards-dialog för att skapa en
dashboard och dess vanliga namn-, URL-, ikon-, sidomeny- och admininställningar.
Ingen `.storage`-fil eller `configuration.yaml` skrivs av WattNav. Kräver HA
2026.11.0 eller senare. Inga externa kort eller manuellt installerade resurser
krävs.

## Skapa dashboarden

WattNav visar ett kort övergångsläge när en manuell biltilldelning byts och
väntar på Home Assistants bekräftelse innan fordonsdata visas igen. Boxens egna
status- och effektobservationer är fortsatt separata. Efter omladdning krävs
matchande tilldelning för sluttiden bara med strategin **Klar senast**. SOC och plan är inte
fysiska styrsignaler. Laddmålet väljs med tangentbordsvänlig lista (60, 70, 80,
90 eller 100 procent) direkt på batterimarkören eller med tangentbordsvänlig
lista, och måste fortfarande bekräftas uttryckligen. Ett äldre
värde, exempelvis 87 %, visas och bevaras tills ett nytt värde väljs.

Under en lokal eller externt rapporterad tilldelningsövergång döljs
fordonsprofil och SOC tills värdenas tilldelnings-ID och generation matchar.
Profiländringar kan inte sparas medan övergången pågår. Timeout frigör den
lokala begärans spårning men avbryter inte Home Assistants eventuella
backendåtgärd; senare auktoritativt tillstånd visas först när tillhörande
fordonsdata har matchande proveniens. Valideringsfel översätts från WattNavs
stabila felorsaker, medan okända fel får ett generellt meddelande. SOC-kvalitet
hämtas ur samma proveniensverifierade tillstånd som SOC-värdet.

1. Installera eller uppdatera WattNav och starta om Home Assistant. Aktivera
   minst en WattNav-konfigurationspost. Integrationen registrerar sin paketerade
   strategi via Home Assistants statiska HTTP-resurs och frontendregistrering.
2. Öppna **Settings → Dashboards → Add dashboard → New dashboard from a
   strategy** (ordalydelsen kan variera något mellan HA-versioner).
3. Välj **WattNav** under **Community dashboards**. HA:s egen dialog föreslår
   namnet **WattNav** och ikonen `wattnav:compass`; välj URL, synlighet i
   sidomenyn och om den bara ska visas för administratörer i samma dialog.
   Dessa inställningar tillhör HA:s dashboard och användarbehörigheter.
4. Skapa dashboarden. WattNav läser endast de nödvändiga entity-registry-ID:na
   via en autentiserad Home Assistant WebSocket. Den mappar mot integrationens
   stabila unique_id och konfigurationspost, aldrig visningsnamn eller gissade
   entity_id. Användarens dashboarddata skapas av HA:s strategi-UI.

## Innehåll och uppdatering

Strategin använder WattNavs gemensamma Python-generator, även använd av det
bibehållna CLI-verktyget. Generatorn konfigurerar egna WattNav-kort som laddas
från integrationens statiska frontendresurs. Inga externa kort eller CDN krävs.
HA kör strategin när dashboarden laddas och när entity-registret ändras; därför
uppdateras mappningen när WattNav-entiteter tillkommer eller tas bort utan en
manuell entity-map. Tillståndsändringar i sig regenererar inte layouten. Efter
en WattNav-uppdatering ladda HA-frontendens resurs om genom att uppdatera sidan
omedelbart efter omstart.

Huvudvyn börjar med en kompakt energiöversikt: nätimport, faktisk total laddeffekt,
pristäckning, gemensam simulerad gräns, horisont och planstatus. Laddboxarna är
huvudobjekt och visas i HA:s responsiva sektioner (tre kolumner på bred desktop,
två på mellanstor yta och en på mobil). Varje WattNav-kort håller rubrik,
bilväljare, faktisk status/anslutning/effekt, SOC med datakvalitet och
målmarkering samt WattNav-lokala planinställningar sammanhängande. Aktuell
laddström visas bara om en korrekt WattNav-källa finns; sessionsenergi visas när
den valts och är tillgänglig. Manuell bilmatchning är inte fysisk identifiering.

Fordonsväljaren erbjuder de konfigurerade fordonen och **Gästbil / okänd**; den
erbjuder inte **Ej tilldelad**. En ny eller tidigare ej tilldelad box visas utan
fordonsinställningar tills ett fordon eller gästbil väljs. Befintliga
ej-tilldelade lagrade värden lämnas oförändrade och visas inte som ett annat
fordon. Tilldelning är manuell och är skild från bilens anslutningstillstånd.

För **Gästbil / okänd** finns ingen fordonsprofil med batterikapacitet eller SOC.
För **Ekonomisk** och **Klar senast** anger ägaren återstående energi i kWh eller
återstående tid vid vald maxeffekt; dessa strategier behöver en mängd för att
prioritera och kontrollera behovet. **ASAP** kräver däremot ingen mängd. Den
öppna ASAP-simuleringen lägger gästbilen i de tidigaste pris-kända kvartar som
ryms inom planeringshorisontens effektbudget och laddboxens antagna maxeffekt.
Detta beskriver simulerade tillgängliga kvartar, inte bilens faktiska behov,
batterikapacitet eller färdigtid. Separat, opt-in Easee-styrning kan följa dessa
kvartar med ägarens konfigurerade Home Assistant-åtgärder; den är avstängd som
standard och beskrivs i [laddplanering och Easee-styrning](ev-advisory-sv.md).

För alla mål styr anslutningstillståndet om bekräftelse får göras: endast en
verifierad **Inkopplad** bil kan bekräfta. **Urkopplad** eller **Okänd** kan inte
bekräfta, oavsett vald fordonstilldelning. En senare anslutning bekräftar aldrig
ett mål automatiskt. Gästbehov som bygger på en manuell mängd behöver anges på
nytt vid nästa bekräftelse efter faktisk laddning.

Om laddformuläret inte kan visas eftersom en WattNav-kontroll saknas eller inte
matchar den aktuella gästtilldelningen visas ett meddelande på laddboxkortet.
Bekräftelse är då spärrad tills kontrollernas tilldelningsstatus har
synkroniserats; ladda om dashboarden om meddelandet kvarstår.

Ej tilldelade boxar visar inga fordonsinställningar. Ekonomisk strategi behöver
inte en deadline. **Klar senast** öppnar en lokal tidsväljare utan datum:
väljaren visar separata tim- och minutlistor och kräver inte att tiden skrivs
in i ett textfält. Den planerar till nästa förekomst av den valda klocktiden
inom ett rullande 24-timmarsfönster. Om tiden redan har passerat avses nästa
lokala dag, men bara om den faktiska tidsgränsen fortfarande ryms inom 24
timmar. Tvetydiga tider och tider som inte existerar vid byte till/från
sommartid avvisas i stället för att WattNav gissar. Bekräftat mål visar
planenergi, kostnad och beräknat sluttillfälle endast när backend har underlag.
**Ändra mål** visar WattNavs lokala utkast igen; **Bekräfta laddmål** ersätter
det bekräftade målet. Med valt Easee-pilotläge kan oförändrad pilot och
förenlig status fortsätta bära ett bekräftat mål under en obruten anslutning.
Kortet visar **Anslutning: Inkopplad** när WattNav fortfarande bedömer
anslutningen som giltig för den aktuella tilldelningen. Det gäller även om
planen saknar tilldelade laddkvartar eller **Faktisk laddeffekt** visas som
**Okänd** när effektvärdet saknas eller är otillgängligt. En äldre känd status,
effekt, sessionsenergi eller SOC visas direkt utan åldersetikett; saknat
tidigare statusvärde visas som **Status okänd**. En ny giltig statusrapport
uppdaterar kortet automatiskt. Källornas observationstid, datakvalitet och
tekniska tillstånd finns kvar i WattNavs **Diagnostik**-vy, inte på
standardvyn eller dess hjälptips. Tio minuter
är gränsen för att kalla live-anslutning/status/effekt aktuell, inte en spärr
mot att skapa en lokal simulering. Saknade eller ogiltiga data förblir okända.
En rapporterad urkoppling visas som **Urkopplad** när observationen är aktuell;
en gammal status ger inte bevis om anslutningen nu. Planen är fortfarande bara
simulerad och är inte i sig ett laddkommando. Separat opt-in Easee-styrning
följer planen via ägarens valda HA-åtgärder enligt begränsningarna i
[styrningsguiden](ev-advisory-sv.md#valfri-opt-in-startstopp-för-easee-v042).
Under **Byter fordon …** visas **Okänd** för
anslutningen medan kortet väntar på bekräftelsen av bilbytet.
**Ta bort mål** tar bara bort WattNavs lokala mål. Faktisk rapporterad
laddning och simulerad plan hålls isär.

Från v0.3.14 läser kortet anslutningsbeskedet från den publicerade binärsensorn
**Bil ansluten till laddbox**. Dashboarden och sensorn visar därmed samma
backendbeslut. Planändringar och bilbyten räknas om även utan en ny
Easee-observation; när planeringsposten avlastas eller laddas om tas den gamla
lyssnaren bort och en ny ansluts. Faktisk laddeffekt kommer fortsatt från en
separat observation och hålls åtskild från anslutningsbeskedet.

Vid Home Assistant-uppdateringar behåller korten sitt DOM när deras beroende-
entiteter inte ändrats. Under redigering bevaras utkast, fokus, markörposition,
öppnade detaljer och kvartstabellens scrollposition. Utkast är bundna till
laddboxens tilldelnings-ID och generation och kasseras vid bilbyte. Inmatning
valideras mot entitetens gränser; nekade eller misslyckade tjänsteanrop lämnar
redigeringsläget öppet.

Dashboarden skickar fordonsbundna skrivningar genom WattNav-tjänsten
`wattnav.apply_ev_control`, med tilldelnings-ID och generation från när
åtgärden började. Backend verifierar token när den behandlar tjänsten, även om
anropet köat under ett bilbyte. Tjänsten slår endast upp WattNav:s egna
registrerade planeringskontroller och avvisar okända entity-ID:n; den kan inte
dirigera om åtgärder till externa integrationer. HA:s vanliga entity-tjänster
finns kvar för native-gränssnitt och använder fortfarande respektive entitets
ordinarie validering. Den anpassade tjänsten kontrollerar även Home Assistants
`POLICY_CONTROL` för exakt den WattNav-entitet som ska ändras.

Individuell planstatus kommer från respektive bekräftat laddmål, inte från den
globala planstatusen. En delvis genomförbar plan visar planerad AC-energi,
kvarvarande oplanerat behov, kostnad för planerade perioder och sista planerade
period. Den tiden märks inte som färdigtid för hela målet. Ingen säker orsak,
kostnad, tid eller energi hittas på när backend saknar underlag. Planperioder i
laddboxkortet och i planeringsgrafen är alltid simulerade; endast tillförlitligt
rapporterad SOC kan visa att målet redan är uppnått.

Planeringsgrafens prisstaplar visar priset i öre/kWh för varje 15-minuterskvart;
markeringarna på raderna under grafen visar simulerade laddperioder för
respektive fordon. Streckade markeringar betyder att prisdata saknas, inte att
priset är noll. Tidsaxeln följer Home Assistants konfigurerade tidszon och
kvartstabellen visar exakta lokala start- och sluttider. Grafen skiljer fordon
med text utöver färg. Den visar varken faktisk laddeffekt eller Lastvaktens
lediga kapacitet. Separat opt-in styrning kan agera på planperioder enligt
styrningsguidens återkopplings- och avstängningsregler. Fordonsprofiler är
separata från laddboxens simulerade gräns.
Lastvaktens L1/L2/L3, import och export är observationer. Fasstaplarna använder
alltid en fast visningsskala på 25 A, så deras längd jämförs på samma sätt som
ett vanligt `bar-card` med `max: 25`; den rapporterade maxströmmen kan inte
ändra skalan. Stapelskalan är endast visuell och säger inget om tillgänglig
laddström eller ledig kapacitet. En eventuell rapporterad maxström visas
separat. Saknade eller ogiltiga fasvärden visas som okända och inte som noll;
äldre kända värden visas utan färskhetsmärkning, med källdetaljer i Diagnostik.
Fasströmmar och import/export kommer från separata HA-entiteter och kan ha
olika rapporteringstider; de ska därför inte läsas som en garanterat synkron
mätbild eller räknas av mot varandra. Etiketter, värden, fasnamn och staplar är
synliga även när hjälptipsen inte är öppna. Hjälptips förklarar skalan, inte
observationstid eller källkvalitet. De tekniska uppgifterna finns i
**Diagnostik**; rapporterad maxström visas som ett separat värde. En mappad källa visar `ha_observed_at`
eller `observed_at` när attributet finns. Utan sådant attribut är källtiden
okänd; HA:s `last_updated` används inte som bevis för när källmätningen gjordes.

De genererade Sections-vyerna reserverar tre vykolumner för översikt, planering
och diagnostik. Home Assistant ger varje vykolumn 12 interna rutnätskolumner,
så en sektion som spänner över tre vykolumner kan få 36 rutnätskolumner. Kortets
standard på 12 kan då fylla en tredjedel av sektionen. Planerings- och
diagnostikkorten anger därför `grid_options.columns: "full"` för att fylla
sektionens aktuella bredd även när layouten anpassas till skärmen.
Laddboxsektionerna använder HA:s responsiva omflöde och fordonsprofilernas
kolumner följer samma vybredd. Vid tilldelningsbyte visas
fordonsbundna SOC-, mål-, strategi- och profilvärden först när entiteternas
`wattnav_assignment_id` och `wattnav_assignment_generation` matchar väljaren.
Faktisk status, anslutning, effekt och sessionsenergi från laddboxen ligger
kvar under övergången. Bekräftelsefel med känd valideringsorsak får lokaliserad
återkoppling; okända fel behåller ett generiskt meddelande.

Detta layoutkontrakt testas mot den faktiska genererade dashboardkonfigurationen
och en syntetisk browser-fixture. Se även HA:s
[custom-card Sections-sizing-kontrakt](https://contributors.home-assistant.io/frontend/custom-ui/card/).
En befintlig sparad dashboard kan behålla sitt kortstorleksval tills kortet
återställs till full bredd eller dashboarden genereras på nytt. Ändringen
skriver inte över användarägda dashboards. Browser-fixturen är inte en körning
i Home Assistant; faktisk Sections-rendering och miljöberoenden återstår att
verifiera där.

En laddbox kan visas även när vissa WattNav-entiteter saknas eller är
inaktiverade. Varje kontroll byggs bara när dess entitet kan identifieras och
läsas; exempelvis visas deadline endast för strategin "Färdig senast" och
borttagning av laddmål endast när HA rapporterar WattNav-knappen tillgänglig.
Tilldelningsväljaren är den befintliga WattNav-entiteten och behåller alla
fordonsval och den atomiska bytesfunktionen.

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
kringgå användarbehörigheter. Det autentiserade WebSocket-kommandot använder
HA:s entity-level `POLICY_READ` för aktuell användare, även för administratörer.
Entiteter med nekad eller okänd behörighet, registerposter som inte tillhör
den matchade WattNav-konfigurationsposten och poster som inte är laddade tas
bort från mappningen. Om ingen läsbar WattNav-entitet finns nekas kommandot.
Home Assistant tillämpar behörighet per entitet, inte per attribut; användare
som får läsa en planentitet kan fortfarande läsa dess attribut enligt HA:s
normala modell.

Diagnostik skiljer mellan senaste källkontroll, faktisk mättid och HA:s
observationstid, samt visar tidsstämpelkälla och datakvalitet där befintliga
entiteter tillhandahåller dem. En genomförd kontroll betyder inte att mätvärdet
är färskt. Saknade eller gamla data märks som saknade/inaktuella och beskrivs
inte som aktuella.

## Ikon

`wattnav:compass` registreras via HA:s dokumenterade `window.customIconsets`
gränssnitt och föreslås när en ny dashboard skapas. Den paketerade pathen har
vända delbanor för negativ blixt enligt HA:s path-fyllning; centrumpricken och
väderstrecken förblir monokroma. HA tillåter ett anpassat
ikonvärde i dashboardens ikonfält, även om HA:s sökbara ikonlista inte
publicerar ett dokumenterat kontrakt för egna ikonset. Om ikonen inte renderas
tillförlitligt i den aktuella HA-versionen, välj `mdi:compass`. En redan skapad
dashboard eller användarvald ikon ändras inte vid uppdatering.

## Befintlig dashboard från v0.3.3/v0.3.4

WattNav upptäcker, ändrar eller skriver inte över tidigare YAML-/manuellt
importerade dashboards. De behandlas som användarägda. Skapa en ny dashboard
med en ledig URL om den gamla finns kvar. Ta inte bort eller redigera den gamla
om du vill behålla dess innehåll. WattNav raderar aldrig andra dashboards och
ändrar inte deras namn, URL, ikon, ordning eller sidomenyinställningar.

## Tidsväljare för Klar senast

Tidsväljaren öppnas inne i laddboxens kort. Timmen kan stegas framåt/bakåt
med knappar eller piltangenter och går runt mellan 23 och 00. Minuter väljs
i 15-minuterssteg (00, 15, 30 eller 45). Tiden är lokal och tolkas inom de
närmaste 24 timmarna. Ett tidigare sparat klockslag som inte ligger på ett
kvartssteg avrundas bara i den öppnade väljaren; värdet skickas inte förrän
ägaren väljer att använda tiden. Avbryt ändrar eller skickar inget.

## Felsökning och återställning

- Från 0.3.13 undantar WattNav kvartstidslinjen från Home Assistants Recorder
  för att långa planer ska rymmas i historiken med sina övriga attribut.
  Grafen och kvartstabellen läser hela den aktuella tidslinjen direkt från
  planen. Se [planens attribut](ev-advisory-sv.md#läs-planen).

- Om WattNav inte visas bland Community dashboards: kontrollera att minst en
  WattNav-post är laddad. Följ annars instruktionen [Efter uppdatering i
  installationsguiden](installation-sv.md#efter-uppdatering); starta om HA om
  den nya integrationsversionen inte har laddats.
- En laddbox visas så länge minst en entitet som hör till dess laddade
  WattNav-konfigurationspost är läsbar. Saknade kontroller utelämnas; kontrollera
  att posten är laddad och att relevanta entiteter är aktiva. Namnändrade
  entity_id hanteras via unique_id i registret.
- Om planeringspost eller Lastvakt saknas utelämnas motsvarande mappning och
  värden. Strategin visar inte falska nollor.
- För återställning, ta bort den skapade dashboarden själv från HA:s
  dashboardinställningar. WattNav avinstalleras inte automatiskt någon
  användardashboard. En dashboard som tagits över manuellt återställs via HA:s
  egen dashboardeditor eller en HA-backup.
- Om `wattnav:compass` inte visas i sidomenyn eller ikonfältet, välj den
  dokumenterade reserven `mdi:compass`; spara endast den ikon du själv väljer.
- För återgång från v0.4.2: slå först av **Automatisk Easee-styrning** enligt
  [styrningsguiden](ev-advisory-sv.md#valfri-opt-in-startstopp-för-easee-v042),
  välj sedan föregående godkända WattNav-version via
  Marketplace, starta om HA och hårdladda webbläsaren. Ändra inte `.storage`
  eller `configuration.yaml`. Strategisk dashboarddata ägs av HA/användaren och
  lämnas kvar; radera eller ändra den endast i HA:s UI.

## CLI-verktyg

Det äldre verktyget finns kvar för offline-/utvecklingsbruk och använder samma
paketerade generator; det är inte nödvändigt för normal installation:

```sh
python3 tools/render_dashboard.py --config /private/local/wattnav-dashboard-map.json --output /private/local/wattnav-dashboard.json
```

Entity-map ska endast innehålla syntetiska ID:n i repo. Lokala mappar och
genererad data med privata entity_id:n får inte checkas in eller delas.

## Verifieringsstatus

Browser-regressionerna använder syntetiska HA-tillstånd i Chromium. Den lokala
körningen täcker en realistisk treboxarsvy vid 390/768/1280/1920 px i ljust och
mörkt tema. Ett separat sju-boxars tillståndsprov omfattar urkopplad, gästbil,
schemalagd väntan, faktisk laddning, paus, uppnått mål, fel, partiell plan och
saknad SOC. Tester omfattar även negativt pris/prisglapp, layout, tangentbord,
fokus, tjänstefel, uppdatering under redigering, fördröjt fordonsbyte med
urkoppling under väntan samt ikoner i 16/24/48 px. Skärmbilderna kommer från
Chromium. De åtta treboxarsbilderna nedan är **föreslagna visuella baslinjer för ägargranskning**,
inte slutligt ägargodkända bilder:

| Bredd | Ljust | Mörkt |
|---:|---|---|
| 390 px | [bild](../images/wattnav-v0.3.6/390-light.png) | [bild](../images/wattnav-v0.3.6/390-dark.png) |
| 768 px | [bild](../images/wattnav-v0.3.6/768-light.png) | [bild](../images/wattnav-v0.3.6/768-dark.png) |
| 1280 px | [bild](../images/wattnav-v0.3.6/1280-light.png) | [bild](../images/wattnav-v0.3.6/1280-dark.png) |
| 1920 px | [bild](../images/wattnav-v0.3.6/1920-light.png) | [bild](../images/wattnav-v0.3.6/1920-dark.png) |

Den bredare tillståndsbilden finns [här](../images/wattnav-v0.3.6/states-1280-light.png), och den fullbredda mobila deadlinekontrollen [här](../images/wattnav-v0.3.6/charger-deadline-390.png). Bilderna är syntetiska browser-fixtures och bevisar inte placeringen i Home Assistants Sections-vy. För att avsiktligt uppdatera referenser: installera låsta beroenden
med `npm ci`, kör `npm run test:frontend -- --update-snapshots`, granska alla
ändrade PNG visuellt och inkludera dem i PR-granskningen. CI uppdaterar aldrig
referensbilder automatiskt.

Generator- och registryadaptertester använder syntetiska data/mocks. Browser-
regressionerna är inte samma evidens som installation och rendering i isolerad
Home Assistant eller fältverifiering hos ägaren. Dessa senare evidensklasser är
NOT RUN. Genererad dashboard-JSON och gröna Python-tester bevisar inte faktisk
HA-installation.
