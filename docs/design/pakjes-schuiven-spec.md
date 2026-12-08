# Pakjes schuiven / Parcel Push — implementatiespecificatie v1

**Status:** geïmplementeerd; zie de [spelpagina](../games/pakjes.md). Deze specificatie bewaart de ontwerpafspraken en de bronborden van v1. De latere uitbreidingen met willekeurige Pittig-borden en de postbode in plaats van het karretje staan op de spelpagina.

## 1. Wat je speelt

Bestuur een postkarretje in een klein magazijn. Duw elk pakje op een aflevervak. Je kunt één pakje tegelijk duwen, niet trekken. Op een eenvoudig bord volstaat één duw; op een pittig bord moet je ruimte vrijhouden en soms een afgeleverd pakje weer verplaatsen. Geen klok, strafpunten, levens, stem of automatische beweging.

| Onderdeel | Afspraak |
| --- | --- |
| Naam en plaats | **Pakjes schuiven** / **Parcel Push**, id `pakjes`, groep `puzzles` (Puzzels). |
| Doelgroep | Kinderen én volwassenen; kies op moeilijkheid, niet op leeftijd. Eigen rustige vormgeving, geen kleutertaal in de speltekst. |
| Rustig / Easy (`t1`) | Zes gratis puzzels met één of twee pakjes. Leer duwen, omlopen en twee vakken vrijhouden. |
| Slim / Tricky (`t2`) | Zes puzzels in de volledige versie. Twee of drie pakjes, krappe doorgangen en volgorde. |
| Pittig / Tough (`t3`) | Zes puzzels in de volledige versie. Drie of vier pakjes, gedeelde doorgangen en tijdelijke parkeerplekken. |
| Niet in v1 | Willekeurige of dagelijkse borden, levelbouwer, online ranglijst, spelen op tijd, meerdere spelers of bewaren van een onaf bord na herladen. |

## 2. Bordregels en bediening

Het rechthoekige bord bevat muren en begaanbare tegels, waarvan een aantal aflevervakken. Buiten het bord telt als muur. Er is één karretje; alle pakjes zijn gelijkwaardig en er zijn evenveel pakjes als vakken. Een vak is gewone begaanbare vloer: het karretje mag er ook op staan. Het telt alleen als afgeleverd wanneer er een pakje op staat. Een afgeleverd pakje blijft duwbaar; het vak wordt weer leeg als het pakje weggaat.

| Invoer of gebeurtenis | Uitkomst |
| --- | --- |
| Stap omhoog, rechts, omlaag of links | Als de buur leeg en begaanbaar is, verplaats alleen het karretje één vak. Geen diagonalen of doorspringen aan een rijrand. |
| Stap tegen een pakje | Als het vak direct achter het pakje leeg en begaanbaar is, verplaats het pakje één vak en het karretje naar de vrijgekomen plek. Dit is één duw. |
| Stap tegen muur, bordrand of twee pakjes op rij | Verander niets. Geen zet in de geschiedenis, geen straf en geen geluid dat een fout signaleert. |
| Alle aflevervakken bezet na een duw | Puzzel direct geslaagd. Er is geen extra bevestiging, geen specifiek pakje per vak en geen voorgeschreven route. |
| Duw terug / Undo push | Herstel het bord én de plek van het karretje van direct vóór de laatste geslaagde duw. Eventueel rondlopen na die duw vervalt. Geen duwen meer om terug te nemen: knop inactief. |
| Opnieuw / Restart | Zet dezelfde puzzel terug naar de beginopstelling, inclusief karretje, en wis duwgeschiedenis, hint en herstelmelding. Als er duwen zijn om terug te nemen: bevestigingskaart met *Annuleren* eerst en gefocust; anders direct. Annuleren bewaart het bord. |

