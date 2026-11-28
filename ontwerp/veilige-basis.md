# attaché als veilige basis voor automatisering en agents

Richtlijn voor later, nog niets van gebouwd. Op den duur moet attaché een veilige basis zijn voor meer automatisering en voor agents zoals Claude Code of Hermes. Dit document legt de regels vast waaraan elke uitbreiding moet voldoen. Hoort bij `leren-van-wijzigingen.md` en `chat-over-concept.md`.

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
- Er komt een daglimiet voor automatische acties. Wordt die overschreden, dan stopt de automatisering en meldt attaché dat.
- Onder Settings komt één schakelaar die alle automatisering stopt. Wat je zelf doet in de app blijft werken.

## Regel 4: één ingang voor agents

Een agent werkt nooit rechtstreeks met Mail of de Agenda. Hij komt binnen via een eigen ingang van attaché, bijvoorbeeld een MCP-server.

- De ingang heeft een eigen sleutel, los van de sleutel van de app.
- De ingang kent alleen de automatische acties en voorstellen. Een verzendactie bestaat er niet.
- De ingang geeft alleen de gegevens die een taak nodig heeft. Mail van privé-afzenders blijft erbuiten, en studentnummers en IBAN's blijven codes.
- Alles wat een agent doet, komt in hetzelfde logboek, met de naam van de agent erbij.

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

## Volgorde

1. De test op de Mac (zondag 29 november 2026).
2. Twee weken meten (`leren-van-wijzigingen.md`, stap 1).
3. Leren van je wijzigingen, en eventueel de chat over het concept.
4. Het logboek in de app, de daglimiet en de schakelaar (regel 3).
5. De ingang voor agents (regel 4), met de oplossing voor het bekende gat.

## Open vragen

- Welke acties wil je als eerste automatisch laten gebeuren? Archiveren van nieuwsbrieven ligt voor de hand.
- Hoe hoog moet de daglimiet zijn?
- Wil je bij een voorstel van een agent zien welke agent het deed, en waarom?
