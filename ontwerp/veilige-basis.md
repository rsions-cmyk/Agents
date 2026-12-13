# attaché als veilige basis voor automatisering en agents

Richtlijn voor elke uitbreiding. Stap 3 uit de volgorde onderaan (regel 3, met nieuwsbrieven archiveren) is gebouwd op 13 december 2026, de andere stappen nog niet. Op den duur moet attaché een veilige basis zijn voor meer automatisering en voor agents zoals Claude Code of Hermes. Dit document legt de regels vast waaraan elke uitbreiding moet voldoen. Hoort bij `leren-van-wijzigingen.md` en `chat-over-concept.md`.

## Waarom regels vooraf

Elke nieuwe automatisering voegt een uitzondering toe. Zonder vaste regels verdwijnen de garanties die je nu hebt stap voor stap, telkens met een goede reden. Een nieuwe functie wordt daarom getoetst aan dit document. Als een functie niet aan deze regels voldoet, passen we de functie aan en blijven de regels zoals ze zijn.

## Wat er al is

- **Claude zonder tools.** attaché roept Claude aan met `--tools ""`, zonder MCP-servers (`--disallowedTools "mcp__*"`, `--strict-mcp-config`) en zonder bewaarde sessie. Claude levert alleen tekst in een vast schema (`--json-schema`), en de app controleert die tekst. Een opdracht die in een mail verstopt zit, kan Claude daardoor niets laten uitvoeren.
- **Kaders in de mail onschadelijk.** attaché zet tekst van buiten tussen vaste tags, zoals `<email>`. Tekst in een mail die op zo'n tag lijkt, wordt onschadelijk gemaakt, zodat een mail niet uit zijn kader kan breken. Antwoorden van anderen in een gesprek gebruikt Claude alleen als voorbeeld van stijl.
- **Anonimiseren.** Studentnummers en IBAN's worden codes voordat iets naar Claude gaat, en de app zet ze daarna terug.
- **Privé-afzenders.** Mail van afzenders onder `nooit_naar_claude` gaat nooit naar Claude.
- **Verzenden.** attaché verstuurt alleen na een bevestigde klik in de app. De automatische rondes kunnen niet verzenden. Met Reply in Mail verstuur je zelf vanuit Apple Mail.
- **Terugdraaien.** Done, Dismiss en verplaatsen hebben Undo.
- **Logboek.** De tabel `log` houdt bij wat er met elke mail is gebeurd.
- **Automatische acties.** Nieuwsbrieven archiveren van afzenders die jij bevestigde, met een logboek in de app, Undo, een daglimiet en een schakelaar (regel 3).
- **Server.** De app is alleen bereikbaar op 127.0.0.1, dus alleen vanaf je eigen Mac. Elk verzoek moet een sessiesleutel meesturen, de server weigert een onbekend adres (tegen DNS-rebinding) en een POST van een andere website.

## Regel 1: lezen en handelen gescheiden

Het model dat mail leest, krijgt nooit tools. Handelen gebeurt alleen via een kleine lijst acties van attaché zelf. Elke actie heeft een vast niveau. Jij stelt dat niveau in, in `config.yaml` of onder Settings. Een agent of een model kan het niet veranderen.

| Niveau | Wat | Voorbeelden |
|---|---|---|
| Automatisch | Blijft binnen je Mac en is terug te draaien | sorteren, een project kiezen, archiveren met Undo, een taak in Planning zetten, een concept klaarzetten |
| Voorstel | Komt bij een ander terecht of legt je ergens op vast | een antwoord, een uitnodiging accepteren of afwijzen, een afspraak met anderen, een taak met een deadline voor iemand anders |
| Nooit | Niet terug te draaien, of buiten jouw controle | zelf verzenden, doorsturen naar een extern adres, bijlagen delen, definitief verwijderen, veiligheidsinstellingen wijzigen |