**Drie gelijkwaardige inputs.** Een pijlenkruis met echte, benoemde knoppen; de fysieke pijltjestoetsen als het bord of een richtingsknop focus heeft; en een veeg op het bord. Een knop, toetsdruk of veeg geeft hoogstens één stap; ingedrukt houden, toetsherhaling, een lange veeg of het slepen van een los pakje geeft geen extra stappen. Een tik op het bord verplaatst niets. Vang pijltjestoetsen alleen af tijdens spelen met die focus, nooit op een andere knop, een kaart of de levellijst. Enter/spatie op een echte knop blijft werken.

**Veeg.** Eén actieve primaire pointer. Een veeg begint op het bord en telt pas bij loslaten: kies de richting van de grootste absolute afwijking vanaf het startpunt, horizontaal bij gelijkstand, minimum 20 CSS-px op de gekozen as. Gebruik pointer capture en `touch-action: none` op het bord. `pointercancel`, verloren capture vóór loslaten, navigeren en naar de achtergrond gaan annuleren de veeg. Er is geen actie op pointermove en een vervolklik telt niet alsnog als zet. Verifieer expliciet dat een echte tik op een pijl direct ná een veeg wel werkt; neem indien nodig het pointerup/klikpatroon van [Winkeltje](../games/winkel.md) over, inclusief losse toetsenbordklikken.

## 3. Herstel en hints

### Vastgelopen bord

Een fysiek geldige duw mag ook als hij de puzzel onoplosbaar maakt. Laat hem zien en oordeel niet over de speler. Controleer na iedere duw of het bord nog te voltooien is. Alleen lopen verandert de bereikbare regio van het karretje niet, dus ook de oplosbaarheid niet. **Noem een bord alleen vastgelopen wanneer er aantoonbaar geen oplossing meer is**, ook als er nog duwen mogelijk zijn. Herken dus meer dan een pakje in een kale hoek: ook een afgesneden doorgang of twee pakjes die elkaar blokkeren.

Sla per duw de stand direct daarvoor op, zonder limiet die vroegere duwen weggooit. Tel bij een vastgelopen bord hoeveel laatste duwen je minstens moet terugnemen tot een nog oplosbare stand. Geef *Duw terug* een blijvende, niet-knipperende markering en toon de exacte telling, ook met verminderde beweging. Rondlopen of een geblokkeerde poging wist de melding niet. Een extra geslaagde duw mag; de telling wordt dan bijgewerkt. Eén druk gaat **één duw** terug. Zodra er weer een oplossing is, verdwijnt de markering. Nooit stilzwijgend herstellen en nooit herstart verplichten.

### Hint

- Op een nog oplosbaar, onaf bord wijst *Hint* één duw aan die het minimum aantal resterende duwen met één vermindert. Zijn er meerdere, kies die waarvoor het karretje nu het minst ver hoeft te lopen zonder een ander pakje te duwen. Breek gelijkstand op bronvak in leesvolgorde en dan richting omhoog, rechts, omlaag, links.
- Markeer het pakje, de plek waar het karretje achter het pakje moet staan, en de duwrichting. Teken een rustig stippelpad naar die plek en geef de eerstvolgende richting ook in woorden; zodra het karretje goed staat, geef de duwrichting. Gebruik voor het pad kortste lopen zonder duwen, met dezelfde richtingvolgorde bij gelijkstand. Na een loopstap herbereken je alleen dit pad naar **dezelfde** aangeduide duw. De speler probeert hem zelf; er beweegt niets door *Hint* te drukken. Wis de hint na elke geslaagde duw, terugnemen of herstart.
- Op een vastgelopen bord geeft *Hint* alleen de herstelactie met de terugteltelling uit de vorige sectie. Een hint, extra duw, herstel of herstart heeft geen invloed op de beloning.

### Exacte hulp zonder zoeken in de browser

Gebruik een vooraf berekende tabel `minimum resterende duwen` per level. Geen hoekheuristiek of zoekbudget dat een onbekende toestand als onmogelijk behandelt.

