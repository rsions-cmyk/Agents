"""Categorieën zoals in Outlook, voor mail en taken.

attaché kan de categorieën in Outlook niet lezen of zetten (dat kan alleen via Microsoft Graph). Daarom houdt de app
dezelfde lijst zelf bij, met dezelfde namen en kleuren, en kiest per mail een categorie:

1. je eigen keuze voor deze mail;
2. je eerdere keuzes voor deze afzender (twee keer dezelfde, en nooit een andere);
3. een roostercode in het onderwerp of de titel van de uitnodiging: de categorie voor lessen (Teaching);
4. de keuze van Claude, in dezelfde aanroep als het sorteren (geen extra vraag);
5. de categorie die bij het project hoort (onderwijs: Teaching, onderzoek: Research, istte: ISTTE).

Voor Outlook zelf stelt de app regels voor ('Sender address includes … → Categorize'): afzenders en domeinen
waarvan bijna alle mail in één categorie valt. Die regels maak je zelf in Outlook op het web.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from email.utils import getaddresses, parseaddr
from typing import Optional

# Jouw categorieën uit Outlook, met Teaching erbij. 'wanneer' is de uitleg voor Claude.
STANDAARD = [
    {"naam": "Graduation process", "kleur": "#038387",
     "wanneer": "graduation and thesis supervision, graduation committees, assessing final projects and theses"},
    {"naam": "Placement", "kleur": "#f7630c",
     "wanneer": "student placements and internships: placement visits, placement plans, assessing placements"},
    {"naam": "Teaching", "kleur": "#0078d4",
     "wanneer": "courses and classes: lesson preparation, marking, exams and resits, students' questions about a "
                "course, timetables, course coordination"},
    {"naam": "Research", "kleur": "#8764b8",
     "wanneer": "research projects, papers, journal reviews, academic conferences, grants, PhD work"},
    {"naam": "ISTTE", "kleur": "#d13438", "wanneer": "the ISTTE board and association business"},
    {"naam": "Personal", "kleur": "#107c10", "wanneer": "private matters that are not work"},
    {"naam": "Holiday", "kleur": "#8cbd18", "wanneer": "leave and holidays"},
    {"naam": "Travel itinary", "kleur": "#ff9d5c",
     "wanneer": "travel bookings, tickets, flights, trains, hotels and itineraries"},
    {"naam": "Notitie", "kleur": "#8a8886", "wanneer": "a note the owner wrote to themself"},
]
LES_CATEGORIE = "Teaching"
PROJECT_CATEGORIE = {"onderwijs": "Teaching", "onderzoek": "Research", "istte": "ISTTE"}
KLEUR = re.compile(r"#[0-9a-f]{6}")

# waarom een mail deze categorie heeft, voor de uitleg in de app
DOOR = ("jij", "afzender", "rooster", "claude", "project")

PUBLIEKE_DOMEINEN = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com",
                     "icloud.com", "me.com", "mac.com", "proton.me", "protonmail.com", "ziggo.nl", "kpnmail.nl",
                     "hetnet.nl", "planet.nl", "home.nl", "xs4all.nl", "gmx.de", "gmx.net", "web.de"}


def schoon(lijst) -> list[dict]:
    """Een lijst uit config.yaml of het menu Settings: namen of {naam, kleur, wanneer}; dubbele en lege weg."""
    uit, gezien = [], set()
    for c in lijst or []:
        if isinstance(c, str):
            c = {"naam": c}
        if not isinstance(c, dict):
            continue
        naam = str(c.get("naam") or "").strip()[:40]
        if not naam or naam.casefold() in gezien:
            continue
        gezien.add(naam.casefold())
        kleur = str(c.get("kleur") or "").strip().lower()
        standaard = next((s for s in STANDAARD if s["naam"].casefold() == naam.casefold()), None)
        uit.append({"naam": naam,
                    "kleur": kleur if KLEUR.fullmatch(kleur) else (standaard["kleur"] if standaard else "#8a8886"),
                    "wanneer": str(c.get("wanneer") or (standaard["wanneer"] if standaard else "")).strip()[:300]})
    return uit


def lijst(cfg) -> list[dict]:
    return getattr(cfg, "categorieen", None) or [dict(c) for c in STANDAARD]


def namen(cfg) -> list[str]:
    return [c["naam"] for c in lijst(cfg)]


def prompt_blok(cfg) -> str:
    """Voor het sorteren: de categorieën met wanneer je ze kiest."""
    regels = "\n".join(f"- {c['naam']}" + (f": {c['wanneer']}" if c.get("wanneer") else "") for c in lijst(cfg))
    return ("Categorie: kies ook de categorie die de eigenaar in Outlook aan deze mail zou geven, uit deze lijst. "
            "Kies null als geen categorie duidelijk past; dan geeft de app de categorie die bij het project hoort.\n"
            f"{regels}")


def adres_van(van: str) -> str:
    return (parseaddr(van or "")[1] or van or "").strip().lower()


def domein_van(adres: str) -> str:
    return adres.rsplit("@", 1)[1] if "@" in adres else ""


def _project_categorie(cfg, project: Optional[str]) -> Optional[str]:
    kaart = getattr(cfg, "project_categorie", None) or PROJECT_CATEGORIE
    return kaart.get(project or "")


def kies(cfg, store, adres: str, claude: Optional[str], project: Optional[str],
         titel: Optional[str] = None) -> tuple[Optional[str], Optional[str]]:
    """(categorie, door) volgens de volgorde bovenaan dit bestand; (None, None) als niets past."""
    from .agenda import heeft_roostercode
    alle = namen(cfg)
    if adres:
        regel = store.categorie_regel(adres)
        if regel is not None and (regel == "" or regel in alle):
            return (regel or None), "afzender"
    les = getattr(cfg, "les_categorie", LES_CATEGORIE)
    if titel and les in alle and heeft_roostercode({"titel": titel}):
        return les, "rooster"
    if claude in alle:
        return claude, "claude"
    p = _project_categorie(cfg, project)
    if p in alle:
        return p, "project"
    return None, None


def categoriseer_item(cfg, store, item_id: int) -> Optional[str]:
    """Na het sorteren: de categorie van een nieuw item vaststellen. Je eigen keuze blijft altijd staan."""
    it = store.item(item_id)
    if it is None or it["categorie_door"] == "jij":
        return it["categorie"] if it is not None else None
    titel = it["onderwerp"] or ""
    try:
        u = json.loads(it["uitnodiging"]) if it["uitnodiging"] else None
        if u and u.get("titel"):
            titel = u["titel"]
    except ValueError:
        pass
    claude = it["categorie"] if it["categorie_door"] == "claude" else None
    cat, door = kies(cfg, store, adres_van(it["van"] or ""), claude, it["project"], titel)
    store.zet_categorie(item_id, cat, door)
    return cat


def taak_categorie(cfg, store, item_id: Optional[int], project: Optional[str]) -> Optional[str]:
    """Een nieuwe taak krijgt de categorie van zijn mail, of anders die van het project."""
    if item_id:
        it = store.item(item_id)
        if it is not None and (it["categorie"] or it["categorie_door"]):
            return it["categorie"]
    p = _project_categorie(cfg, project)
    return p if p in namen(cfg) else None


def eigen_domein(store) -> str:
    """Het domein waarop je zelf mail ontvangt (het vaakst in Aan), zodat de app daar geen Outlook-regel voor voorstelt."""
    tel: Counter = Counter()
    for r in store.db.execute("SELECT aan FROM mails ORDER BY datum DESC LIMIT 400"):
        for _, a in getaddresses([r["aan"] or ""]):
            d = domein_van(a.lower())
            if d:
                tel[d] += 1
    return tel.most_common(1)[0][0] if tel else ""


def outlook_regels(cfg, store, dagen: int = 180, maximum: int = 15) -> list[dict]:
    """Afzenders en domeinen waarvan bijna alle mail in één categorie valt: voorstellen voor een regel in Outlook.

    Een afzender: minstens drie mails met een categorie, en 90% of meer in dezelfde. Een domein: minstens drie
    afzenders en vijf mails, ook 90%; je eigen domein en publieke maildiensten (gmail.com en dergelijke) niet."""
    alle = set(namen(cfg))
    grens = (datetime.now().astimezone() - timedelta(days=dagen)).isoformat(timespec="seconds")
    per_adres: dict[str, Counter] = defaultdict(Counter)
    naam_van: dict[str, str] = {}
    for r in store.db.execute("SELECT m.van, i.categorie FROM items i JOIN mails m USING(sleutel) "
                              "WHERE i.aangemaakt >= ?", (grens,)):
        a = adres_van(r["van"] or "")
        if not a or "@" not in a:
            continue
        per_adres[a][r["categorie"] or ""] += 1
        naam_van.setdefault(a, parseaddr(r["van"] or "")[0] or a)
    klaar = set(json.loads(store.instelling("outlook_regels_klaar") or "[]"))

    def oordeel(tel: Counter) -> tuple[Optional[str], int]:
        met = {k: n for k, n in tel.items() if k in alle}
        totaal = sum(met.values())
        if not met:
            return None, 0
        cat, n = max(met.items(), key=lambda x: x[1])
        return (cat, totaal) if n / totaal >= 0.9 and totaal * 2 >= sum(tel.values()) else (None, totaal)

    eigen = eigen_domein(store)
    voorstellen, gedekt = [], {}
    per_domein: dict[str, list[str]] = defaultdict(list)
    for a in per_adres:
        per_domein[domein_van(a)].append(a)
    for d, adressen in per_domein.items():
        if not d or d == eigen or d in PUBLIEKE_DOMEINEN or len(adressen) < 3:
            continue
        tel = sum((per_adres[a] for a in adressen), Counter())
        cat, n = oordeel(tel)
        if cat and n >= 5:
            gedekt[d] = cat
            voorstellen.append({"soort": "domein", "waarde": "@" + d, "categorie": cat, "aantal": n,
                                "naam": f"{len(adressen)} senders at {d}"})
    for a, tel in per_adres.items():
        cat, n = oordeel(tel)
        if not cat or n < 3 or gedekt.get(domein_van(a)) == cat:
            continue
        voorstellen.append({"soort": "adres", "waarde": a, "categorie": cat, "aantal": n, "naam": naam_van.get(a, a)})
    for v in voorstellen:
        v["klaar"] = f"{v['waarde']}|{v['categorie']}" in klaar
    voorstellen.sort(key=lambda v: (v["klaar"], -v["aantal"]))
    return voorstellen[:maximum]


def deel_bestaande_in(cfg, store, llm, maximum: int = 150, per_keer: int = 25) -> int:
    """Eenmalig, voor mail en taken van vóór de categorieën. Open mail die naar Claude mag, gaat in groepjes langs
    Claude (afzender, onderwerp en de samenvatting die er al was; niet de mail zelf). De rest krijgt een categorie
    volgens je eerdere keuzes en het project. Open taken nemen de categorie van hun mail over."""
    from .config import mag_naar_claude
    from .models import Email
    rijen = store.db.execute(
        "SELECT i.id, i.project, i.samenvatting, i.status, m.van, m.onderwerp FROM items i JOIN mails m USING(sleutel) "
        "WHERE i.categorie_door IS NULL AND (i.status IN ('wacht','fout','handmatig','ter_info','genegeerd','oud','taak') "
        "OR i.id IN (SELECT item_id FROM taken WHERE klaar=0 AND item_id IS NOT NULL)) "
        "ORDER BY i.id DESC").fetchall()
    naar_claude = []
    for r in rijen:   # nieuwsbrieven, oudere mail en afzenders op 'nooit naar Claude' niet: die krijgen het project
        proef = Email(bron="", bron_id="", van=r["van"] or "", aan="", onderwerp=r["onderwerp"] or "",
                      datum=datetime.now(), tekst="")
        if llm is not None and hasattr(llm, "deel_categorieen_in") and r["status"] not in ("genegeerd", "oud", "handmatig") \
                and mag_naar_claude(cfg, proef) and len(naar_claude) < maximum:
            naar_claude.append(r)
    keuzes: dict[int, Optional[str]] = {}
    for i in range(0, len(naar_claude), per_keer):
        groep = naar_claude[i:i + per_keer]
        try:
            uit = llm.deel_categorieen_in([{"nr": n, "van": r["van"] or "", "onderwerp": r["onderwerp"] or "",
                                            "samenvatting": r["samenvatting"] or "", "project": r["project"]}
                                           for n, r in enumerate(groep)])
        except Exception:
            continue   # dan geldt het project, net als voor de rest
        for k in uit:
            if isinstance(k.get("nr"), int) and 0 <= k["nr"] < len(groep):
                keuzes[groep[k["nr"]]["id"]] = k.get("categorie")
    for r in rijen:
        cat, door = kies(cfg, store, adres_van(r["van"] or ""), keuzes.get(r["id"]), r["project"], r["onderwerp"])
        store.zet_categorie(r["id"], cat, door)
    # taken zonder mail, en taken waarvan de mail al eerder een categorie had
    for t in store.db.execute("SELECT id, item_id, project FROM taken WHERE klaar=0 AND categorie IS NULL").fetchall():
        cat = taak_categorie(cfg, store, t["item_id"], t["project"])
        if cat:
            store.zet_taak_categorie(t["id"], cat)
    return len(rijen)
