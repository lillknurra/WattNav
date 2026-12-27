# WattNav EV-dashboard (v0.3.3)

Dashboarden använder endast Home Assistants inbyggda `sections`, `grid`,
`entities`, `conditional` och `markdown`-kort. Den kräver inga HACS-kort.
Alla kontroller ändrar WattNavs lokala simuleringsinställningar; de kan inte
starta/stoppa laddning eller ändra Easee, bil, växelriktare, batteri eller
Lastvakt.

## Kontroller och tilldelning

Varje laddbox behåller sin egen dashboardsektion. Tilldelningsmenyn visar alla
aktiva WattNav-fordon, även när de redan är tilldelade, plus gästbil och ej
tilldelad. Om en känd bil väljs på en annan laddbox byter WattNav tilldelning
atomiskt. Om den flyttas till en tom/gästladdbox flyttas den från tidigare
laddbox och den gamla platsen blir otilldelad. Fysiska egenskaper tillhör
laddboxen; fordonsprofilen följer bilens lokala config-entry. Tilldelningen är
alltid manuellt vald och bevisar inte vilken bil som är fysiskt ansluten.

Målreglage ändrar endast ett tillfälligt utkast. **Bekräfta eller förnya** är
den enda åtgärd som lagrar ett aktivt laddmål, efter ny kontroll av anslutning,
tilldelning, SOC-kvalitet, laddgräns, effekt och deadline. **Spara fordonsprofil**
lagrar endast kända fordons inställningar; manuell SOC och gästbilens
sessionsbehov sparas inte som profil. Vid byte av laddbox ogiltigförklaras
utkastets generation och det gamla laddmålet kan inte återanvändas. En gammal
bekräftelse återaktiveras inte efter omstart eller frånkoppling.

Strategier:

- **Ekonomisk** maximerar möjlig energi inom kända intervall och vald horisont,
  därefter minimerar den kostnaden. Ingen deadline krävs.
- **Färdig senast** kräver lokal datum/tid och maximerar obligatorisk leverans
  före den tiden; eventuell brist redovisas.
- **Snarast möjligt** levererar så mycket energi som möjligt tidigt. Först
  skyddas obligatorisk leverans, därefter prioriteras ASAP-energi, därefter
  ekonomisk energi; tidigast möjliga ASAP-fördelning väljs innan kostnaden
  minimeras. Ordningen är deterministisk.

Kostnaden är spot- eller marginal inköpskostnad enligt `price_basis`, inte en
komplett elräkning. Saknade priser visas som saknade och används inte som noll.
Lastvaktens mätvärden och faktisk EV-effekt visas som observationer; de påverkar
inte simuleringsbudgeten. Equalizer-strömgräns är inte tillgänglig kapacitet.

## Skapa Lovelace-dashboard

1. Lägg till WattNavs nya version och starta om Home Assistant. Verifiera att
   EV-planeringsposten och minst en Easee-post finns.
2. Skapa en **lokal** JSON-karta över entity_id:n via HA:s entitetsregister/UI.
   Använd [exempelkartan](../examples/dashboard-entity-map.example.json) som
   schema och fyll i alla entiteter som genererats på just din installation.
   Ange även `charger_id`, WattNav-konfigurationspostens ID för laddboxen, så
   kan sammanfattningen koppla planaliaset till rätt laddboxnamn. ID:t ska
   stanna i den lokala kartan och den lokalt genererade dashboarden.
   Den faktiska filen kan innehålla privata entity_id:n och får inte checkas in,
   bifogas publikt eller laddas upp till GitHub.
3. Lägg till en laddboxsektion per aktiv Easee-laddbox. Fälten `assignment`
   och `assignment_status` är två olika entiteter: väljaren är skrivbar endast
   för WattNav-tilldelningen; status visar `known`, `guest` eller `unassigned`.
   `assigned_soc` är WattNavs färska/estimerade rapporterade SOC med
   kvalitets- och tidsattribut. För okänd kvalitet blockeras inte presentation
   av observationstid; värdet får inte tolkas som ny fysisk mättid.
4. Kör lokalt, från repo-roten:

   ```sh
   python3 tools/render_dashboard.py --config /private/local/wattnav-dashboard-map.json --output /private/local/wattnav-dashboard.yaml
   ```

   Byt sökvägarna till de lokala filerna. Generatorn skriver JSON-syntax, som
   är giltig YAML, och avvisar ogiltiga entity_id:n. Utdata innehåller en
   responsiv huvudvy (högst tre kolumner) i ordningen gemensam energiöversikt,
   laddboxkort och sammanfattning per laddbox. Kvartstabellen ligger i en egen
   vy och avancerade fordonsprofiler i ytterligare en vy. Granska innan import
   till HA:s dashboard-YAML-läge.
5. Efter tillägg/borttagning av laddboxar, uppdatera den lokala kartan och
   rendera dashboarden igen. Inga användarunika ID:n ingår i denna repo-mall.

Fältens exakta entity_id beror på HA:s entity registry och eventuella tidigare
namnändringar; generatorn förutsätter därför en lokal mappning i stället för
att hårdkoda en användares tre laddboxar. Native HA-gränssnitt kan inte
repetera ett okänt antal entitetskort i en enda YAML-rad, så mallen genererar
en sektion per mappad laddbox. Sammanfattningen mappar det anonyma planaliaset
via laddboxens lokala config-entry-ID till dess läsbara namn. Kvartstabellen
visar gemensam 15-minutersaxel, pris och simulerad energi per anonym EV-alias.
Faktisk laddeffekt hålls separat.

Den faktiska UI-renderingen, entity registry-matchningen och mobilvyn behöver
fortfarande verifieras i WN-03 på ägarens Home Assistant. Denna lokala
generator och syntetiska tester är inte live-HA-bevis.