1. Neem als toestandsleutel de gesorteerde posities van de pakjes en de laagste rasterindex die het karretje zonder duwen kan bereiken. Pakjes blokkeren die flood fill. Nummer de rastercellen vanaf 0 in leesvolgorde, inclusief muren. Lopen binnen één bereikbare regio verandert de sleutel niet; identieke pakjes krijgen geen apart id.
2. Verken met `tools/gen-pakjes.mjs` vanuit de beginstand **alle** bereikbare duwstanden. Een uitgaande duw is mogelijk als het karretje bij de duwplek kan komen en het bestemmingsvak vrij is. Gebruik de echte spelregels voor die overgang; na de duw staat het karretje op het oude pakjesvak. Bewaar de omgekeerde randen; stop de uitgaande verkenning bij een geslaagde stand, want het spel eindigt daar. Een omgekeerde breedtezoekactie vanaf alle gevonden winstanden geeft de exacte duwafstand voor iedere bereikbare stand die nog kan winnen. Geen bereikbare winstand is een fout van de leveltool.
3. Schrijf automatisch `web/games/pakjes/hints.js`: per level één Base64-string met op oplopende sleutel gesorteerde records van zes bytes (little-endian: `uint32` sleutel, `uint16` duwafstand). Sleutelberekening voor een bord met `N` rastercellen: begin met de laagste bereikbare index en vermenigvuldig voor elk gesorteerd pakje met `N`, tel daarna de pakjesindex op. Maximaal 48 cellen en vier pakjes, dus de sleutel past in 32 bits. `0` als gevonden afstand betekent gewonnen; een ontbrekende sleutel bij een geldige, door het spel bereikte stand betekent vastgelopen. De meegeleverde tabel is maximaal 96 KiB als bestand. `npm test` controleert dat de generator dezelfde tabel oplevert; nooit handmatig aan de tabel werken.
4. Laad de tabel als lokale module bij de eerste levelkeuze, niet als vereiste voor het tekenen van home; cache haar ook via de service worker. Open het bord pas als leesbare data voor dat level klaarstaat. Bij leesfout blijf je in het levelmenu met een korte herprobeermelding, nooit een valse vastloopmelding. Een verouderde laadactie mag geen bord openen na teruggaan of een andere levelkeuze. Tijdens spelen volstaan een kleine flood fill en tabelopzoeking. Herstel telt terug over duwsnapshots tot het eerste met een sleutel in de tabel. Een actieve hint zoekt alleen binnen de loopregio en over de mogelijke **volgende** duwen, niet door de verdere puzzel.

## 4. De 18 vaste puzzels

Dit is de bron voor `levels.js`. Gebruik geen borden van een andere uitgave. Rijen zijn gescheiden door `/`. `#` = muur, `-` = vloer, `.` = leeg aflevervak, `@` = karretje op vloer, `$` = pakje op vloer, `+` = karretje op aflevervak, `*` = pakje op aflevervak. Bordbreedte en -hoogte staan in de rijen; geen stilzwijgende padding of rotatie. **Min. duwen** is de gecontroleerde kortste oplossing vanaf de beginstand; lopen telt daarvoor niet mee. De waarde is een controle voor levelinhoud, geen spelerdoel of score.

