# Discuss this draft: een gesprek over het concept

Voorstel, nog niet gebouwd. Eerder ontworpen en uitgesteld tot na de test op de Mac (zondag 29 november 2026). Hoort bij `leren-van-wijzigingen.md`.

## Doel

Bij een lange mail met een verkeerde insteek wil je het concept bespreken in plaats van het zelf te herschrijven. Je typt wat er anders moet, Claude past het concept aan en je ziet meteen wat er veranderd is.

De chat komt onder het concept zelf en niet in een los venster. In een los venster moet je tekst heen en weer kopiëren, en het gesprek staat los van de mail.

## Hoe het werkt

- Onder het concept staat een invoerveld "Discuss this draft", dat je ook met ⌘J opent (⌘J is nog vrij).
- Je schrijft wat je wilt, bijvoorbeeld "de insteek klopt niet, ik wil eerst bedanken en dan vriendelijk nee zeggen" of "korter, en zonder de alinea over het budget". Claude past het concept aan.
- De gewijzigde zinnen blijven even gemarkeerd. Daarvoor gebruiken we dezelfde laag die nu de open plekken in het concept markeert (`werkSpiegelBij`).
- Undo zet elke stap terug, één wijziging per keer.
- Stel je een vraag ("wat vraagt ze precies?"), dan antwoordt Claude in de chat en blijft het concept zoals het is.
- Selecteer je eerst een alinea, dan herschrijft Claude alleen die alinea. Bij een lange mail met één verkeerde passage scheelt dat veel.
- Onder het invoerveld staan vaste knoppen: Shorter, Warmer, More formal, Decline politely en Dutch/English.
- De chat blijft bewaard zolang de mail in To do staat.

## Wat Claude ziet

Claude krijgt hetzelfde als bij het eerste concept: de mail, de eerdere mails in het gesprek, je projectbestand, je stijlvoorbeelden en het huidige concept. Daar komen de berichten uit de chat bij.

Alles gaat door dezelfde beveiliging. Studentnummers en IBAN's worden codes, kaders in de mail worden onschadelijk gemaakt en Claude kan geen tools gebruiken. De chat kan het concept veranderen, maar kan niets versturen. Voor afzenders onder `nooit_naar_claude` werkt de chat alleen met het lokale model, of de chat is uitgeschakeld.

## Welk taalmodel

- **Claude**, standaard.
- **Het lokale model via Ollama.** Dat kan meteen, want die koppeling bestaat al (Settings, Local model). Bovenaan de chat kies je tussen Claude en het lokale model. Een lokaal model kan een tekst korter of vriendelijker maken, maar is zwakker in een andere insteek of een lange mail.
- **Andere clouddiensten**, zoals ChatGPT of Gemini, laten we weg voor BUas-mail. Voor mail met studentgegevens moet de privacyfunctionaris een dienst eerst goedkeuren. Vraag na welke diensten zijn goedgekeurd voordat we er een toevoegen. Technisch is zo'n koppeling later een kleine stap, omdat alle modellen achter dezelfde laag zitten.

## Samenhang met leren van je wijzigingen

Wat je in de chat vraagt, zegt veel over je stijl. Vraag je steeds "korter" of "minder stellig", dan kan de wekelijkse ronde uit `leren-van-wijzigingen.md` daar een regel van voorstellen. De eerste concepten worden dan beter en de chat is minder vaak nodig. Ook voor deze regels geldt dat jij ze goedkeurt.

## Wanneer bouwen

De meting uit `leren-van-wijzigingen.md` laat zien of de chat nodig is. Herschrijf je na twee weken een groot deel van de concepten, dan helpt de chat, omdat herschrijven via de chat sneller gaat dan zelf typen. Pas je de meeste concepten alleen licht aan, dan levert de chat minder op en gaan andere verbeteringen voor.

## Omvang (schatting)

- Eerste versie, ongeveer een dag werk: de chat onder het concept, de markering van wijzigingen met Undo, de vaste knoppen en de keuze voor het lokale model.
- Ongeveer een halve dag extra: alleen een geselecteerde alinea herschrijven, en de tekst laten verschijnen terwijl Claude schrijft.

## Open vragen

- Moet de chat bewaard blijven nadat je de mail hebt afgehandeld, bijvoorbeeld om later terug te lezen waarom het antwoord zo is geworden?
- Welke vaste knoppen gebruik je het meest? De vijf hierboven zijn een eerste keuze.
