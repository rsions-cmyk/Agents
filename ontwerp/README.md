# Ontwerp

In deze map staan de ontwerpnotities voor attaché en het logo als vectorbestanden. Een notitie beschrijft wat we willen bouwen, waarom en in welke volgorde. Zolang er "nog niet gebouwd" bij staat, zit er niets van in de code.

## Notities

### checklist-zondag.md

Voor zondag 29 november 2026. De eerste test op de Mac sinds de laatste ronde werk. Deel A test de app (bijwerken, de zelftest en zes proeven met Mail en de Agenda), deel B de introductie met stem en het script voor de video, en deel C begint de meting van je tijd. Onderaan staat wat ik niet kon testen.

### veilige-basis.md

Richtlijn, nog niet gebouwd. De regels waaraan elke automatisering en elke agent moet voldoen, zodat attaché op den duur een veilige basis is. Het model dat mail leest krijgt nooit tools, elke actie is automatisch, een voorstel of nooit toegestaan, en een gegeven uit een mail maakt een actie altijd een voorstel. Agents komen binnen via één ingang van attaché, zonder verzendactie. Beschrijft ook het bekende gat (de sessiesleutel staat in de pagina) en de grens die attaché niet kan bewaken (een agent met toegang tot de terminal kan om attaché heen).

Besloten op 28 november 2026:
- De eerste automatische actie is nieuwsbrieven archiveren, alleen van afzenders die jij hebt bevestigd.
- Een afzender wordt voorgesteld nadat je drie keer zijn mail ongelezen hebt gearchiveerd.
- Een automatisch gearchiveerde nieuwsbrief blijft ongelezen.
- De daglimiet is 50 automatische acties.
- Bij elk voorstel van een agent toont attaché welke agent het deed en waarom.

Geen open vragen.

### leren-van-wijzigingen.md

Voorstel, nog niet gebouwd. attaché vergelijkt het concept van Claude met wat je uiteindelijk hebt verstuurd en stelt eens per week hoogstens drie regels voor, die jij goedkeurt of afwijst. Stap 1 is ook de meting of attaché je tijd bespaart (`scripts/mailagent.sh balans`).

Open vragen:
- Waar komen de voorstellen te staan, op maandag bovenaan To do of alleen onder Settings?
- Vraagt attaché met één tik om een reden als je een concept helemaal herschrijft?
- Is drie mails genoeg voor een voorstel?

### chat-over-concept.md

Voorstel, nog niet gebouwd. Discuss this draft (⌘J), een gesprek onder het concept waarin Claude het concept aanpast en je elke stap kunt terugzetten. Of we het bouwen, hangt af van de meting. Herschrijf je veel concepten, dan helpt de chat.

Open vragen:
- Blijft de chat bewaard nadat je de mail hebt afgehandeld?
- Welke vaste knoppen gebruik je het meest?

## Volgorde

1. De test op de Mac (zondag 29 november 2026), met `checklist-zondag.md`.
2. Twee weken meten, en tellen welke afzenders je ongelezen archiveert.
3. Het logboek in de app, de daglimiet en de schakelaar, met nieuwsbrieven archiveren als eerste automatische actie.
4. Leren van je wijzigingen, en eventueel de chat over het concept.
5. De ingang voor agents.

## Logo

Het logo is de é uit Young Serif (SIL Open Font License). Het oog van de letter is een gekanteld koffertje met een handvat, en het accent is messing.

| Bestand | Gebruik |
|---|---|
| `attache-merk.svg` | het merkteken zelf |
| `attache-vierkant.svg` | vierkante versie |
| `attache-dock.svg` | versie voor het Dock, op het raster van macOS |
| `attache-klein.svg` | kleine versie zonder handvat, voor 16 en 32 pixels |

## Een nieuwe notitie

Begin met de status ("Voorstel, nog niet gebouwd" of "Richtlijn"). Zet bij elk besluit de datum, en haal een beantwoorde vraag weg bij de open vragen. Zet de notitie ook in dit overzicht.
