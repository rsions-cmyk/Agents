# Checklist voor zondag 29 november 2026

Sinds je laatste test op de Mac is er veel bijgekomen. Alles wat via Apple Mail en de Agenda loopt, is tot nu toe alleen nagedaan met een testbron. Reken op ongeveer een half uur voor deel A en een kwartier voor deel B.

Gaat er iets mis, stuur dan een schermafbeelding en een zin over wat je verwachtte. De logboeken staan in `data/inbox.log` (de app) en `data/run.log` (de rondes). Daarin kunnen namen en onderwerpen staan. Stuur dus alleen het stuk rond de fout, en haal namen en onderwerpen eruit.

## A. De app

1. **Bijwerken.** Open de map van attaché in Terminal, doe `git pull` en herstart met `launchctl kickstart -k gui/$(id -u)/nl.mailagent.inbox`. Ververs daarna de pagina.
2. **Zelftest.** Draai `scripts/mailagent.sh zelftest` en stuur me de uitkomst. Het verslag staat ook in `data/zelftest-<datum>.txt`. Er staan geen afzenders, onderwerpen of mapnamen in. De zelftest verplaatst niets en verstuurt niets.
3. **Reply in Mail.** Gebruik het op een mail uit je inbox. Het antwoordvenster in Mail moet je tekst bevatten. Verstuur je het in Mail, dan staat de mail binnen een minuut op gelezen en opgeborgen.
4. **Done.** Druk D op een FYI-mail. Die moet in de goede map belanden, en Undo zet hem terug in je inbox.
5. **Zelf verplaatsen.** Verplaats een mail zelf in Mail. Na twee rondes, minstens tien minuten, staat hij in Handled als "Moved in Mail".
6. **Get mail.** Er moeten nieuwe concepten komen. Een reviewverzoek staat bij Decide en toont Accept en Decline. Kies je Accept, dan verwerkt Claude je keuze in het concept en komt de review bij de taken. Kies je daarna Decline, dan verdwijnt de taak.
6b. **Uitnodiging** (toegevoegd op 30 november). Klik na de update op Get mail. De uitnodiging van Denise moet nu een kaart met tijd, plaats en organisator hebben, zonder concept. Kijk of de tijd klopt met Agenda en probeer Open in Calendar. Misschien vraagt macOS de eerste keer of attaché Agenda mag bedienen.
7. **Planning.** Druk Enter op een taak, verschuif het blok met de pijltjestoetsen en druk weer Enter. De afspraak moet in Exchange staan. Probeer daarna Reschedule en Remove from calendar.
8. **Oudere mail.** Ga naar Tidy up, kies Older email en haal 30 dagen binnen. Probeer daarna File all.

## B. De introductie met stem

9. **In de app.** Omdat je de introductie op je Mac nog niet hebt gezien, biedt het startscherm hem aan (Watch the introduction). Later vind je hem onder Settings, Introduction. Let op of de stem bij elke stap spreekt en of de clip pas verdergaat als de zin uit is. Houd de muis op Sound om te zien welke stem de browser gebruikt. Probeer Pause, `S` en Esc. Noteer welke browser je gebruikt.
10. **Een betere stem.** Download een Premium- of Enhanced-stem onder Systeeminstellingen, Toegankelijkheid, Gesproken materiaal, Systeemstem, Beheer stemmen, bij Engels (Verenigd Koninkrijk). Ververs daarna de pagina en kijk of de app die stem kiest.
11. **De video met stem.** Installeer ffmpeg als je het nog niet hebt (`brew install ffmpeg`). Draai `scripts/introductie-stem.sh ~/Downloads/attache-introductie.mp4`. Het script schrijft `attache-introductie-voice.mp4` naast de video. Meldt het script dat een zin niet past, stuur me dan de tabel die het laat zien.

## C. Beginnen met meten

12. **Je tijd.** Schrijf vanaf nu elke dag ongeveer op hoeveel minuten je aan mail besteedt. Na twee weken vergelijken we dat met wat attaché heeft gedaan (`leren-van-wijzigingen.md`).

## Wat ik hier niet kon testen

- Alle AppleScript-acties in Apple Mail: Reply in Mail, opbergen, verplaatsen en het herkennen van mail die je zelf hebt verplaatst.
- Hoe snel het zoeken in je archief is bij Exchange (fout 9, tweede deel). De zelftest meet dat.
- Of de datumvelden in het takenpaneel goed werken met de Nederlandse instellingen van je Mac.
- Ollama, als je het lokale model aanzet.
- Of de browser een Premium- of Enhanced-stem aan de pagina doorgeeft, en of `say` met zo'n stem de snelheid volgt die het script instelt.