| Level | Pakjes | Min. duwen | Bord | Bedoeling |
| --- | ---: | ---: | --- | --- |
| `t1-1` | 1 | 1 | `#####/#@$.#/#####` | Eén duw naar rechts. |
| `t1-2` | 1 | 2 | `#####/#--.#/#-$-#/#-@-#/#####` | Een bocht en omlopen; leert ook herstellen. |
| `t1-3` | 1 | 3 | `######/#--#-#/#@$#-#/#---.#/#----#/######` | Ga eerst boven het pakje staan; schuif om de muur. |
| `t1-4` | 2 | 4 | `#######/#.-.-##/#-$-$-#/#--@--#/#######` | Twee pakjes, twee vakken. |
| `t1-5` | 2 | 5 | `######/#--$+#/#-$-##/#--.-#/#----#/######` | Het karretje staat op een aflevervak; maak de doorgang vrij. |
| `t1-6` | 2 | 7 | `#######/##-----/#--#$-./#-----#/#-@-$.#/###-###` | Een pakje moet eerst van de bovenste strook af. |
| `t2-1` | 2 | 8 | `##---##/#.----#/#--#--#/@$-#---/#-.-$-#/###-###` | Draai met een pakje om de scheidingsmuur. |
| `t2-2` | 2 | 8 | `########/#@--#--#/#-$----#/#-##---#/#-.-*--#/########` | Het pakje op het aflevervak moet er tijdelijk af. |
| `t2-3` | 3 | 10 | `###--###/#------#/#-$##$-#/-----.-#/-#---#$@/---.#-.-` | Maak met het onderste pakje rechts eerst ruimte voor de doorgang. |
| `t2-4` | 3 | 12 | `#---####/#----$--/-$-#--$-/----..--/.-##--#@/######--` | Bevoorraad twee vakken naast elkaar zonder ze te blokkeren. |
| `t2-5` | 3 | 15 | `----####/-#---$@#/----#-$-/-------./#-.--#$-/##--.#--` | Gebruik de middenstrook om van duwkant te wisselen. |
| `t2-6` | 3 | 15 | `#######/#-@$.-#/#--$-.#/#-#-$-#/#.--###/#######` | Klein bord, weinig veilige uitwijkruimte. |
| `t3-1` | 3 | 18 | `##---###/-$$.-###/-#--.-.#/--$#--#-/----#--@/##----#-` | Maak ruimte onder de twee bovenste pakjes. |
| `t3-2` | 3 | 21 | `-##--.-#/-##$#---/@$------/--#---#-/#$#--##./#---.---` | Drie leveringen delen een lange middenstrook. |
| `t3-3` | 4 | 22 | `######/.#.---/-#-#$-/-$---*/-$#---/-@-#.-` | Verplaats ook het al afgeleverde pakje; gebruik de zijruimte. |
| `t3-4` | 4 | 24 | `---####/-----##/+.#--$-/#.-$#--/#-$-$--/##---.#` | Vul de linker vakken in een volgorde die toegang laat. |
| `t3-5` | 4 | 25 | `---##.--/-$$##---/-#-----#/.-$---##/-#---#@-/-#---.$.` | Verplaats het onderste pakje om uit het rechterdeel te komen. |
| `t3-6` | 4 | 29 | `----####/-$$-#.--/--#-----/-$###@--/-----.--/-#.$-#-.` | Manoeuvreer tussen smalle gangen; houd toegang tot de vakken rechts. |

**Reproduceerbare voorbeelden.** Hieronder zijn rij en kolom 1-gebaseerd en `U/R/D/L` betekenen omhoog/rechts/omlaag/links. Ook loopstappen staan in de reeks.

- `t1-1`: `R` vanuit de beginstand is direct gewonnen. `L`, `U` of `D` verandert de beginstand niet.
- `t1-2`: vanuit de start zijn `U L U R` én `L U R D R U` geldige oplossingen (elk twee duwen, vanaf een andere kant). Voor de herstelroute: `L U U R D` brengt het pakje op (4, 3) en maakt het bord onoplosbaar. `L D R` duwt het nog verder naar (4, 4), dus er zijn nog zetten, maar herstel telt nu **twee** duwen. Eén *Duw terug* geeft (4, 3) en telt **één**; nog één herstelt het pakje op (3, 3) en het karretje op (2, 3), zonder vastloopmelding. Vanaf daar wint `L D D R U L U R`.
- `t1-5`: bij de start staat het karretje op een vak maar zijn er nul pakjes afgeleverd. `L` maakt dat vak vrij; lopen van een vak af wordt niet als aflevering geteld.
- `t2-2` en `t3-3`: als het pakje dat bij de start op `*` staat nooit wordt verplaatst, is er geen oplossing. Het telt bij de start wel mee in het aantal afgeleverde pakjes.

## 5. Schermen, voortgang en pauze