Een voorstel komt in To do en wacht op jouw klik.

## Regel 2: wat uit een mail komt, is niet te vertrouwen

Komt een gegeven van een actie uit een mail, dan wordt die actie altijd een voorstel, ook als de actie zelf automatisch mag. Dat geldt voor een e-mailadres, een link, een bedrag, een rekeningnummer en een datum voor een afspraak met anderen. Een mail die om een nieuw rekeningnummer vraagt, kan zo nooit automatisch iets in gang zetten.

## Regel 3: zichtbaar en terug te draaien

- Elke automatische actie komt in een logboek dat je in de app kunt lezen, met de vraag "wat heeft attaché vandaag gedaan" als uitgangspunt, en met Undo bij elke actie.
- Er komt een daglimiet van 50 automatische acties. Wordt die overschreden, dan stopt de automatisering voor die dag en meldt attaché dat.
- Onder Settings komt één schakelaar die alle automatisering stopt. Wat je zelf doet in de app blijft werken.

Gebouwd op 13 december 2026. Elke automatische actie komt in de tabel `auto_acties`. Het venster Automatic actions toont vandaag en de twee weken ervoor, met Undo, en opent vanuit Tidy up en vanuit Settings. De daglimiet telt ook acties die je met Undo terugdraaide. De schakelaar heet Allow automatic actions en stopt alles wat in dat logboek komt. Sorteren valt er niet onder, want dat verplaatst geen mail. Archiveren na een antwoord valt er ook niet onder, want dat volgt op je eigen klik en heeft een eigen instelling (`opbergen_na_afhandelen`).

## Regel 4: één ingang voor agents

Een agent werkt nooit rechtstreeks met Mail of de Agenda. Hij komt binnen via een eigen ingang van attaché, bijvoorbeeld een MCP-server.

- De ingang heeft een eigen sleutel, los van de sleutel van de app.
- De ingang kent alleen de automatische acties en voorstellen. Een verzendactie bestaat er niet.
- De ingang geeft alleen de gegevens die een taak nodig heeft. Mail van privé-afzenders blijft erbuiten, en studentnummers en IBAN's blijven codes.
- Alles wat een agent doet, komt in hetzelfde logboek, met de naam van de agent erbij.
- Bij elk voorstel van een agent toont attaché welke agent het deed en waarom, in één zin van de agent zelf (besloten op 28 november 2026). Die zin is informatie voor jou. attaché voert er niets op uit.

Zo kan een agent zoals Hermes of Claude Code later op attaché werken, maar nooit naast attaché op je inbox.

## Regel 5: zuinig met gegevens

- Elk model krijgt alleen wat het voor die ene taak nodig heeft.
- Er komt geen geheugen over personen. Regels en voorkeuren gaan over je stijl en je besluiten, niet over studenten of collega's (zie `leren-van-wijzigingen.md`).
- Voor gevoelige mail kan een lokaal model het werk doen.
- Een nieuwe clouddienst komt er pas bij nadat de privacyfunctionaris die heeft goedgekeurd.

## Bekend gat

De server maakt geen onderscheid tussen jou en een programma op je Mac. De sessiesleutel staat in de pagina, dus elk programma op je Mac kan hem ophalen en de verzendactie aanroepen. De twee klikken voor Send zitten in de app en niet in de server. Zolang er geen agents op je Mac werken, is dat geen probleem. Voordat er een agent op je Mac komt, moet de ingang uit regel 4 er zijn.

## Grens die attaché niet kan bewaken

Een agent met toegang tot de terminal op je Mac kan via AppleScript om attaché heen Mail bedienen. attaché is dus alleen een veilige basis als agents geen terminal gebruiken met toestemming om Mail te bedienen. Die toestemming beheer je in macOS onder Systeeminstellingen, Privacy en beveiliging, Automatisering. Kijk daar na of er een app bij is gekomen die Mail mag bedienen, voordat je een agent op je Mac zet.

