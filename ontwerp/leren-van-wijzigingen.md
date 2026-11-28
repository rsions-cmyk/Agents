# Leren van je wijzigingen

Voorstel, nog niet gebouwd. We beginnen er pas aan na de test op de Mac (zondag 29 november 2026) en twee weken gebruik.

## Doel

attaché stelt regels voor op basis van hoe je de concepten van Claude aanpast. Jij keurt elke regel goed, past hem aan of wijst hem af. Claude verandert zijn eigen instructies nooit, en alleen regels die jij hebt goedgekeurd gaan mee naar Claude.

## Wat er al is

- Bij elk antwoord bewaart attaché het concept van Claude (`items.concept`) en de tekst die je goedkeurde of in Mail opende (`items.eigen_antwoord`).
- In de tabel `verstuurd` staat wat je zelf hebt verstuurd, vanaf elk apparaat, zonder citaat en met In-Reply-To en References. Daarmee is ook te zien wat je in Mail nog hebt veranderd voordat je op Send drukte.
- Je eerdere antwoorden gaan nu al geanonimiseerd mee naar Claude als voorbeeld van je stijl. Dat werkt ongemerkt, en je ziet niet wat Claude ervan overneemt. Regels maken dat zichtbaar.
- In `afzender_regels` legt attaché vast welke afzenders je overslaat en bij welk project ze horen.

## Hoe het werkt

1. **Teksten naast elkaar.** Per beantwoorde mail zet attaché drie teksten naast elkaar: het concept, de goedgekeurde tekst en de verstuurde tekst. De verstuurde tekst vindt hij via In-Reply-To en References. attaché meet hoeveel er veranderd is en deelt elk antwoord in als ongewijzigd, kleine wijzigingen, herschreven of niet gebruikt. Een grens voor kleine wijzigingen kan bijvoorbeeld 85 procent overeenkomst zijn (Python `difflib`). Die grens stellen we bij na de eerste cijfers.
2. **Eens per week een ronde.** De ronde loopt op maandag in de eerste vaste ronde (07:45). attaché stuurt de antwoorden met wijzigingen per project naar Claude, geanonimiseerd en zonder tools. Hij vraagt om hoogstens drie voorstellen, en elk voorstel moet berusten op minstens drie verschillende mails. Mail van privé-afzenders gaat niet mee.
3. **Voorstellen.** De voorstellen staan op maandag bovenaan To do (besloten op 28 november 2026). Elk voorstel is één zin, met het project en twee of drie korte fragmenten van het concept en jouw versie. Je kiest Accept, Edit of Reject. Kies je die week niet, dan verhuist het voorstel naar Settings, bij de lijst met regels, zodat het je de week erna niet meer in de weg staat.
4. **Toepassen.** Goedgekeurde regels gaan bij elk concept mee naar Claude, na de projectinstructies, onder de kop "Geleerd uit je wijzigingen". Onder Settings staat de lijst met regels. Daar zet je een regel uit, pas je hem aan of verwijder je hem.

## Voorbeelden van regels

- Sluit af met "Kind regards" in plaats van "Warm regards". (onderwijs)
- Schrijf aan studenten hoogstens vijf zinnen. (onderwijs)
- Verwijs bij vragen over het rooster naar Brightspace. (onderwijs)
- Laat de openingszin "I hope this email finds you well" weg. (alle projecten)
- Zet bij reviewverzoeken van een bepaald tijdschrift Decline als eerste keuze. Je kiest zelf. (onderzoek)

## Grenzen

- Een regel gaat over je stijl of over je besluiten, nooit over een persoon. attaché laat een voorstel met een naam of e-mailadres van een persoon vallen, zodat er geen gegevens over studenten in de regels komen (AVG).
- Regels veranderen niets aan de veiligheid. Verzenden, privé-afzenders, anonimiseren en de kop "Nooit toezeggen zonder mij" in de projectbestanden blijven zoals ze zijn. attaché laat een voorstel vallen dat daarmee in strijd is.
- Een voorstel dat je hebt afgewezen, komt niet terug.
- Er komen hoogstens drie voorstellen per week.
- De regels staan in de database en niet in `projecten/*.md`, zodat `git pull` geen conflicten geeft. Je kunt ze als tekst exporteren.

## Eerst meten

Stap 1 is ook de meting of attaché je tijd bespaart. Een opdracht `scripts/mailagent.sh balans` laat per week en per project zien welk deel van de concepten ongewijzigd, licht aangepast, herschreven of niet gebruikt is. Ook toont hij hoe vaak je Wrong suggestion koos of een project verbeterde. De opdracht werkt alleen op je Mac en stuurt niets weg. Hoeveel tijd je aan mail besteedt, meet de app niet. Schrijf dat daarom zelf op, ook in de week voordat je attaché gebruikt.

Grens voor de beslissing (een schatting): verstuur je na twee weken minder dan de helft van de concepten met kleine wijzigingen, of mislukken acties in Mail geregeld, dan werken we eerst daaraan voordat de voorstellen worden gebouwd.

## Open vragen

- Vraagt attaché om een reden als je een concept helemaal herschrijft? Eén tik (verkeerde aanpak, verkeerde feiten, verkeerde toon) geeft betere voorstellen, maar kost je bij elk herschreven antwoord een klik.
- Is drie mails genoeg voor een voorstel?

## Volgorde

1. Teksten naast elkaar zetten en `balans`.
2. Na twee weken de cijfers bekijken en besluiten of we verdergaan.
3. De wekelijkse ronde met voorstellen.
4. De lijst met regels onder Settings.