1. **Home → levellijst.** Eigen pakjestegel onder Puzzels. Drie secties in volgorde Rustig, Slim, Pittig; gebruik de gedeelde `menuHead` / `menuLine` en `levelCell`. Elk level van een beschikbare moeilijkheid is meteen kiesbaar; alleen de eerste beschikbare niet-voltooide cel krijgt de volgende-levelmarkering. `foldLocked` vouwt de vergrendelde cellen aan het einde onder hun groepskoppen. Een vergrendelde keuze roept `offerUnlock` boven de lijst aan, zonder een bord te starten. Aankoop of herstel ververst de lijst. Een geïmporteerd resultaat voor een vergrendeld level blijft bewaard, maar is geen bezit of zichtbare voltooiing zolang dat level op slot zit.
2. **Intro → bord.** Bij het eerste level toont een korte uitlegkaart de stap vóór en na één duw, met het aflevervak zichtbaar. OK markeert de uitleg als gezien. *Zo speel je* op de levellijst opent dezelfde uitleg zonder een level te starten of de eerste-levelvlag te wijzigen. Terug vóór OK verlaat de intro zonder de vlag te zetten; bij *Verder spelen* verschijnt hij opnieuw. Kaarten blokkeren zetten.
3. **Spelen → pauze.** De zichtbare terugknop en Android-terug brengen je naar de levellijst. *Verder spelen* bewaart in dezelfde sessie het level, karretje, pakjes en duwgeschiedenis, ook als je naar Home gaat. Wis een nog actieve veeg en hint bij verlaten; bepaal herstel opnieuw bij hervatten. Kies je een levelcel, dan start dat level op de beginstand en vervangt het een eventueel pauzebord. Geef het bord focus bij starten en hervatten, na eventuele uitleg. Controleer bij hervatten opnieuw toegang; toon geen hervatbord achter een vergrendeling. Naar de achtergrond: annuleer invoer, stop lopende visuele of geluidseffecten en bewaar de stand in het geheugen. Voorgrond brengt geen automatische zet. Na herladen is er geen onaf bord meer.
4. **Geslaagd → winkaart.** Leg de voltooiing eenmaal vast bij de laatste geldige duw, vóór een eventuele korte animatie. Toon *Volgende*, *Nog eens* en *Levels*; geen *Volgende* na het laatste level. Na `t1-6` zonder bezit heet de hoofdactie *Meer puzzels*: open eerst de levellijst, bied dan via `offerUnlock` de volledige versie aan. Terug tijdens de afronding of op de winkaart gaat naar de lijst met resultaat behouden en zonder hervatknop. Laat een afgebroken animatie geen oude winkaart openen na navigatie. Op de voorgrond mag een al verdiende kaart alsnog verschijnen als het gewonnen bord nog actief is. Eén veeg/druk mag nooit ook een knop op de zojuist geopende kaart activeren.
5. **Overige kaarten op het bord.** OK of terug sluit *Bordoverzicht*; annuleren of terug sluit de herstartvraag zonder wijzigingen. Herstel focus naar de knop die de kaart opende. Gebruik een speleigen achteruitafhandeling als de generieke `card`-actie anders de hele puzzel zou verlaten.

**Opslag.** Via `storage.js` onder `games.pakjes`: `stars` per `t1-1` t/m `t3-6` via `recordStars(id, levelId, 3)` op winst, en `howSeen: { how: true }` via `saveGameOption` voor de bevestigde intro. De sterweergave is een voltooiingsmarkering, gelijk voor iedere oplossing; toon tijdens spelen alleen het aantal bezette vakken, geen zetten- of tijdscore. Er is geen nieuw opslagformaat of migratie. De bestaande vormen in `sanitizePayload` dragen sterren en introvlag over; onaf bord, geschiedenis en bezit reizen niet mee.

## 6. Presentatie, toegankelijkheid en tekst