## Eerste automatische actie: nieuwsbrieven archiveren

Besloten op 28 november 2026. Deze actie past bij regel 1. Ze blijft binnen Mail, ze is terug te draaien en er gaat niets naar buiten. Claude komt er niet aan te pas, want nieuwsbrieven gaan nu al niet naar Claude (`nieuwsbrieven_overslaan`).

**Het risico.** attaché herkent een nieuwsbrief aan de mail zelf, aan een afmeldlink of een markering als bulkmail. Die kenmerken kan elke afzender toevoegen. Ook mail die ertoe doet heeft soms een afmeldlink, bijvoorbeeld meldingen uit Brightspace of reviewverzoeken uit een systeem van een tijdschrift. Archiveren op alleen die kenmerken zou zulke mail ongezien wegzetten.

**Daarom alleen afzenders die jij hebt bevestigd.**

1. Tijdens de twee weken meten telt attaché per afzender hoe vaak je zijn mail in Tidy up archiveert zonder hem te openen.
2. Na drie keer (besloten op 28 november 2026) stelt attaché voor om mail van die afzender voortaan automatisch te archiveren. Je kiest Ja of Nee. In Tidy up kun je bij een afzender ook zelf Always archive kiezen.
3. attaché archiveert een mail alleen automatisch als de afzender op die lijst staat en de mail ook als nieuwsbrief herkend is. Beide voorwaarden moeten kloppen.

**Uitzonderingen.** Mail van een belangrijke afzender wordt nooit automatisch gearchiveerd, en ook een antwoord op een mail die je zelf hebt gestuurd niet.

**Wanneer.** In de vaste rondes (07:45, 12:45 en 16:15), tegelijk met het sorteren.

**Ongelezen.** attaché laat een automatisch gearchiveerde nieuwsbrief ongelezen (besloten op 28 november 2026). In het archief zie je dan nog welke je niet hebt gelezen.

**Zichtbaar.** Bovenaan Tidy up staat "Archived automatically today", met het aantal. Die regel opent de lijst. Bij elke mail staan Undo (terug naar de inbox) en Stop for this sender. Elke actie komt in het logboek.

**Grenzen.** De daglimiet van 50 acties geldt ook hier. Wordt die overschreden, dan stopt het archiveren voor die dag en meldt attaché dat. Onder Settings staat de schakelaar Archive newsletters automatically. Die staat uit tot je hem zelf aanzet.

**Gebouwd** op 13 december 2026, in `mailagent/automatisch.py`. Ongeopend betekent hier dat je de mail niet in attaché opende. attaché ziet niet of je hem in Mail las. Het tellen gebruikt wat attaché al bewaarde, dus mail die je in de meetperiode ongelezen archiveerde, telt mee. Voor mail van vóór deze versie herkent attaché een nieuwsbrief aan de reden die het noteerde bij het overslaan. De bulkmarkering zelf bewaart attaché pas vanaf deze versie.

**Bouwen.** Samen met het logboek, de daglimiet en de schakelaar uit regel 3, want zonder die drie mag er niets automatisch gebeuren. Deze actie is klein en scheelt elke dag tijd. Daarom kan ze direct na de twee weken meten komen, vóór het leren van je wijzigingen. Het tellen uit stap 1 kan al in de meetperiode beginnen, want dat verandert niets aan je mail.

## Volgorde

1. De test op de Mac (zondag 29 november 2026).
2. Twee weken meten (`leren-van-wijzigingen.md`, stap 1), en tellen welke afzenders je ongelezen archiveert.
3. Het logboek in de app, de daglimiet en de schakelaar (regel 3), met nieuwsbrieven archiveren als eerste automatische actie. Gebouwd op 13 december 2026.
4. Leren van je wijzigingen, en eventueel de chat over het concept.
5. De ingang voor agents (regel 4), met de oplossing voor het bekende gat.
