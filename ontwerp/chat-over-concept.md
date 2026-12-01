# De chat onder een open mail

Deel 1 bestaat sinds 1 december 2026. De chat werkt op het concept en op de voorgestelde tijden. Deel 2 (besluiten, taken en uitnodigingen) is nog niet gebouwd. Hoort bij `leren-van-wijzigingen.md` en `veilige-basis.md`.

## Doel

Bij een mail wil je vaak iets vragen dat elke keer anders is. Voorbeelden zijn "wat vraagt ze precies?", "korter, en zonder de alinea over het budget" of "welke tijd past het best bij Tim en bij Anna, gezien hun tijdzones?". De chat staat onder de mail die je open hebt. Claude antwoordt, of past het deel van het paneel aan waar je mee bezig bent.

De chat staat in het paneel en niet in een los venster. Zo hoef je geen tekst te kopiëren, en het gesprek blijft bij de mail.

## Hoe het werkt (deel 1, gebouwd)

- Onder het concept staat "Ask Claude about this email". Met ⌘J zet je de cursor in het invoerveld, en Enter verstuurt je vraag.
- Vaste knoppen: Shorter, Warmer, More formal, Decline politely en Translate. Hoort er een afspraak bij de mail, dan staat er ook "Best times for everyone".
- Onder de chat staat waar Claude op werkt, "the draft" of "the meeting times", met een knop om te wisselen. attaché kiest dat zelf: wat je het laatst aanklikte of waarin je typte.
- Claude geeft een antwoord en hoogstens één wijziging. Dat is een nieuw concept of nieuwe voorgestelde tijden.
- Bij een nieuw concept zie je met "Show the changes" welke woorden weg zijn en welke erbij kwamen. Undo zet het vorige concept terug.
- Bij nieuwe tijden verschijnt het blok Schedule a meeting met die tijden aangevinkt. In de chat staat per tijd of je dan vrij bent, bezet of buiten je werktijd, en hoe laat het dan bij elke deelnemer is. Undo zet de vorige tijden terug.
- Bij een vraag zonder wijziging, zoals "wat vraagt ze precies?", antwoordt Claude alleen.
- De chat blijft bewaard zolang de pagina open is. Na verversen begint hij opnieuw, maar een veranderd concept blijft bewaard.

## Tijdzones: de app rekent, Claude kiest

Taalmodellen maken fouten als ze tijden tussen tijdzones omrekenen. Daarom rekent attaché dat in code uit.

1. attaché zoekt je vrije tijd binnen je werktijd in de komende twee weken (of in de periode van het afspraakblok). Claude hoort daarbij alleen vrij of bezet, geen titels van je afspraken.
2. Claude zet in zijn antwoord wie er meedoet en in welke tijdzone, met de bron. Die bron is wat jij zei, de handtekening, de uitnodiging of de Date-regel van de mail. De Date-regel geeft de afwijking van UTC op de computer van de afzender.
3. Noemt Claude een tijdzone die nog niet in de tabel stond, dan rekent attaché de tabel opnieuw uit en vraagt het Claude nog een keer. Dat gebeurt alleen bij vragen over tijden. De eerste vraag over tijdzones duurt daardoor ongeveer 20 seconden, latere vragen ongeveer 10.
4. attaché controleert elke tijd die Claude voorstelt. Het kijkt of je dan vrij bent, bezet of buiten je werktijd, en rekent de tijd bij elke deelnemer uit. Die tabel staat onder het antwoord.
5. Voor tijden die je hebt aangevinkt, krijgt Claude ook de lokale tijden van attaché. Daarmee kan het in het concept "14:00 my time (08:00 for Tim, 23:00 for Anna)" schrijven zonder zelf te rekenen.

attaché onthoudt niet waar iemand woont (regel 5 in `veilige-basis.md`). Het leidt dat elke keer opnieuw af uit de mail, of uit wat je in dit gesprek zegt.

## Wat Claude ziet

Claude krijgt de mail, de eerdere mails in het gesprek, het huidige concept, de aangevinkte tijden, de tabel met vrije tijd, het gesprek tot nu toe en de instructies van het project. Van een mail kent attaché alleen de Aan-regel en niet de Cc.

Alles gaat door dezelfde beveiliging als bij het eerste concept. Studentnummers en IBAN's worden codes, ook in wat je zelf in de chat typt, en Claude kan geen tools gebruiken. De chat kan het concept en de tijden veranderen, maar kan niets versturen, accepteren of verplaatsen. Voor afzenders onder `nooit_naar_claude` werkt de chat alleen als het lokale model aan staat (Settings, Local model).

## Proef met Claude (1 december 2026)

In de proef zat een verzonnen mail van Tim in Boston, met Anna in Brisbane in Cc, en een agenda waarin elke dag 09:00 en 13:00 bezet waren. Op "Which times next week suit both Tim and Anna best?" heeft Claude beide steden uit de mail herkend. Het schreef dat geen tijd prettig is voor allebei, en koos 14:00 (08:00 voor Tim, 23:00 voor Anna) uit de vrije tijd. Daarna schreef het op verzoek een concept met de lokale tijden van attaché. Twee fouten uit die proef zijn opgelost. Claude antwoordde eerst in het Nederlands op een Engelse vraag, en zei dat Anna niet op de mail stond, terwijl ze in Cc stond.

## Deel 2 (nog niet gebouwd)

- **Besluiten.** De keuze bij een open punt laten aanpassen ("kies Online en zeg dat ik om 10:00 kan").
- **Taken.** Een taak uit de mail laten maken of aanpassen ("maak er een taak van voor vrijdag, twee uur").
- **Uitnodigingen.** Vragen stellen over een uitnodiging ("botst dit met mijn les?"), zonder dat attaché namens jou antwoordt.
- **Alleen een alinea.** Selecteer je een alinea, dan herschrijft Claude alleen die alinea.

## Samenhang met leren van je wijzigingen

Wat je in de chat vraagt, zegt veel over je stijl. Vraag je steeds "korter" of "minder stellig", dan kan de wekelijkse ronde uit `leren-van-wijzigingen.md` daar een regel van voorstellen. Die regels keur jij goed.

## Open vragen

- Blijft de chat bewaard nadat je de mail hebt afgehandeld, bijvoorbeeld om later terug te lezen waarom het antwoord zo is geworden?
- Welke vaste knoppen gebruik je het meest?