- Teken een eigen rustig pakhuis van boven: vloer, voelbaar dikke wand, postkarretje en pakjes met een zichtbare band. Een leeg aflevervak is een open omlijning met een symbool; bij een pakje blijft het zichtbaar, met een vinkje als bezetmarkering. Een karretje op een vak krijgt geen vinkje. Hint, selectie en herstel zijn nooit alleen kleur. Gebruik de gedeelde Bazibo-tokens, geen extern beeld of lettertype, en geen nagebouwd bordbeeld van een bestaande uitgave.
- Houd op de breedste borden (8×6) alle cellen, voortgang en bediening gelijktijdig in beeld: staand onder het bord, op korte liggende telefoons in een zijpaneel. Bordcellen zijn niet afzonderlijk aantikbaar, het raster blijft vast en elk vak is minstens 30×30 CSS-px in de te testen vensters. Gebruik minstens 48×48 CSS-px voor alle spelknoppen en pijlen zonder overlap, liefst groter waar het past. De terugknop houdt zijn standaard 60 px. Speel zowel staand als liggend zonder zijwaarts scrollen, zoomen of slepen buiten beeld. Tekst niet afkappen, ook niet bij een meervoudige herstelmelding.
- Geef het bord één focuspunt voor de pijltjestoetsen en een toegankelijke naam. De visuele art is `aria-hidden`. Voor een niet-visuele route: noem positie van het karretje (rij/kolom), bezette vakken en wat zich in elk van de vier buurrichtingen bevindt: vrij, muur, duwbaar pakje of geblokkeerd pakje. Dit is bij het bord opvraagbare tekst, niet vier extra pijlknoppen. *Bordoverzicht* geeft de positie van het karretje en per rij in leesvolgorde de kolommen van muren, pakjes en aflevervakken, ook waar symbolen overlappen; laat een lang overzicht binnen de gedeelde kaart scrollen. De vier pijlen blijven gewone, benoemde knoppen met zichtbare focus.
- Eén `aria-live="polite"`-status meldt duw/bezorgstatus, de exacte herstelactie, een hint en voltooiing. Geef een vastloopmelding voorrang boven neutrale voortgang; overschrijf haar niet met een geblokkeerde loopstap. Meld geen detail per animatieframe. Behoud bord-/knopfocus bij zetten en geef de gedeelde kaarten hun eigen focus.
- Eventueel een korte schuifanimatie en gedeelde rustige effecten bij een duw of winst; de regels worden direct bijgewerkt, zonder wachttijd voor de volgende bewuste stap. In rust niets laten bewegen. Bij `prefers-reduced-motion` direct de nieuwe stand en dezelfde statische markers. Geluid volgt de app-instelling en is nooit nodig om te spelen.

Strings via `t()` in NL en EN, inclusief richtingen, focuslabels, rij-/kolomtekst, uitleg, bevestigingskaart en labels voor `leeg/bezet`. Gebruik bestaande gedeelde sleutels waar passend. Kernteksten:

| Situatie | Nederlands | English |
| --- | --- | --- |
| Intro | Duw elk pakje op een aflevervak. Je kunt duwen, niet trekken. | Push each parcel onto a delivery spot. You can push, but not pull. |
| Voortgang | Bezorgd: {n} van {total} | Delivered: {n} of {total} |
| Acties | Duw terug · Opnieuw · Hint · Bordoverzicht | Undo push · Restart · Hint · Board overview |
| Pauze | Verder spelen | Keep playing |
| Vast, één duw terug | Zo lukt het niet meer. Neem één duw terug. | You can’t finish from here. Undo one push. |
| Vast, meerdere duwen terug | Zo lukt het niet meer. Neem {n} duwen terug. | You can’t finish from here. Undo {n} pushes. |
| Weer oplosbaar | Je kunt weer verder. | You can finish from here again. |
| Hint, lopen | Ga {richting} om achter het pakje te komen. | Go {direction} to get behind the parcel. |
| Hint, duwen | Duw het pakje {richting}. | Push the parcel {direction}. |
| Laadfout | Dit bord kon niet laden. Probeer opnieuw. | This board couldn’t load. Try again. |
| Winst | Alles bezorgd! | All parcels delivered! |
| Winkaart | Volgende · Nog eens · Levels · Meer puzzels | Next · Play again · Levels · More puzzles |

## 7. Implementatie en acceptatie

**Bestanden en aansluiting.** Onder `web/games/pakjes/`: `meta.js` (titel, groep, gratis tier), `levels.js`, `rules.js` (pure stap, geldig duwen, winst en bereikbaarheid), `hints.js` (gegenereerd), `art.js`, `strings.js`, `pakjes.js` (controller en sessie) en `pakjes.css`. Gebruik de bestaande shell zoals bij [Limonade](../games/schenken.md): registreren in `web/js/games.js`, `web/index.html` (`screen-pakjes-menu`, `screen-pakjes`, stylesheet), `web/js/main.js` (strings, art, boot en terugafhandeling) en `web/js/back.js`. Alle releasebestanden, inclusief de lazy module, in `ASSETS` in `web/sw.js`; draai `npm run stamp`. Voeg na implementatie `docs/games/pakjes.md`, de verwijzing onder Games in `docs/README.md` en een spelrij aan de hoofd-README toe. Noteer het smoke-onderdeel in [Run and test](../how-to/run-and-test.md), niet als releasebewijs in deze spec.

**Verificatie voor oplevering:**

1. `tests/pakjes.solvable.test.js` leest alle 18 borden, vindt de bewezen minimumaantallen duwen en speelt voor ieder een route uit als **echte loopstappen en duwen** door de regelmodule tot alle vakken bezet zijn. Controleer de tabel op reproduceerbaarheid en het groottebudget. Registreer `pakjes` onder `levels` in `tests/completability.json`, niet onder `pending`; de CI-stap `--changed-from` moet het sluitende bewijs tonen.
2. Regressies voor vereiste spelregels: geen duw van twee pakjes of door een muur/rand; het karretje op `+` levert niets af; een pakje op `*` kan er weer af; niet één voorgeschreven oplossing (beide routes van `t1-2` werken); exacte terugteltelling en snapshots voor de herstelroute in §4. Controleer op minstens één echte toestand uit de pittige borden dat een hint met lopen via de aangegeven plek en daarna een duw de minimumafstand met één verlaagt en niet een onuitvoerbare stap adviseert. Gebruik geen broncode-asserties of tests die alleen mocks bevestigen.
3. Voeg `tests/smoke.py pakjes` toe én laat het onderdeel meelopen in de volledige suite. Op 390×844, echte CSP: home → gratis `t1-1` → intro → win met één echte touchveeg → opgeslagen sterren na herladen. Open `t1-2` via echte knoppen, speel de herstelroute met zichtbare telling 1 → 2 → 1 → weg; pauzeer in die route en bevestig dat bord en geschiedenis terugkomen. Verifieer een echte toetsdruk, een eerste pijltik direct na een veeg, de hintmarkeringen, een afgebroken touch die geen zet doet, en de vergrendeling via de fold plus de *Meer puzzels*-route boven de lijst. Gebruik geen testhook voor de zetten in de speelroute.
4. Controleer grootste raster, pijlen, hersteltekst, bordoverzicht en kaart bij 320×568, 390×844 (ook Engels), 568×320, 844×390, tablet en desktop. Laat levellijst en minstens één speelscherm met de axe-check meelopen, zonder nieuwe baseline. Controleer één lokale offline levelkeuze na het cachen, verminderde beweging, geen CSP-fouten en geen externe requests. Bekijk screenshots van een rustig bord, een pittig bord, herstel en winst.
5. Meld `npm test`, `node tools/check-completability.mjs`, de gerichte smoke (`uv run --with playwright python tests/smoke.py pakjes`), `npx cap sync` in de gebruikelijke omgeving, screenshotpaden en eventuele blokkades. Geen commit of release tenzij expliciet gevraagd.
