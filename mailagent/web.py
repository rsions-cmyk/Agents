"""Lokale goedkeuringsapp op http://127.0.0.1:8765. Alleen bereikbaar vanaf je eigen Mac.

De pagina (static/app.html) haalt haar gegevens op via /api/data en voert acties uit via
POST /api/<actie>. Elk verzoek naar /api/ moet de sessiesleutel in de header X-Token meesturen.

Bescherming tegen andere websites in je browser:
- de server antwoordt alleen als de Host-header 127.0.0.1 of localhost is (tegen DNS-rebinding,
  waarbij een vreemde site zich voordoet als deze pagina en zo de sessiesleutel zou kunnen lezen);
- een POST met een Origin-header van een andere site wordt geweigerd;
- de pagina mag niet in een frame van een andere site worden geladen (tegen ongemerkt aanklikken).
"""

from __future__ import annotations

import json
import secrets
import logging
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import pas_instellingen_toe, Config
from datetime import date, datetime, timedelta

from .agenda import SOORTEN, afspraak_sleutel, mag_agenda_naar_claude, les_regel_bij, lees_werktijd, maak_agenda, soort_bepalen, vrije_momenten
from .config import anonimiseer, mag_naar_claude
from .categorie import lijst as categorie_lijst, namen as categorie_namen
from .llm import AI_AANLEIDING, aanleiding, is_aanmeldfout
from .agenda import ROOSTER_WAAROM
from .models import Email
from .models import Sortering
from .opmaak import externe_afbeeldingen, html_uit_bron, veilig
from .pipeline import LABELS as LABEL_NAMEN, RondeBezig, mail_begin, berg_op, berg_slim_op, haal_oude_mail, kies_plek, plek_naam, zet_afwijzen_terug, ruim_beantwoord_op, schone_open_punten, terug_naar_te_doen, agenda_check, lijkt_afspraak, achtergrond_voor_item, afspraak_momenten, bevestig_voorlopig, geef_voorlopig_vrij, haal_uit_agenda, houd_vast, verzet_taak, afzender_adres, deadline_in_agenda, ochtend, voorstellen_voor, controleer_taken, controleer_uitgaand, is_belangrijk, plus_werkdagen, zet_taken_klaar, zet_taken_klaar_terug, volg_verzette_afspraken, probeer_opnieuw, probeer_alles_opnieuw, kies_label, map_voorstellen, markeer_gedaan, zet_gedaan_terug, zet_terug, plan_bestaande_taak, stijlvoorbeelden, keur_goed, maak_taak, markeer_mail, open_antwoord, overzicht, run, verplaats_items, wijs_af
from .melding import meld
from .store import Store

APP_HTML = Path(__file__).with_name("static") / "app.html"
# vaste bestanden naast de app: logo, Dock-icoon (Safari > File > Add to Dock) en manifest
BESTANDEN = {
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
    "/merk.svg": ("merk.svg", "image/svg+xml"),               # het volledige merkteken, met het handvat van de aktetas
    "/favicon.ico": ("dock-icoon.png", "image/png"),          # sommige Safari-versies nemen dit voor het Dock
    "/dock-icoon.png": ("dock-icoon.png", "image/png"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/apple-touch-icon-precomposed.png": ("apple-touch-icon.png", "image/png"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
}


def item_dict(rij, volledig: bool = False) -> dict:
    d = {k: rij[k] for k in ("id", "project", "actie", "prioriteit", "deadline", "samenvatting",
                             "status", "van", "onderwerp", "datum", "lijkt_beantwoord", "deadline_in_agenda")}
    d["bron"] = rij["bron"] if "bron" in rij.keys() else None
    d["opgeruimd"] = bool(rij["opgeruimd"]) and rij["opgeruimd"] != "weg" if "opgeruimd" in rij.keys() else False
    d["opgeborgen_in"] = plek_naam(rij["opgeborgen_in"]) if d["opgeruimd"] and "opgeborgen_in" in rij.keys() else None
    d["gelezen"] = bool(rij["gelezen"]) if "gelezen" in rij.keys() else False
    d["categorie"] = rij["categorie"] if "categorie" in rij.keys() else None
    d["categorie_door"] = rij["categorie_door"] if "categorie_door" in rij.keys() else None
    d["label_jij"] = rij["label_jij"] if "label_jij" in rij.keys() else None
    # nieuwsbrief: bulkmarkering of afmeldlink (nieuw sinds ronde 3), of de reden die attaché er eerder bij schreef
    d["nieuwsbrief"] = bool("bulk" in rij.keys() and rij["bulk"]) or \
        str(rij["reden"] if "reden" in rij.keys() else "").startswith("newsletter or advertising")
    try:
        d["uitnodiging"] = json.loads(rij["uitnodiging"]) if "uitnodiging" in rij.keys() and rij["uitnodiging"] else None
    except ValueError:
        d["uitnodiging"] = None
    if volledig:
        d.update({
            "reden": rij["reden"], "concept": rij["concept"] or "", "agenda": rij["agenda"],
            "vragen": rij["vragen"], "opmerking": rij["opmerking"], "context": json.loads(rij["context"] or "[]"),
            "aanmeldfout": rij["status"] == "fout" and is_aanmeldfout(rij["opmerking"]),
            "taken": json.loads(rij["taken"] or "[]"), "tekst": (rij["tekst"] or "")[:8000],
            "open_punten": json.loads(rij["open_punten"] or "[]") if "open_punten" in rij.keys() else [],
            "terug_in_inbox": rij["terug_in_inbox"] if "terug_in_inbox" in rij.keys() else None,
            "eigen_antwoord": rij["eigen_antwoord"] if "eigen_antwoord" in rij.keys() else None,
        })
        d["begin"], d["begin_meer"] = mail_begin(rij["tekst"] or "")
    return d


def taak_dict(store: Store, t, mail: bool = True) -> dict:
    d = {**dict(t), "stappen": json.loads(t["stappen"] or "[]"), "mail": None}
    if mail and t["item_id"]:
        it = store.item(t["item_id"])
        if it is not None:
            d["mail"] = {"id": it["id"], "van": it["van"], "onderwerp": it["onderwerp"], "datum": it["datum"],
                         "project": it["project"], "concept": it["concept"] or "", "tekst": (it["tekst"] or "")[:8000],
                         "kan_openen": bool(it["thread_id"])}
    return d


def afzender_voorstellen(store: Store) -> dict:
    """Wat de eigenaar eerder met mail van elke afzender deed, en welke afzenders hij steeds weggooit."""
    gedrag = store.afzender_gedrag()
    overgeslagen = {r["adres"] for r in store.afzender_regels()}
    namen = {}
    for r in store.items(status="ter_info") + store.items(status="genegeerd"):
        namen.setdefault(afzender_adres(r["van"] or ""), r["van"])
    voorstellen = [{"adres": a, "van": namen.get(a, a), "weg": g.get("prullenbak", 0)}
                   for a, g in gedrag.items()
                   if g.get("prullenbak", 0) >= 3 and not g.get("antwoord") and not g.get("taak") and a not in overgeslagen]
    voorstellen.sort(key=lambda v: -v["weg"])
    return {"gedrag": {a: g for a, g in gedrag.items() if a in namen}, "voorstellen": voorstellen[:8]}


def volgende_ronde(cfg: Config) -> str | None:
    """Eerstvolgende vaste mailronde op een werkdag, als 'Mon 12:45' of '12:45' (vandaag)."""
    werk = lees_werktijd(cfg.agenda)
    nu = datetime.now()
    dagen_nl = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for plus in range(8):
        d = nu + timedelta(days=plus)
        if d.isoweekday() not in werk.dagen:
            continue
        for r in sorted(cfg.rondes):
            h, m = (int(x) for x in r.split(":"))
            t = d.replace(hour=h, minute=m, second=0, microsecond=0)
            if t > nu:
                return r if plus == 0 else f"{dagen_nl[t.weekday()]} {r}"
    return None


def te_doen_dict(cfg: Config, store: Store, r) -> dict:
    """Mail in Te doen, met of de afzender belangrijk is en, als hij al beantwoord lijkt, wat je stuurde."""
    it = store.item(r["id"])
    d = {**item_dict(it, True), "belangrijk": is_belangrijk(cfg, store, r["van"]), "jouw_antwoord": None}
    if it["lijkt_beantwoord"] and it["bewijs"]:
        v = store.verstuurd_bericht(it["bewijs"])
        if v is not None:
            d["jouw_antwoord"] = {"tekst": (v["tekst"] or "")[:1500], "onderwerp": v["onderwerp"], "datum": v["datum"],
                                  "aan": v["aan"], "message_id": v["message_id"]}
    return d


def wacht_dict(store: Store, w) -> dict:
    """Een regel 'wacht op antwoord', met mail die sindsdien van dezelfde mensen kwam (misschien in een andere draad)."""
    d = dict(w)
    ontvangers = {a.strip().lower() for a in (w["aan"] or "").split(",") if a.strip()}
    sindsdien = []
    try:
        na = datetime.fromisoformat(w["verstuurd"])
    except ValueError:
        na = None
    if na is not None and ontvangers:
        for m in store.inkomend_sinds((na - timedelta(days=1)).isoformat()):
            try:
                if datetime.fromisoformat(m["datum"]) <= na:
                    continue
            except ValueError:
                continue
            if afzender_adres(m["van"] or "") in ontvangers:
                it = store.db.execute("SELECT id, status FROM items WHERE sleutel=?", (m["sleutel"],)).fetchone()
                sindsdien.append({"onderwerp": m["onderwerp"], "datum": m["datum"], "van": m["van"],
                                  "item": it["id"] if it else None, "status": it["status"] if it else None})
    d["sindsdien"] = sorted(sindsdien, key=lambda x: x["datum"], reverse=True)[:3]
    return d


def met_antwoord(store: Store, d: dict, r) -> dict:
    """Heb je deze mail al beantwoord (gezien in je verstuurde mail), dan wat je stuurde, om te lezen of in Mail te openen."""
    try:
        bewijs = r["bewijs"]
    except (IndexError, KeyError):
        bewijs = None
    if d.get("lijkt_beantwoord") and bewijs:
        v = store.verstuurd_bericht(bewijs)
        if v is not None:
            d["jouw_antwoord"] = {"tekst": (v["tekst"] or "")[:1500], "onderwerp": v["onderwerp"], "datum": v["datum"],
                                  "aan": v["aan"], "message_id": v["message_id"]}
    return d


def oud_dict(store: Store, items: list) -> list[dict]:
    """Older email in Tidy up, met de plek waar 'Put in their folders' hem neerzet."""
    keuzes: dict = {}
    uit = []
    for r in items:
        d = met_antwoord(store, item_dict(r), r)
        it = store.item(r["id"])
        if it is not None:
            k = keuzes.setdefault(it["bron"], store.map_keuzes(it["bron"]))
            d["plek"] = plek_naam(kies_plek(store, it, k)[0])
        uit.append(d)
    return uit


def oud_tot(cfg: Config, store: Store) -> str | None:
    """Tot hoe ver terug attaché oudere mail al binnenhaalde (de vroegste over alle bronnen); None: nog niet."""
    standen = [store.laatst_opgehaald(f"oud:{b}") for b in cfg_bronnen(cfg)]
    vroegst = min((d for d in standen if d), default=None)
    return vroegst.isoformat(timespec="minutes") if vroegst else None


def projectkleuren(store: Store) -> dict:
    """Kleuren die je zelf koos per project (om je tags in Outlook te volgen), als {project: '#rrggbb'}."""
    try:
        d = json.loads(store.instelling("projectkleuren") or "{}")
        return {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}
    except ValueError:
        return {}


def ai_vandaag(store: Store) -> dict:
    """Hoe vaak attaché vandaag een model iets vroeg: per plek (Claude of deze Mac) en per taak."""
    begin = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")
    uit: dict = {"claude": 0, "lokaal": 0, "mislukt": 0, "taken": {}}
    for r in store.db.execute("SELECT waar, taak, ok, COUNT(*) AS n FROM ai_gebruik WHERE tijd >= ? "
                              "GROUP BY waar, taak, ok", (begin,)):
        uit[r["waar"]] = uit.get(r["waar"], 0) + r["n"]
        if not r["ok"]:
            uit["mislukt"] += r["n"]
        uit["taken"][r["taak"]] = uit["taken"].get(r["taak"], 0) + r["n"]
    return uit


def ai_overzicht(cfg: Config, store: Store, dagen: int = 7) -> dict:
    """Het logboek van modelgebruik voor Settings: wat er nu waarheen gaat, totalen per taak en model, en de laatste
    vragen. Alleen tijden, taken en modellen: de tekst van een vraag bewaart attaché nooit."""
    from .llm import TAAK_NAMEN, routes
    sinds = (datetime.now().astimezone() - timedelta(days=dagen)).isoformat(timespec="seconds")
    rijen = store.ai_gebruik(sinds)
    per_taak: dict = {}
    per_model: dict = {}
    for r in rijen:
        t = per_taak.setdefault(r["taak"], {"taak": r["taak"], "naam": TAAK_NAMEN.get(r["taak"], r["taak"]),
                                            "claude": 0, "lokaal": 0, "mislukt": 0, "seconden": 0.0})
        t[r["waar"]] = t.get(r["waar"], 0) + 1
        t["mislukt"] += 0 if r["ok"] else 1
        t["seconden"] += r["seconden"] or 0
        m = per_model.setdefault((r["waar"], r["model"] or ""), {"waar": r["waar"], "model": r["model"] or "",
                                                                  "backend": r["backend"], "n": 0, "laatst": r["tijd"]})
        m["n"] += 1
    for t in per_taak.values():
        n = t["claude"] + t["lokaal"]
        t["gemiddeld"] = round(t["seconden"] / n, 1) if n else None
    laatste_claude = next((r["model"] for r in rijen if r["waar"] == "claude" and r["model"]), None)
    return {
        "dagen": dagen,
        "instellingen": {"backend": cfg.backend,
                         "claude_model": cfg.claude_code_model if cfg.backend != "api" else cfg.model,
                         "claude_model_gezien": laatste_claude, "lokaal": cfg.lokaal_aan, "lokaal_model": cfg.lokaal_model,
                         "lokaal_server": cfg.lokaal_server},
        "routes": routes(cfg),
        "per_taak": sorted(per_taak.values(), key=lambda t: -(t["claude"] + t["lokaal"])),
        "per_model": sorted(per_model.values(), key=lambda m: -m["n"]),
        "totaal": {"claude": sum(1 for r in rijen if r["waar"] == "claude"),
                   "lokaal": sum(1 for r in rijen if r["waar"] == "lokaal"),
                   "mislukt": sum(1 for r in rijen if not r["ok"])},
        "recent": [{"tijd": r["tijd"], "taak": r["taak"], "naam": TAAK_NAMEN.get(r["taak"], r["taak"]), "waar": r["waar"],
                    "model": r["model"], "backend": r["backend"], "seconden": r["seconden"], "ok": bool(r["ok"]),
                    "fout": r["fout"], "aanleiding": r["aanleiding"], "onderwerp": r["onderwerp"]}
                   for r in rijen[:80]],
    }


def auto_kort(cfg: Config, store: Store) -> dict:
    """Voor Tidy up: hoeveel attaché vandaag zelf archiveerde, de voorstellen en wie er op je lijst staat."""
    from .automatisch import overzicht
    o = overzicht(cfg, store, dagen=0)
    return {k: o[k] for k in ("aan", "nieuwsbrieven", "vandaag", "limiet_bereikt", "daglimiet", "voorstellen")} | \
        {"afzenders": [a["adres"] for a in o["afzenders"]]}


def auto_afzender_keuze(cfg: Config, store: Store, adres: str, keuze: str) -> tuple[bool, str]:
    """Ja of Nee op een voorstel, Always archive in Tidy up, of Stop for this sender."""
    from .automatisch import nieuwsbrieven_aan
    from .pipeline import is_belangrijk
    adres = (adres or "").strip().lower()
    if "@" not in adres:
        return False, "Unknown sender"
    if keuze in ("ja", "altijd") and is_belangrijk(cfg, store, adres):
        return False, f"{adres} is an important sender, so attaché never archives their email automatically"
    if keuze == "nee":
        store.zet_auto_afzender(adres, "nee", "voorstel")
        return True, f"attaché won't suggest {adres} again"
    if keuze == "stop":
        store.zet_auto_afzender(adres, "gestopt", "jij")
        return True, f"attaché no longer archives email from {adres} automatically"
    if keuze not in ("ja", "altijd"):
        return False, "Unknown choice"
    store.zet_auto_afzender(adres, "aan", "voorstel" if keuze == "ja" else "jij")
    melding = f"Newsletters from {adres} are archived automatically from now on, unread"
    if not nieuwsbrieven_aan(cfg):
        melding += ". That starts once you switch on Archive newsletters automatically in Settings"
    elif not store.nieuwsbrief_van(adres):
        melding += ". None of their email was recognised as a newsletter yet, and only newsletters are archived"
    return True, melding


def cfg_bronnen(cfg: Config) -> list[str]:
    return [b.get("naam") for b in (cfg.bronnen or []) if b.get("naam")]


def verzamel(cfg: Config, store: Store, ophalen: dict, oud_ophalen: dict | None = None, opnieuw: dict | None = None) -> dict:
    werk = lees_werktijd(cfg.agenda)
    tellingen = {p: len(store.items(status="wacht", project=p)) for p in cfg.projecten}
    zelf = store.items(status="fout") + store.items(status="handmatig")
    return {
        "projecten": [{"naam": p, "wacht": tellingen[p]} for p in cfg.projecten],
        "wacht": [te_doen_dict(cfg, store, r) for r in store.items(status="wacht")],
        "zelf": [te_doen_dict(cfg, store, r) for r in zelf],
        "info": [met_antwoord(store, item_dict(r), r) for r in store.items(status="ter_info")[:100]],
        "overgeslagen": [{**met_antwoord(store, item_dict(r), r), "reden": r["reden"]} for r in store.items(status="genegeerd")[:100]],
        "taken": [taak_dict(store, t) for t in store.open_taken()],
        "afgerond": [taak_dict(store, t, mail=False) for t in store.afgeronde_taken()],
        "regels": [dict(r) for r in store.afzender_regels()],
        **afzender_voorstellen(store),
        "ophalen": {"bezig": ophalen["bezig"], "laatste": ophalen["laatste"]},
        "opnieuw": dict(opnieuw or {"bezig": False, "laatste": "", "voortgang": ""}),
        "claude_aanmelding": store.claude_aanmelding(),
        "achterstand": len(store.achterstand()) if cfg.opbergen_na_afhandelen else 0,
        "oud": oud_dict(store, store.items(status="oud")[:400]),
        "oud_aantal": len(store.items(status="oud")),
        "oud_tot": oud_tot(cfg, store),
        "oud_ophalen": dict(oud_ophalen or {"bezig": False, "laatste": "", "voortgang": ""}),
        "instellingen": {"anonimiseren": cfg.anonimiseren_aan, "lokaal": cfg.lokaal_aan, "lokaal_model": cfg.lokaal_model,
                         "lokaal_server": cfg.lokaal_server, "projectkleuren": projectkleuren(store),
                         "automatisch": cfg.auto_aan, "nieuwsbrieven_archiveren": cfg.nieuwsbrieven_archiveren},
        "automatisch": auto_kort(cfg, store),
        "categorieen": [{"naam": c["naam"], "kleur": c["kleur"]} for c in categorie_lijst(cfg)],
        "les_categorie": cfg.les_categorie if cfg.les_categorie in categorie_namen(cfg) else None,
        "ai_vandaag": ai_vandaag(store),
        "werktijd": {"begin": werk.begin.strftime("%H:%M"), "eind": werk.eind.strftime("%H:%M"), "dagen": sorted(werk.dagen)},
        "agenda_aan": bool((cfg.agenda or {}).get("kalender")),
        # per account: kan attaché zelf versturen (alleen Apple Mail), en gaat een antwoord naar iedereen of alleen de afzender
        "accounts": {(b.get("naam") or b.get("type")): {"versturen": b.get("type") == "applemail",
                                                        "allen": bool(b.get("allen_beantwoorden", False))}
                     for b in (cfg.bronnen or [])},
        "agenda_naam": (cfg.agenda or {}).get("kalender"),
        "vandaag_afgehandeld": store.vandaag_afgehandeld(),
        "volgende_ronde": volgende_ronde(cfg),
        "wacht_op": [wacht_dict(store, w) for w in store.wacht_op_lijst("wacht")],
        "ochtend": ochtend(cfg, store),
        "afgehandeld": [{**item_dict(r), "afgehandeld": r["afgehandeld"]} for r in store.afgehandeld_uit_te_doen()],
        "belangrijk": [{"adres": a, "vast": True} for a in cfg.belangrijk]
                      + [{"adres": r["adres"], "naam": r["naam"], "vast": False} for r in store.belangrijke()],
    }


# knoppen waarvan 'id' een mail is (en geen taak): het logboek van modelgebruik noemt dan die mail
MAIL_ACTIES = {"chat", "opnieuw", "antwoord-concept", "afspraak-voorstel", "afspraak-concept", "taak-voorstel", "taken-controleren"}


def maak_handler(cfg: Config, store: Store, bronnen: dict, llm_factory):
    token = secrets.token_urlsafe(24)
    pas_instellingen_toe(cfg, store)   # de keuzes uit het menu Settings over config.yaml heen
    db_pad = store.pad
    ophalen = {"bezig": False, "laatste": ""}
    oud_ophalen = {"bezig": False, "laatste": "", "voortgang": ""}
    opnieuw = {"bezig": False, "laatste": "", "voortgang": ""}   # Try again voor alle mail in Check yourself
    mail_slot = threading.Lock()  # Apple Mail krijgt één opdracht tegelijk
    agenda_cache: dict = {}
    mappen_cache: dict = {}   # bron -> lijst mappen; eenmaal per sessie opgehaald
    html_cache: dict = {}     # item-id -> veilige HTML

    def agenda():
        """Agenda pas koppelen als hij nodig is; een fout wordt onthouden tot de volgende poging."""
        if "agenda" not in agenda_cache or agenda_cache["agenda"] is None:
            agenda_cache["agenda"], agenda_cache["fout"] = maak_agenda(cfg)
        return agenda_cache["agenda"], agenda_cache["fout"]

    def taakvoorstel(store: Store, item_id: int | None, wens: str | None = None, project: str | None = None) -> dict:
        """Een voorstel voor een taak: uit een mail (item_id), of een taak die je zelf intypte (wens), met of zonder mail."""
        import inspect
        llm = llm_factory()
        it = store.item(item_id) if item_id is not None else None
        if item_id is not None and it is None:
            raise ValueError("unknown email")
        if it is None:   # zelf ingetypt, zonder mail
            project = project if project in cfg.projecten else "overig"
            if hasattr(llm, "plan_losse_taak"):
                voorstel = llm.plan_losse_taak(wens or "Task", project).model_dump()
            else:
                voorstel = {"titel": wens or "Task", "stappen": [], "minuten": 30, "deadline": None, "toelichting": ""}
            voorstel["titel"] = (wens or voorstel["titel"]).strip()
        else:
            project = it["project"]
            mail = Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                         onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst=it["tekst"] or "")
            if mag_naar_claude(cfg, mail):
                extra, _ = achtergrond_voor_item(cfg, store, it)
                kw = {"wens": wens} if wens and "wens" in inspect.signature(llm.plan_taak).parameters else {}
                plan = llm.plan_taak(mail, anonimiseer(cfg, mail.tekst), it["project"], achtergrond=extra or None, **kw)
                voorstel = plan.model_dump()
            else:
                voorstel = {"titel": f"Deal with: {mail.onderwerp}", "stappen": [], "minuten": 30,
                            "deadline": it["deadline"], "toelichting": "This sender is not sent to Claude, so the default is 30 minutes."}
            if wens:
                voorstel["titel"] = wens.strip()    # wat je zelf intypte, blijft de titel
            voorstel["deadline"] = voorstel["deadline"] or it["deadline"]
        voorstel["project"] = project
        if voorstel.get("deadline"):   # een nieuwe taak begint niet te laat: een verstreken deadline (uit de mail) vervalt
            try:
                dl = date.fromisoformat(str(voorstel["deadline"])[:10])
            except ValueError:
                dl = None
            if dl is None or dl < date.today():
                if dl is not None:
                    voorstel["toelichting"] = (f"{voorstel.get('toelichting') or ''} The deadline from the email "
                                               f"({dl.day} {dl:%b}) has passed, so the task has no deadline.").strip()
                voorstel["deadline"] = None
        factor, n = store.tijdfactor(project)
        if n >= 3 and abs(factor - 1) >= 0.1:
            voorstel["minuten"] = max(15, min(480, round(voorstel["minuten"] * factor / 15) * 15))
            voorstel["toelichting"] += (f" Adjusted by ×{factor:.1f}, because your last {n} tasks in {project} "
                                        f"took {'longer' if factor > 1 else 'less time'} than estimated.")
        ag, fout = agenda()
        voorstel["momenten"], voorstel["agenda_fout"] = [], fout
        werk = lees_werktijd(cfg.agenda)
        voorstel["werktijd"] = {"begin": werk.begin.strftime("%H:%M"), "eind": werk.eind.strftime("%H:%M"),
                                "dagen": sorted(werk.dagen)}
        if ag is not None:
            nu = datetime.now().astimezone()
            try:
                dl = date.fromisoformat(voorstel["deadline"]) if voorstel["deadline"] else None
            except ValueError:
                dl = None
            try:
                bezet = ag.bezet(nu, nu + timedelta(days=werk.dagen_vooruit + 1))
                momenten = vrije_momenten(bezet, voorstel["minuten"], nu, werk, dl)
                if not momenten and dl:  # vóór de deadline is niets vrij: kijk erna
                    momenten = vrije_momenten(bezet, voorstel["minuten"], nu, werk, None)
                voorstel["momenten"] = [m.isoformat(timespec="minutes") for m in momenten]
            except Exception as ex:
                voorstel["agenda_fout"] = f"Could not read the calendar: {ex}"
        return voorstel

    def ophalen_op_achtergrond():
        try:
            rest: dict = {}
            res = run(cfg, Store(db_pad), bronnen, llm_factory(), voortgang=rest, agenda=lambda: agenda()[0])
            ophalen["laatste"] = ", ".join(
                f"{k}: failed" if v < 0 else f"{k}: {v} new" + (f", {rest[k]} still to go" if rest.get(k) else "")
                for k, v in res.items())
        except RondeBezig as ex:
            ophalen["laatste"] = str(ex)
        except Exception as ex:
            ophalen["laatste"] = f"getting mail failed: {ex}"
        finally:
            ophalen["bezig"] = False

    def opnieuw_op_achtergrond():
        try:
            with aanleiding("opnieuw-alles"):
                r = probeer_alles_opnieuw(cfg, Store(db_pad), llm_factory(), agenda=lambda: agenda()[0], voortgang=opnieuw)
            if r["aanmelding"] and not r["gelukt"]:
                opnieuw["laatste"] = "Your Claude sign-in has still expired. In Terminal, run claude auth login first"
            else:
                delen = [f"Claude handled {r['gelukt']} of {r['totaal']} " + ("email" if r["totaal"] == 1 else "emails")]
                if r["mislukt"]:
                    delen.append(f"{r['mislukt']} still failed")
                if r["aanmelding"]:
                    delen.append("stopped because your sign-in has expired again")
                opnieuw["laatste"] = "; ".join(delen)
        except Exception as ex:
            opnieuw["laatste"] = f"Try again failed: {ex}"
        finally:
            opnieuw["bezig"], opnieuw["voortgang"] = False, ""

    def oude_mail_op_achtergrond(dagen: int, met_claude: bool, alles: bool = False):
        voortgang: dict = {}
        try:
            def toon():   # voortgang voor de pagina, terwijl hij bezig is
                while oud_ophalen["bezig"]:
                    oud_ophalen["voortgang"] = ", ".join(voortgang.values())
                    time.sleep(1)
            threading.Thread(target=toon, daemon=True).start()
            with aanleiding("oude-mail"):
                res = haal_oude_mail(cfg, Store(db_pad), bronnen, dagen=dagen, llm=llm_factory() if met_claude else None,
                                     voortgang=voortgang, alles=alles, maximum=400 if alles else 150)
            delen = []
            dag = lambda d: f"{d.day} {d:%b}"
            for naam, r in res.items():
                if r["nieuw"] < 0:
                    delen.append(f"{naam}: failed")
                    continue
                periode = (f"before {dag(r['tot_was'])}" if alles and r.get("tot_was") else
                           f"{dag(r['van'])} to {dag(r['tot_was'])}" if r.get("van") and r.get("tot_was") else "that period")
                if r["nieuw"]:
                    delen.append(f"{r['nieuw']} older " + ("email" if r["nieuw"] == 1 else "emails") + f" from {periode}, "
                                 "under Older email below" + (f"; {r['rest']} more in this period" if r["rest"] else ""))
                elif r.get("venster"):
                    delen.append(f"Nothing new from {periode}: the {r['venster']} "
                                 + ("email" if r["venster"] == 1 else "emails")
                                 + " in your inbox from then are already in attaché (To do, Tidy up or Handled)")
                else:
                    delen.append(f"No email in your inbox from {periode}")
            oud_ophalen["laatste"] = "; ".join(delen) or "No older email found"
            oud_ophalen["nieuw"] = sum(max(0, r["nieuw"]) for r in res.values())
        except RondeBezig as ex:
            oud_ophalen["laatste"] = str(ex)
        except Exception as ex:
            oud_ophalen["laatste"] = f"bringing in older email failed: {ex}"
        finally:
            oud_ophalen["bezig"] = False
            oud_ophalen["voortgang"] = ""

    indelen = {"bezig": False}
    indelen_slot = threading.Lock()

    def deel_in_op_achtergrond(afspraken: list[dict]) -> bool:
        """Afspraken die de app nog niet kent laten indelen door Claude, op de achtergrond, één keer per reeks.
        Niets van organisatoren of titels op de lijst 'nooit naar Claude'; notities kort en zonder links."""
        import re as _re
        if not indelen_slot.acquire(blocking=False):
            return True   # loopt al
        indelen["bezig"] = True

        def werk():
            st = Store(db_pad)
            AI_AANLEIDING.set({"aanleiding": "agenda", "sleutel": None})   # eigen draad: eigen aanleiding
            try:
                gezien, stukken = set(), []
                for a in afspraken:
                    sleutel = afspraak_sleutel(a)
                    org = a.get("organisator") or {}
                    proef = Email(bron="", bron_id="", van=org.get("adres") or org.get("naam") or "", aan="",
                                  onderwerp=a.get("titel") or "", datum=datetime.now().astimezone(), tekst="")
                    if sleutel in gezien or not mag_naar_claude(cfg, proef) or not mag_agenda_naar_claude(cfg.agenda, a):
                        continue   # ook geen afspraken uit je gezins- of privé-agenda
                    gezien.add(sleutel)
                    dl = [d for d in a.get("deelnemers") or [] if not d.get("ik")]
                    notities = _re.sub(r"https?://\S+", "", a.get("notities") or "")[:300].strip()
                    stukken.append((sleutel, a.get("titel"), {
                        "titel": anonimiseer(cfg, a.get("titel") or ""), "locatie": a.get("locatie"),
                        "organisator": org.get("naam") or org.get("adres"),
                        "deelnemers": f"{len(dl)} anderen" + (f", bijvoorbeeld {', '.join(d.get('naam') or d.get('adres', '') for d in dl[:6])}" if dl else ""),
                        "herhaalt": "ja" if a.get("herhaalt") else "nee", "agenda": a.get("kalender"),
                        "duur": f"{int((a['eind'] - a['start']).total_seconds() // 60)} minuten",
                        "notities": anonimiseer(cfg, notities)}))
                llm = llm_factory()
                if not hasattr(llm, "deel_afspraken_in"):
                    return
                for begin in range(0, len(stukken), 20):
                    groep = stukken[begin:begin + 20]
                    uit = llm.deel_afspraken_in([{"nr": i, **velden} for i, (_, _, velden) in enumerate(groep)])
                    for r in uit:
                        if 0 <= int(r.get("nr", -1)) < len(groep) and r.get("soort") in SOORTEN:
                            sleutel, titel, _ = groep[int(r["nr"])]
                            st.zet_afspraak_soort(sleutel, r["soort"], (r.get("reden") or "")[:120], "claude", titel)
            except Exception as e:
                logging.getLogger("mailagent").warning("afspraken indelen: %s", e)
            finally:
                indelen["bezig"] = False
                indelen_slot.release()
        threading.Thread(target=werk, daemon=True).start()
        return True

    def bewaak_belangrijk() -> int:
        """Eén keer kijken: nieuwe mail van een belangrijke afzender? Dan een melding op je Mac, en meteen
        een ronde zodat hij met concept in Te doen staat. Zonder Claude; alleen afzender en onderwerp."""
        st = Store(db_pad)
        gevonden = 0
        for naam, bron in bronnen.items():
            if not hasattr(bron, "recente"):
                continue
            try:
                with mail_slot:
                    recent = bron.recente(cfg.meldingen_minuten * 60 + 300)
            except Exception as e:
                logging.getLogger("mailagent").warning("bewaking %s: %s", naam, e)
                continue
            for bid, van, onderwerp in recent:
                sleutel = f"{naam}:{bid}"
                if st.is_gemeld(sleutel) or not is_belangrijk(cfg, st, van):
                    continue
                st.zet_gemeld(sleutel)
                meld(f"Email from {van.split('<')[0].strip() or van}", onderwerp or "(no subject)")
                gevonden += 1
        if gevonden and not ophalen["bezig"]:
            ophalen["bezig"], ophalen["laatste"] = True, ""
            threading.Thread(target=ophalen_op_achtergrond, daemon=True).start()
        return gevonden

    def start_opruimen() -> None:
        """Mail die je via de app beantwoordde naar het archief zodra het antwoord verstuurd is. Een antwoord van
        het afgelopen halfuur bekijkt hij elke minuut, oudere elke tien minuten."""
        def lus():
            tik = 0
            while True:
                try:
                    st = Store(db_pad)
                    rijen = st.op_te_ruimen(cfg.terugkijken_dagen)
                    grens = (datetime.now().astimezone() - timedelta(minutes=30)).isoformat(timespec="seconds")
                    ids = [r["id"] for r in rijen if tik % 10 == 0 or (r["afgehandeld"] or "") >= grens]
                    if ids:
                        n = ruim_beantwoord_op(cfg, st, bronnen, item_ids=ids, slot=mail_slot)
                        if n:
                            logging.getLogger("mailagent").info("%d beantwoorde mail(s) gearchiveerd", n)
                except Exception as e:
                    logging.getLogger("mailagent").warning("opruimen: %s", e)
                tik += 1
                time.sleep(60)
        threading.Thread(target=lus, daemon=True).start()

    def start_bewaking() -> None:
        def lus():
            while True:
                if 7 <= datetime.now().hour < 22:
                    try:
                        bewaak_belangrijk()
                    except Exception as e:
                        logging.getLogger("mailagent").warning("bewaking: %s", e)
                time.sleep(cfg.meldingen_minuten * 60)
        threading.Thread(target=lus, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # geen mailinhoud in de terminal
            pass

        def _stuur(self, body: str | bytes, status: int = 200, soort: str = "text/html; charset=utf-8"):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", soort)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            try:
                self.end_headers()
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass  # browser was al weg; de actie zelf is wel uitgevoerd

        def _json(self, obj: dict, status: int = 200):
            self._stuur(json.dumps(obj, ensure_ascii=False), status, "application/json; charset=utf-8")

        def _eigen_adressen(self) -> set[str]:
            poort = self.server.server_address[1]
            namen = {"127.0.0.1", "localhost", "[::1]", cfg.web_host}
            return {f"{n}:{poort}" for n in namen}

        def _host_ok(self) -> bool:
            """Alleen verzoeken die echt voor 127.0.0.1/localhost bedoeld zijn (DNS-rebinding)."""
            return (self.headers.get("Host") or "").strip().lower() in self._eigen_adressen()

        def _origin_ok(self) -> bool:
            """Een browser stuurt bij POST een Origin mee; die moet deze app zelf zijn."""
            origin = (self.headers.get("Origin") or "").strip().lower()
            return not origin or origin in {f"http://{a}" for a in self._eigen_adressen()}

        def _token_ok(self) -> bool:
            return secrets.compare_digest(self.headers.get("X-Token", ""), token)

        def _weiger(self, status: int = 403):
            return self._json({"ok": False, "melding": "Invalid session. Reload the page."}, status)

        def do_GET(self):
            if not self._host_ok():
                return self._stuur("Unknown address", 421, "text/plain; charset=utf-8")
            pad = urlparse(self.path).path
            if pad == "/":
                html = APP_HTML.read_text(encoding="utf-8").replace("__TOKEN__", token)
                return self._stuur(html)
            if pad in BESTANDEN:                      # logo en iconen: geen mail, dus geen sessiesleutel nodig
                naam, soort = BESTANDEN[pad]
                return self._stuur((APP_HTML.parent / naam).read_bytes(), soort=soort)
            if pad.startswith("/api/") and not self._token_ok():
                return self._weiger()
            store = Store(db_pad)  # eigen verbinding per verzoek: verzoeken lopen naast elkaar
            if pad == "/api/data":
                return self._json(verzamel(cfg, store, ophalen, oud_ophalen, opnieuw))
            if pad == "/api/overzicht.md":
                return self._stuur(overzicht(cfg, store), soort="text/markdown; charset=utf-8")
            self._stuur("Not found", 404, "text/plain; charset=utf-8")

        def do_POST(self):
            if not self._host_ok():
                return self._stuur("Unknown address", 421, "text/plain; charset=utf-8")
            if not self._origin_ok() or not self._token_ok():
                return self._weiger()
            lengte = int(self.headers.get("Content-Length", 0) or 0)
            try:
                v = json.loads(self.rfile.read(lengte) or b"{}")
            except json.JSONDecodeError:
                return self._json({"ok": False, "melding": "Invalid request"}, 400)
            actie = urlparse(self.path).path.removeprefix("/api/")
            store = Store(db_pad)
            # voor het logboek van modelgebruik: welke knop, en over welke mail (elk verzoek heeft een eigen draad)
            sleutel_ = None
            if actie in MAIL_ACTIES and str(v.get("id") or "").isdigit():
                r_ = store.db.execute("SELECT sleutel FROM items WHERE id=?", (int(v["id"]),)).fetchone()
                sleutel_ = r_["sleutel"] if r_ else None
            AI_AANLEIDING.set({"aanleiding": actie, "sleutel": sleutel_})
            try:
                if actie == "goedkeuren":
                    with mail_slot:
                        melding = keur_goed(store, bronnen, int(v["id"]), v.get("concept"), v.get("taken"),
                                            verzenden=bool(v.get("verzenden")))
                    if v.get("verzenden") and store.item(int(v["id"]))["status"] != "verzonden":
                        return self._json({"ok": False, "melding": melding})
                    if v.get("verzenden") and cfg.opruimen_na_antwoord:   # verstuurd: meteen naar het archief
                        threading.Thread(target=lambda i=int(v["id"]): ruim_beantwoord_op(
                            cfg, Store(db_pad), bronnen, item_ids=[i], slot=mail_slot), daemon=True).start()
                        melding += "; the email goes to your archive"
                elif actie == "gedaan":
                    melding = markeer_gedaan(store, int(v["id"]))
                    plek = None
                    if cfg.opbergen_na_afhandelen and v.get("opbergen", True):   # meteen naar de plek waar hij hoort
                        plek = berg_op(cfg, store, bronnen, [int(v["id"])], slot=mail_slot).get(int(v["id"]))
                    return self._json({"ok": True, "melding": melding, "plek": plek, "plek_naam": plek_naam(plek)})
                elif actie == "niet-gedaan":
                    with mail_slot:
                        melding = zet_gedaan_terug(store, int(v["id"]), bronnen)
                elif actie == "gelezen":
                    it = store.item(int(v["id"]))
                    bron = bronnen.get(it["bron"]) if it is not None else None
                    if it is not None and not it["gelezen"] and bron is not None and hasattr(bron, "markeer_gelezen"):
                        store.zet_gelezen(it["id"])
                        def gelezen(bid=it["bron_id"], mid=it["thread_id"], b=bron):
                            try:
                                with mail_slot:
                                    b.markeer_gelezen([(bid, mid)])
                            except Exception as e:
                                logging.getLogger("mailagent").warning("op gelezen zetten: %s", e)
                        threading.Thread(target=gelezen, daemon=True).start()
                    melding = ""
                elif actie == "achterstand":
                    ids = store.achterstand()
                    plekken = berg_op(cfg, store, bronnen, ids, slot=mail_slot)
                    in_map = sum(1 for p in plekken.values() if p and p.startswith("map:"))
                    archief = sum(1 for p in plekken.values() if p == "archief")
                    if not in_map and not archief:
                        melding = "Nothing to tidy up: that email is no longer in your inbox"
                    else:
                        delen = ([f"{in_map} in {'its folder' if in_map == 1 else 'their folders'}"] if in_map else []) + \
                                ([f"{archief} in your archive"] if archief else [])
                        melding = (f"{in_map + archief} " + ("email" if in_map + archief == 1 else "emails") + " tidied up: "
                                   + " and ".join(delen))
                elif actie == "afwijzen":
                    wijs_af(store, int(v["id"]))
                    melding = "Marked as a wrong suggestion"
                elif actie == "niet-afgewezen":
                    melding = zet_afwijzen_terug(store, int(v["id"]))
                elif actie in ("taak-klaar", "taak-heropen"):
                    klaar = actie == "taak-klaar"
                    (store.taak_klaar if klaar else store.taak_heropen)(int(v["id"]))
                    melding = "Task ticked off" if klaar else "Task restored"
                    t = store.taak(int(v["id"]))
                    if cfg.vlag_aan and t is not None and t["item_id"]:
                        def vlag(item_id=t["item_id"], aan=not klaar):
                            with mail_slot:
                                markeer_mail(Store(db_pad), bronnen, item_id, aan, cfg.vlag_kleur)
                        threading.Thread(target=vlag, daemon=True).start()   # niet wachten op Apple Mail
                elif actie == "verstuurd-openen":
                    v_ = store.verstuurd_bericht(str(v.get("message_id") or ""))
                    mid = (v_["message_id"] or "").strip().strip("<>") if v_ else ""
                    if not mid:
                        return self._json({"ok": False, "melding": "That sent email is not known to attaché"})
                    subprocess.run(["open", f"message://%3c{mid}%3e"], check=False, timeout=20)
                    melding = ""
                elif actie == "mail-openen":
                    it = store.item(int(v["id"]))
                    mid = (it["thread_id"] or "").strip().strip("<>") if it else ""
                    if not mid:
                        return self._json({"ok": False, "melding": "This email can't be opened in Mail"})
                    subprocess.run(["open", f"message://%3c{mid}%3e"], check=False, timeout=20)
                    melding = ""
                elif actie == "antwoord-concept":
                    it = store.item(int(v["id"]))
                    mail = Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                                 onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst=it["tekst"] or "")
                    if not mag_naar_claude(cfg, mail):
                        return self._json({"ok": False, "melding": "This sender is not sent to Claude, so write the reply yourself"})
                    s = Sortering(project=it["project"], actie="antwoorden", prioriteit=it["prioriteit"],
                                  deadline=it["deadline"], samenvatting=it["samenvatting"] or it["onderwerp"], reden="")
                    extra, context = achtergrond_voor_item(cfg, store, it)
                    llm = llm_factory()
                    tekst_a = anonimiseer(cfg, mail.tekst)
                    check = None
                    if lijkt_afspraak(it["actie"], mail.tekst):
                        ag, _ = agenda()
                        if ag is not None:
                            try:
                                verzoek = json.loads(it["afspraak"]) if it["afspraak"] else llm.afspraak_uit_mail(mail, tekst_a, extra or None)
                                store.zet_afspraak_verzoek(it["id"], verzoek)
                                check = agenda_check(cfg, ag, verzoek)
                                context = context + [{"soort": "agenda", **check["telling"]}]
                            except Exception as ex:
                                logging.getLogger("mailagent").warning("agenda nakijken: %s", ex)
                    # 'Rewrite with these choices': wat je in de open punten koos, en je huidige concept
                    keuzes = [{"vraag": str(k.get("vraag", ""))[:300], "antwoord": anonimiseer(cfg, str(k.get("antwoord", "")))[:500]}
                              for k in (v.get("keuzes") or []) if str(k.get("antwoord", "")).strip()] or None
                    huidig = anonimiseer(cfg, v["concept"]) if keuzes and (v.get("concept") or "").strip() else None
                    u = llm.werk_uit(mail, tekst_a, s, stijlvoorbeelden(cfg, store, mail, it["project"]),
                                     achtergrond=extra or None, agenda_check=check["blok"] if check else None,
                                     keuzes=keuzes, huidig_concept=huidig)
                    if context:
                        store.zet_context(it["id"], context)
                    if not (u.concept_antwoord or "").strip():
                        return self._json({"ok": False, "melding": "Claude found no reply was needed and wrote no draft"})
                    concept = u.concept_antwoord.strip()
                    punten = [p.model_dump() for p in schone_open_punten(concept, u.open_punten)]
                    store.zet_concept(it["id"], concept, vragen=u.vragen_aan_jou or "", open_punten=punten)
                    return self._json({"ok": True, "concept": concept, "vragen": u.vragen_aan_jou, "open_punten": punten})
                elif actie == "taken-klaarzetten":
                    item_id = int(v["id"])
                    melding, ids = zet_taken_klaar(store, bronnen, item_id, v.get("concept"), v.get("taken") or [])
                    with mail_slot:           # eerst de vlag, dan pas opbergen: de vlag zoekt de mail in je inbox
                        if cfg.vlag_aan:
                            markeer_mail(store, bronnen, item_id, True, cfg.vlag_kleur)
                    plek = berg_op(cfg, store, bronnen, [item_id], slot=mail_slot).get(item_id)
                    if plek:
                        melding += f"; the email is in {plek_naam(plek)}"
                    return self._json({"ok": True, "melding": melding, "taken": ids})
                elif actie == "taken-controleren":
                    tel = controleer_uitgaand(cfg, store, bronnen, llm_factory(), slot=mail_slot)
                    delen = []
                    if tel["taken"]:
                        delen.append("1 task looks done already" if tel["taken"] == 1 else f"{tel['taken']} tasks look done already")
                    if tel["beantwoord"]:
                        delen.append("1 email in To do looks answered already" if tel["beantwoord"] == 1
                                     else f"{tel['beantwoord']} emails in To do look answered already")
                    if tel["wacht_opgelost"]:
                        delen.append(f"{tel['wacht_opgelost']} awaited " + ("reply came in" if tel["wacht_opgelost"] == 1 else "replies came in"))
                    melding = "; ".join(delen) or "Nothing new found"
                elif actie == "niet-beantwoord":
                    store.wis_lijkt_beantwoord(int(v["id"]))
                    melding = "Stays in To do"
                elif actie == "belangrijk":
                    adres = (v.get("adres") or "").strip().lower()
                    if not adres:
                        return self._json({"ok": False, "melding": "No address"})
                    if v.get("aan", True):
                        store.zet_belangrijk(adres, v.get("naam"))
                        melding = f"{v.get('naam') or adres} is now an important sender"
                    else:
                        if adres in cfg.belangrijk:
                            return self._json({"ok": False, "melding": "This address is listed under belangrijk: in config.yaml; remove it there"})
                        store.verwijder_belangrijk(adres)
                        melding = f"{v.get('naam') or adres} is no longer an important sender"
                elif actie in ("wacht-klaar", "wacht-later", "wacht-terug"):
                    w = store.wacht_op(int(v["id"]))
                    if w is None:
                        return self._json({"ok": False, "melding": "Not found"})
                    if actie == "wacht-klaar":
                        store.zet_wacht_op(w["id"], status="klaar")
                        melding = "Off the list"
                    elif actie == "wacht-terug":
                        store.zet_wacht_op(w["id"], status="wacht")
                        melding = "Back on the list"
                    else:
                        dagen = int(v.get("werkdagen") or 3)
                        terug = plus_werkdagen(date.today(), dagen, lees_werktijd(cfg.agenda).dagen)
                        store.zet_wacht_op(w["id"], herinner_op=terug.isoformat())
                        melding = f"Comes back on {terug.day} {terug:%b}"
                elif actie == "wacht-herinnering":
                    w = store.wacht_op(int(v["id"]))
                    if w is None:
                        return self._json({"ok": False, "melding": "Not found"})
                    if not (w["tekst"] or "").strip():
                        return self._json({"ok": False, "melding": "The text of your email has not been saved yet; that happens in the next round. Until then, open it in Mail"})
                    ontv = Email(bron="", bron_id="", van=w["aan"] or "", aan="", onderwerp=w["onderwerp"] or "",
                                 datum=datetime.now().astimezone(), tekst="")
                    if not mag_naar_claude(cfg, ontv):
                        return self._json({"ok": False, "melding": "This recipient is not sent to Claude, so write the reminder yourself"})
                    werk = lees_werktijd(cfg.agenda)
                    dagen, d = 0, datetime.fromisoformat(w["verstuurd"]).date()
                    while d < date.today():
                        d += timedelta(days=1)
                        dagen += d.isoweekday() in werk.dagen
                    concept = llm_factory().herinnering(w["aan"] or "", w["onderwerp"] or "",
                                                        anonimiseer(cfg, w["tekst"]), dagen)
                    store.zet_wacht_concept(w["id"], concept)
                    return self._json({"ok": True, "concept": concept})
                elif actie == "wacht-concept":
                    store.zet_wacht_concept(int(v["id"]), v.get("concept") or "")
                    melding = ""
                elif actie == "wacht-openen":
                    w = store.wacht_op(int(v["id"]))
                    mid = (w["message_id"] or "").strip().strip("<>") if w else ""
                    if not mid:
                        return self._json({"ok": False, "melding": "This email can't be opened in Mail"})
                    subprocess.run(["open", f"message://%3c{mid}%3e"], check=False, timeout=20)
                    melding = ""
                elif actie == "taak-niet-klaar":
                    store.wis_lijkt_klaar(int(v["id"]))
                    melding = "Stays open"
                elif actie == "taken-terug":
                    item_id = int(v["id"])
                    melding = zet_taken_klaar_terug(store, bronnen, item_id, [int(x) for x in v.get("taken", [])])
                    if cfg.vlag_aan and not any(t["item_id"] == item_id for t in store.open_taken()):
                        def vlag_weg(item_id=item_id):
                            with mail_slot:
                                markeer_mail(Store(db_pad), bronnen, item_id, False, cfg.vlag_kleur)
                        threading.Thread(target=vlag_weg, daemon=True).start()
                elif actie == "antwoord-openen":
                    with mail_slot:
                        melding = open_antwoord(store, bronnen, int(v["id"]), v.get("tekst", ""))
                elif actie == "verplaats":
                    ids = [int(x) for x in v.get("ids", [])]
                    if not ids:
                        return self._json({"ok": False, "melding": "Nothing selected"})
                    if v.get("doel") == "overslaan":
                        # Skip sender: voortaan zonder Claude in Skipped; hun mail die er nu staat gaat daar ook heen
                        adressen, verplaatst = set(), []
                        for i in ids:
                            it = store.item(i)
                            if it:
                                adres = afzender_adres(it["van"])
                                adressen.add(adres)
                                store.zet_afzender_regel(adres, "negeren", it["project"])
                                if it["status"] in ("ter_info", "oud", "wacht", "handmatig"):
                                    store.bewaar_vorige_status(i, it["status"])
                                    store.zet_status(i, "genegeerd")
                                    verplaatst.append(i)
                        melding = ((f"{len(adressen)} senders are" if len(adressen) != 1 else "This sender is")
                                   + " skipped from now on: their email goes to Skipped, without Claude")
                        return self._json({"ok": True, "melding": melding, "adressen": sorted(adressen), "items": verplaatst})
                    elif v.get("doel") == "slim":   # Put in their folders: elke mail naar zijn eigen plek
                        with mail_slot:
                            melding = berg_slim_op(store, bronnen, ids)
                    else:
                        with mail_slot:
                            melding = verplaats_items(store, bronnen, ids, v.get("doel", ""))
                        if "failed" in melding:
                            return self._json({"ok": False, "melding": melding})
                elif actie == "taak-voorstel":
                    item_id = int(v["id"]) if v.get("id") not in (None, "") else None
                    return self._json({"ok": True, "voorstel": taakvoorstel(store, item_id, (v.get("wens") or "").strip()[:300] or None,
                                                                           v.get("project"))})
                elif actie == "taken-in-agenda":   # staan de voorgestelde taken al in je agenda? Alleen op deze Mac
                    from .pipeline import taken_in_agenda
                    it = store.item(int(v["id"]))
                    teksten = [str(t or "")[:300] for t in (v.get("taken") or [])][:12]
                    if it is None:
                        return self._json({"ok": False, "melding": "email not found"})
                    ag, _ = agenda()
                    return self._json({"ok": True, "treffers": taken_in_agenda(cfg, store, ag, it, teksten)})
                elif actie == "taak-zoek-mail":   # mail die bij een ingetypte taak kan horen; zonder Claude
                    from .pipeline import mail_bij_taak
                    return self._json({"ok": True, "mails": mail_bij_taak(store, str(v.get("tekst") or "")[:300])})
                elif actie == "dag":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout})
                    dag = date.fromisoformat(v["datum"])
                    van = datetime.combine(dag, datetime.min.time()).astimezone()
                    tot = van + timedelta(days=1)
                    verzet = 0
                    if hasattr(ag, "afspraken"):
                        lijst = ag.afspraken(van, tot)
                        try:   # taken waarvan je de afspraak in Outlook of Agenda verzette: de nieuwe tijd
                            verzet = volg_verzette_afspraken(store, ag, dag, lijst)
                        except Exception as e:
                            logging.getLogger("mailagent").warning("verzette afspraken volgen: %s", e)
                    else:
                        lijst = [{"titel": "Bezet", "start": b, "eind": e, "heledag": False, "vrij": False, "kalender": ""}
                                 for b, e in ag.bezet(van, tot)]
                    lessen = (cfg.agenda or {}).get("lessen") or {}
                    regels, geleerd = store.les_regels(), store.afspraak_soorten()
                    uit, onbekend = [], []
                    for a in lijst:
                        sleutel = afspraak_sleutel(a)
                        g = geleerd.get(sleutel)
                        soort, waarom = soort_bepalen(a, lessen, regels, g)
                        if g is None and not a.get("heledag") and not a.get("vrij") and not (a.get("id") and store.voorlopig(a["id"])):
                            onbekend.append(a)
                        uit.append({**a, "start": a["start"].isoformat(timespec="minutes"),
                                    "eind": a["eind"].isoformat(timespec="minutes"), "sleutel": sleutel,
                                    "voorlopig": bool(a.get("id")) and store.voorlopig(a["id"]) is not None,
                                    "soort": soort, "soort_waarom": waarom,
                                    "soort_door": "rooster" if waarom == ROOSTER_WAAROM else (g or {}).get("door", ""),
                                    "les_regel": les_regel_bij(a, regels)})
                    bezig = deel_in_op_achtergrond(onbekend) if onbekend else indelen["bezig"]
                    return self._json({"ok": True, "afspraken": uit, "bezig": bool(bezig), "taken_verzet": verzet})
                elif actie == "zoek":
                    res = store.zoek(str(v.get("q") or "")[:200])
                    return self._json({"ok": True,
                                       "mail": [{**item_dict(r), "afgehandeld": r["afgehandeld"]} for r in res["mail"]],
                                       "taken": [{"id": t["id"], "omschrijving": t["omschrijving"], "gepland": t["gepland"],
                                                  "klaar": t["klaar"], "project": t["project"], "item_id": t["item_id"]} for t in res["taken"]],
                                       "wacht": [{"id": w["id"], "onderwerp": w["onderwerp"], "aan": w["aan"], "verstuurd": w["verstuurd"]}
                                                 for w in res["wacht"]]})
                elif actie == "item-detail":
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    taken = [dict(t) for t in store.db.execute("SELECT * FROM taken WHERE item_id=? ORDER BY id", (it["id"],))]
                    return self._json({"ok": True, "mail": {**item_dict(it, True), "eigen_antwoord": it["eigen_antwoord"],
                                                            "afgehandeld": it["afgehandeld"], "taken_db": taken}})
                elif actie == "terug-naar-te-doen":
                    with mail_slot:
                        melding = terug_naar_te_doen(store, bronnen, int(v["id"]))
                elif actie == "afspraak-voorstel":
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    mail = Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                                 onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst=it["tekst"] or "")
                    verzoek = json.loads(it["afspraak"]) if it["afspraak"] and not v.get("opnieuw") else None
                    if verzoek is None:
                        if not mag_naar_claude(cfg, mail):
                            return self._json({"ok": False, "melding": "This sender is not sent to Claude, so schedule the meeting yourself"})
                        extra, _ = achtergrond_voor_item(cfg, store, it)
                        verzoek = llm_factory().afspraak_uit_mail(mail, anonimiseer(cfg, mail.tekst), extra or None)
                        store.zet_afspraak_verzoek(it["id"], verzoek)
                    morgen = date.today() + timedelta(days=1)
                    def dag(x, standaard):
                        try:
                            return date.fromisoformat(str(x)[:10]) if x else standaard
                        except ValueError:
                            return standaard
                    vanaf = dag(v.get("vanaf"), max(morgen, dag(verzoek.get("vroegst"), morgen)))
                    uiterlijk = dag(v.get("uiterlijk"), dag(verzoek.get("uiterlijk"), vanaf + timedelta(days=14)))
                    if uiterlijk < vanaf:
                        uiterlijk = vanaf + timedelta(days=7)
                    duur = max(15, min(480, int(v.get("duur") or verzoek.get("duur_minuten") or 30)))
                    dagdeel = v.get("dagdeel") if v.get("dagdeel") in ("ochtend", "middag") else ""
                    ag, fout = agenda()
                    momenten = afspraak_momenten(cfg, ag, verzoek, vanaf, uiterlijk, dagdeel, duur) if ag else {"voorgesteld": [], "vrij": []}
                    return self._json({"ok": True, "verzoek": verzoek, **momenten, "agenda_fout": fout if ag is None else None,
                                       "vw": {"vanaf": vanaf.isoformat(), "uiterlijk": uiterlijk.isoformat(), "dagdeel": dagdeel, "duur": duur}})
                elif actie == "afspraak-concept":
                    it = store.item(int(v["id"]))
                    mail = Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                                 onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst=it["tekst"] or "")
                    if not mag_naar_claude(cfg, mail):
                        return self._json({"ok": False, "melding": "This sender is not sent to Claude, so add the times to your reply yourself"})
                    concept = llm_factory().concept_met_momenten(
                        mail, anonimiseer(cfg, mail.tekst), v.get("concept") or it["concept"] or "",
                        [str(m) for m in v.get("momenten", [])], [str(m) for m in v.get("niet", [])], v.get("locatie"))
                    store.zet_concept(it["id"], concept)
                    return self._json({"ok": True, "concept": concept})
                elif actie == "chat":
                    # de chat onder een open mail: een antwoord, en hoogstens één wijziging die de app al heeft nagekeken
                    from .chat import chat_beurt
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    ag, _ = agenda()
                    try:
                        uit = chat_beurt(cfg, store, llm_factory(), ag, it, v.get("berichten") or [], str(v.get("doel") or "concept"),
                                         str(v.get("concept") or ""), v.get("afspraak") if isinstance(v.get("afspraak"), dict) else None,
                                         v.get("deelnemers") or [], bron=bronnen.get(it["bron"]))
                    except Exception as e:
                        logging.getLogger("mailagent").warning("chat: %s", e)
                        return self._json({"ok": False, "melding": f"Claude could not answer this time ({str(e)[:160]}). Try again."})
                    if uit.get("ok") and uit["wijziging"]["veld"] == "concept":
                        store.zet_concept(it["id"], uit["wijziging"]["concept"])
                    return self._json(uit)
                elif actie == "concept-zetten":   # Undo in de chat: het vorige concept terug
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    store.zet_concept(it["id"], str(v.get("concept") or ""))
                    melding = ""
                elif actie == "afspraak-vasthouden":
                    ag, fout = agenda()
                    with mail_slot:
                        melding = houd_vast(store, ag, int(v["id"]), [str(m) for m in v.get("momenten", [])],
                                            int(v.get("duur") or 30), v.get("onderwerp") or "Afspraak", v.get("met") or "")
                elif actie in ("voorlopig-bevestig", "voorlopig-vrij"):
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    with mail_slot:
                        melding = (bevestig_voorlopig if actie == "voorlopig-bevestig" else geef_voorlopig_vrij)(store, ag, v["afspraak"])
                    melding = melding[:1].upper() + melding[1:]
                elif actie == "afspraak-soort":
                    sleutel = v.get("sleutel") or ""
                    if not sleutel:
                        return self._json({"ok": False, "melding": "Unknown event"})
                    if v.get("soort") in SOORTEN:
                        store.zet_afspraak_soort(sleutel, v["soort"], None, "jij", v.get("titel"))
                        melding = {"les": "Class", "afdeling": "Department meeting", "overleg": "Meeting with others",
                                   "eigen": "Personal event"}[v["soort"]] + (", for future occurrences too" if v.get("herhaalt") else "")
                    else:
                        store.wis_afspraak_soort(sleutel)
                        melding = "The app will classify this event itself again"
                elif actie == "les-regel":
                    soort = v.get("soort")
                    waarde = (v.get("waarde") or "").strip()
                    if soort not in ("titel", "organisator", "kalender") or not waarde:
                        return self._json({"ok": False, "melding": "Unknown rule"})
                    store.zet_les_regel(soort, waarde, bool(v.get("les", True)))
                    wat = {"titel": f"titled \u2018{waarde}\u2019", "organisator": f"from {v.get('label') or waarde}",
                           "kalender": f"in the calendar \u2018{waarde}\u2019"}[soort]
                    melding = (f"Events {wat} now count as classes" if v.get("les", True)
                               else f"Events {wat} no longer count as classes")
                elif actie == "les-regel-weg":
                    store.verwijder_les_regel(int(v["id"]))
                    melding = "Rule removed"
                elif actie == "taak-maak" and v.get("id") in (None, ""):   # een taak zonder mail, zelf ingetypt
                    from .pipeline import maak_losse_taak
                    start = datetime.fromisoformat(v["start"]).astimezone() if v.get("start") else None
                    stappen = [s.strip() for s in v.get("stappen", []) if s.strip()]
                    project = v.get("project") if v.get("project") in cfg.projecten else "overig"
                    from .categorie import taak_categorie
                    categorie = v.get("categorie") if v.get("categorie") in categorie_namen(cfg) \
                        else taak_categorie(cfg, store, None, project)
                    melding = maak_losse_taak(store, agenda()[0] if start else None, (v.get("titel") or "").strip() or "Task",
                                              stappen, int(v.get("minuten") or 30), v.get("deadline") or None, start, project,
                                              categorie)
                elif actie == "taak-maak":
                    start = datetime.fromisoformat(v["start"]).astimezone() if v.get("start") else None
                    stappen = [s.strip() for s in v.get("stappen", []) if s.strip()]
                    ag = agenda()[0] if start else None
                    with mail_slot:
                        melding = maak_taak(store, bronnen, ag, int(v["id"]), v["titel"].strip() or "Taak",
                                            stappen, int(v.get("minuten") or 30), v.get("deadline") or None,
                                            start, bool(v.get("archiveren")),
                                            vlag=cfg.vlag_kleur if cfg.vlag_aan else None)
                    if store.item(int(v["id"]))["status"] == "taak":   # de mail hoort nu bij de taak: opbergen
                        plek = berg_op(cfg, store, bronnen, [int(v["id"])], slot=mail_slot).get(int(v["id"]))
                        if plek:
                            melding += f"; the email is in {plek_naam(plek)}"
                elif actie == "taak-deadline":   # de deadline van een taak veranderen of weghalen
                    dl = str(v.get("deadline") or "").strip() or None
                    if dl:
                        date.fromisoformat(dl)
                    if store.db.execute("SELECT 1 FROM taken WHERE id=?", (int(v["id"]),)).fetchone() is None:
                        return self._json({"ok": False, "melding": "Task not found"})
                    store.db.execute("UPDATE taken SET deadline=?, deadline_in_agenda=NULL WHERE id=?", (dl, int(v["id"])))
                    store.db.commit()
                    store.log(None, f"deadline van taak {int(v['id'])}: {dl or 'geen'}")
                    melding = f"Deadline set to {date.fromisoformat(dl).day} {date.fromisoformat(dl):%b}" if dl else "The task has no deadline now"
                elif actie == "taak-plannen":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    start = datetime.fromisoformat(v["start"]).astimezone()
                    with mail_slot:
                        melding = plan_bestaande_taak(store, ag, int(v["id"]), start, int(v.get("minuten") or 30))
                elif actie == "categorie":   # je kiest zelf de categorie van een mail (en zijn open taken)
                    from .categorie import adres_van
                    it = store.item(int(v["id"]))
                    cat = v.get("categorie") or None
                    if it is None or (cat is not None and cat not in categorie_namen(cfg)):
                        return self._json({"ok": False, "melding": "Unknown email or category"})
                    store.zet_categorie(it["id"], cat, "jij")
                    adres = adres_van(it["van"] or "")
                    regel_was = store.categorie_regel(adres)
                    store.leer_categorie(adres, cat)
                    regel = store.categorie_regel(adres)
                    store.log(it["id"], f"categorie: {cat or 'geen'}")
                    melding = f"Category: {cat}" if cat else "No category"
                    if regel is not None and regel != regel_was:
                        melding += (f"; from now on, new email from {adres} gets {regel}" if regel
                                    else f"; from now on, new email from {adres} gets no category")
                    return self._json({"ok": True, "melding": melding, "regel": regel is not None and regel != regel_was})
                elif actie == "taak-categorie":
                    cat = v.get("categorie") or None
                    if store.taak(int(v["id"])) is None or (cat is not None and cat not in categorie_namen(cfg)):
                        return self._json({"ok": False, "melding": "Unknown task or category"})
                    store.zet_taak_categorie(int(v["id"]), cat)
                    melding = f"Category: {cat}" if cat else "No category"
                elif actie == "categorie-overzicht":   # Settings: je categorieën, wat attaché leerde, regels voor Outlook
                    from .categorie import outlook_regels
                    return self._json({"ok": True, "categorieen": categorie_lijst(cfg),
                                       "regels": [dict(r) for r in store.categorie_regels()],
                                       "outlook": outlook_regels(cfg, store)})
                elif actie == "categorie-regel-weg":
                    store.vergeet_categorie_regel(str(v.get("adres") or ""))
                    melding = "attaché forgets your choices for this sender"
                elif actie == "outlook-regel-klaar":   # je maakte deze regel in Outlook (of wilt hem niet)
                    sleutel_r = f"{v.get('waarde')}|{v.get('categorie')}"
                    klaar = set(json.loads(store.instelling("outlook_regels_klaar") or "[]"))
                    (klaar.add if v.get("klaar", True) else klaar.discard)(sleutel_r)
                    store.zet_instelling("outlook_regels_klaar", json.dumps(sorted(klaar)))
                    melding = ""
                elif actie == "auto-overzicht":   # wat attaché zelf deed, met Undo (veilige-basis.md, regel 3)
                    from .automatisch import overzicht
                    return self._json({"ok": True, **overzicht(cfg, store)})
                elif actie == "auto-ongedaan":
                    from .automatisch import maak_ongedaan, overzicht
                    try:
                        with mail_slot:
                            melding = maak_ongedaan(store, bronnen, int(v["id"]))
                    except ValueError as e:
                        return self._json({"ok": False, "melding": str(e)})
                    return self._json({"ok": True, "melding": melding, **overzicht(cfg, store)})
                elif actie == "auto-afzender":   # Yes/No op een voorstel, Always archive, Stop for this sender
                    from .automatisch import overzicht
                    adres = v.get("adres") or ""
                    if not adres and v.get("id") not in (None, ""):
                        it = store.item(int(v["id"]))
                        adres = afzender_adres(it["van"] or "") if it else ""
                    ok, melding = auto_afzender_keuze(cfg, store, adres, str(v.get("keuze") or ""))
                    return self._json({"ok": ok, "melding": melding, "automatisch": auto_kort(cfg, store),
                                       **(overzicht(cfg, store) if ok else {})})
                elif actie == "ai-gebruik":   # Settings: welk model wanneer en waarvoor
                    return self._json({"ok": True, **ai_overzicht(cfg, store, int(v.get("dagen") or 7))})
                elif actie == "project":
                    if v.get("project") not in cfg.projecten:
                        return self._json({"ok": False, "melding": "Unknown project"})
                    store.zet_project(int(v["id"]), v["project"])
                    melding = f"Moved to {v['project']}"
                elif actie == "mail":
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    return self._json({"ok": True, "mail": item_dict(it, True)})
                elif actie == "mail-html":
                    i = int(v["id"])
                    it = store.item(i)
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    adres = afzender_adres(it["van"] or "")
                    altijd = bool(adres) and store.afbeeldingen_ok(adres)
                    extern = bool(v.get("afbeeldingen")) or altijd
                    if i not in html_cache:
                        bron = bronnen.get(it["bron"])
                        if bron is None or not hasattr(bron, "bron"):
                            return self._json({"ok": False, "melding": "No formatted version available"})
                        with mail_slot:
                            ruw = bron.bron(it["bron_id"], it["thread_id"])
                        h = html_uit_bron(ruw)
                        if h is None:
                            return self._json({"ok": False, "melding": "No formatted version found"})
                        html_cache[i] = h          # ruwe HTML (met ingesloten afbeeldingen); veilig maken per verzoek
                        while len(html_cache) > 60:   # niet eindeloos groeien
                            html_cache.pop(next(iter(html_cache)))
                    h = html_cache[i]
                    return self._json({"ok": True, "html": veilig(h, extern=extern), "extern": extern, "altijd": altijd,
                                       "geblokkeerd": 0 if extern else externe_afbeeldingen(h), "adres": adres})
                elif actie == "afbeeldingen-altijd":
                    adres = (v.get("adres") or "").strip().lower()
                    if not adres:
                        return self._json({"ok": False, "melding": "No sender"})
                    store.zet_afbeeldingen_ok(adres, bool(v.get("aan", True)))
                    melding = (f"Images from {adres} will now load straight away" if v.get("aan", True)
                               else f"Images from {adres} will be blocked again")
                elif actie == "mappen":
                    it = store.item(int(v["id"]))
                    if it is None:
                        return self._json({"ok": False, "melding": "Email not found"})
                    bron = bronnen.get(it["bron"])
                    if bron is None or not hasattr(bron, "mappenlijst"):
                        return self._json({"ok": False, "melding": "Filing in folders isn't available for this account"})
                    if v.get("vernieuw") or it["bron"] not in mappen_cache:
                        with mail_slot:
                            mappen_cache[it["bron"]] = bron.mappenlijst()
                    mappen = mappen_cache[it["bron"]]
                    return self._json({"ok": True, "mappen": mappen, "voorstellen": map_voorstellen(store, it, mappen),
                                       "inbox": getattr(bron, "mailbox", ""),
                                       "archief": getattr(bron, "mappen", {}).get("archief", ""),
                                       "nieuw_kan": hasattr(bron, "maak_map")})
                elif actie == "map-maken":
                    it = store.item(int(v["id"]))
                    bron = bronnen.get(it["bron"]) if it else None
                    naam = (v.get("naam") or "").strip().strip("/")
                    if bron is None or not hasattr(bron, "maak_map"):
                        return self._json({"ok": False, "melding": "Creating a folder isn't available for this account"})
                    if not naam or len(naam) > 120:
                        return self._json({"ok": False, "melding": "Give the folder a name"})
                    pad = bron.nieuw_pad(naam)
                    bestaand = mappen_cache.get(it["bron"]) or []
                    if pad.lower() not in {m.lower() for m in bestaand}:
                        with mail_slot:
                            bron.maak_map(pad)
                        mappen_cache[it["bron"]] = bestaand + [pad]
                    return self._json({"ok": True, "pad": pad, "melding": f"Folder '{naam}' created"})
                elif actie == "terugzetten":
                    with mail_slot:
                        melding = zet_terug(store, bronnen, [int(x) for x in v.get("ids", [])])
                    if "failed" in melding:
                        return self._json({"ok": False, "melding": melding})
                elif actie == "taak-oordeel":
                    store.taak_oordeel(int(v["id"]), int(v["oordeel"]))
                    melding = "Thanks, future estimates will take this into account"
                elif actie == "taak-later":
                    store.taak_later(int(v["id"]), bool(v.get("later", True)))
                    melding = "Moved to Later" if v.get("later", True) else "Back in the plan"
                elif actie == "afsluiten":
                    ag, fout = agenda()
                    open_ = [t for t in store.open_taken() if not t["gepland"] and not t["later"]]
                    voorstellen = {}
                    if ag is not None:
                        morgen = datetime.combine(date.today() + timedelta(days=1), datetime.min.time()).astimezone()
                        voorstellen = voorstellen_voor(ag, cfg, open_, morgen)
                    return self._json({"ok": True, "voorstellen": voorstellen, "agenda_fout": fout})
                elif actie == "afspraak-verplaats":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    start = datetime.fromisoformat(v["start"]).astimezone()
                    minuten = max(5, min(24 * 60, int(v.get("minuten") or 30)))
                    with mail_slot:
                        if v.get("taak"):
                            melding = verzet_taak(store, ag, int(v["taak"]), start, minuten)
                        else:
                            if not hasattr(ag, "verplaats_afspraak"):
                                return self._json({"ok": False, "melding": "Events can't be moved in this calendar"})
                            oud = datetime.fromisoformat(v["oud_start"]).astimezone() if v.get("oud_start") else None
                            melding = ag.verplaats_afspraak(v["id"], oud, start, start + timedelta(minutes=minuten))
                    melding = melding[:1].upper() + melding[1:]
                elif actie == "afspraak-weg":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    melding = haal_uit_agenda(store, ag, int(v["id"]))
                elif actie == "agenda-openen":
                    # de app Agenda op de dag (en het uur) van deze afspraak
                    seconden = int((datetime.fromisoformat(v["start"]) - datetime.now().astimezone()).total_seconds())
                    script = ('on run argv\ntell application "Calendar"\nactivate\nswitch view to day view\n'
                              'view calendar at ((current date) + ((item 1 of argv) as integer))\nend tell\nend run')
                    subprocess.run(["osascript", "-e", script, str(seconden)], check=False, timeout=20, capture_output=True)
                    melding = ""
                elif actie == "deadline-voorstellen":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    ids = set(ochtend(cfg, store)["zonder_moment"])
                    taken = [t for t in store.open_taken() if t["id"] in ids]
                    return self._json({"ok": True, "voorstellen": voorstellen_voor(ag, cfg, taken, datetime.now().astimezone())})
                elif actie == "deadline-agenda":
                    ag, fout = agenda()
                    if ag is None:
                        return self._json({"ok": False, "melding": fout or "no calendar connected"})
                    with mail_slot:
                        melding = deadline_in_agenda(store, ag, "taak" if v.get("soort") == "taak" else "mail", int(v["id"]))
                elif actie == "regels-toevoegen":
                    adressen = [a.strip().lower() for a in v.get("adressen", []) if a.strip()]
                    for a in adressen:
                        store.zet_afzender_regel(a, "negeren", None)
                    melding = (f"{len(adressen)} senders will be skipped from now on" if len(adressen) != 1 else "1 sender will be skipped from now on")
                elif actie == "instelling":   # menu Settings
                    sleutel, aan = str(v.get("sleutel")), v.get("waarde")
                    if sleutel in ("anonimiseren", "lokaal"):
                        store.zet_instelling(sleutel, "aan" if aan else "uit")
                    elif sleutel in ("automatisch", "nieuwsbrieven_archiveren"):   # veilige-basis.md, regel 3
                        store.zet_instelling(sleutel, "aan" if aan else "uit")
                        pas_instellingen_toe(cfg, store)
                        if sleutel == "automatisch":
                            melding = ("attaché may act on its own again, as far as you switched that on" if aan else
                                       "All automatic actions stopped. What you do in the app keeps working")
                        elif not aan:
                            melding = "attaché no longer archives newsletters"
                        else:
                            melding = "Newsletters from senders on your list are archived in the next rounds, unread"
                            if not store.auto_afzenders("aan"):
                                melding += ". Your list is still empty. Choose Always archive in Tidy up, or Yes on a suggestion"
                            if not cfg.auto_aan:
                                melding += ". Automatic actions are stopped in Settings, so nothing happens yet"
                        return self._json({"ok": True, "melding": melding, "automatisch": auto_kort(cfg, store),
                                           "instellingen": {"automatisch": cfg.auto_aan,
                                                            "nieuwsbrieven_archiveren": cfg.nieuwsbrieven_archiveren}})
                    elif sleutel == "lokaal_model":   # per server bewaard, zodat wisselen je keuze niet wist
                        from .config import model_sleutel
                        store.zet_instelling(model_sleutel(cfg.lokaal_server), str(aan or "") or None)
                    elif sleutel == "taak_lokaal":   # venster AI use: deze taak eerst op deze Mac, of bij Claude
                        from .llm import TAAK_NAMEN, routes
                        taak = str(v.get("taak") or "")
                        if taak not in TAAK_NAMEN:
                            return self._json({"ok": False, "melding": "Unknown task"})
                        lijst_ = [t for t in cfg.lokale_taken if t != taak] + ([taak] if aan else [])
                        store.zet_instelling("lokale_taken", json.dumps(lijst_))
                        pas_instellingen_toe(cfg, store)
                        waar_ = "this Mac first, Claude if that fails" if aan else "Claude"
                        if aan and not cfg.lokaal_aan:
                            waar_ += " (once you switch on Local model in Settings)"
                        return self._json({"ok": True, "melding": f"{TAAK_NAMEN[taak]}: {waar_}", "routes": routes(cfg)})
                    elif sleutel == "lokaal_server":   # Ollama of oMLX
                        from .config import LOKALE_SERVERS
                        if aan not in LOKALE_SERVERS:
                            return self._json({"ok": False, "melding": "Unknown local server"})
                        store.zet_instelling("lokaal_server", aan)
                    elif sleutel == "categorieen":   # je lijst categorieën: kleur, toevoegen, weghalen
                        from .categorie import schoon
                        lijst_ = schoon(aan if isinstance(aan, list) else [])
                        if not lijst_:
                            return self._json({"ok": False, "melding": "Keep at least one category"})
                        store.zet_instelling("categorieen", json.dumps(lijst_, ensure_ascii=False))
                        pas_instellingen_toe(cfg, store)
                        return self._json({"ok": True, "melding": "", "categorieen": categorie_lijst(cfg)})
                    elif sleutel == "projectkleur":   # een eigen kleur voor een project, of terug naar de standaard
                        import re as _re
                        project, kleur_ = str(v.get("project") or ""), str(aan or "").strip().lower()
                        if project not in cfg.projecten or (kleur_ and not _re.fullmatch(r"#[0-9a-f]{6}", kleur_)):
                            return self._json({"ok": False, "melding": "Unknown project or colour"})
                        kleuren = projectkleuren(store)
                        if kleur_:
                            kleuren[project] = kleur_
                        else:
                            kleuren.pop(project, None)
                        store.zet_instelling("projectkleuren", json.dumps(kleuren))
                        return self._json({"ok": True, "melding": "", "projectkleuren": kleuren})
                    else:
                        return self._json({"ok": False, "melding": "Unknown setting"})
                    pas_instellingen_toe(cfg, store)
                    melding = {"anonimiseren": "Student numbers and IBANs are replaced again before anything goes to Claude"
                               if cfg.anonimiseren_aan else "Anonymising is off: email goes to Claude as it is",
                               "lokaal": f"Simple tasks now run on your Mac{(' with ' + cfg.lokaal_model) if cfg.lokaal_model else ''}"
                               if cfg.lokaal_aan else "Everything goes to Claude again",
                               "lokaal_model": f"Local model: {cfg.lokaal_model}" if cfg.lokaal_model else "Local model: the first one installed",
                               "lokaal_server": f"The local model now runs through {'oMLX' if cfg.lokaal_server == 'omlx' else 'Ollama'}"}[sleutel]
                elif actie == "lokaal-status":   # welke modellen de gekozen server (Ollama of oMLX) op deze Mac heeft
                    from .llm import maak_lokaal
                    lokaal = maak_lokaal(cfg)
                    uit = {"ok": True, "server": cfg.lokaal_server, "adres": lokaal.adres(), "model": cfg.lokaal_model}
                    try:
                        return self._json({**uit, "bereikbaar": True, "modellen": lokaal.modellen()})
                    except Exception as e:
                        sleutel_ = "API key" in str(e)
                        return self._json({**uit, "bereikbaar": sleutel_, "sleutel": sleutel_, "modellen": []})
                elif actie == "overslaan-terug":   # Undo van Skip sender
                    for adres in v.get("adressen", []):
                        store.verwijder_afzender_regel(str(adres))
                    for i in v.get("items", []):
                        it = store.item(int(i))
                        if it is not None and it["status"] == "genegeerd":
                            store.zet_status(int(i), it["vorige_status"] or "ter_info")
                    melding = "No longer skipped"
                elif actie == "regel-weg":
                    store.verwijder_afzender_regel(v["adres"])
                    melding = f"{v['adres']} is no longer skipped"
                elif actie == "oude-mail-tellen":   # alleen tellen: niets ophalen, niets naar Claude
                    from .pipeline import tel_oude_mail
                    with mail_slot:
                        telling = tel_oude_mail(cfg, store, bronnen)
                    return self._json({"ok": True, **telling})
                elif actie == "oude-mail":
                    if oud_ophalen["bezig"]:
                        melding = "Already bringing in older email"
                    else:
                        oud_ophalen.update(bezig=True, laatste="", voortgang="", nieuw=0)
                        threading.Thread(target=oude_mail_op_achtergrond, daemon=True,
                                         args=(max(7, min(90, int(v.get("dagen") or 30))), bool(v.get("claude")),
                                               bool(v.get("alles")))).start()
                        melding = "Bringing in older email"
                elif actie == "opnieuw":   # Try again voor één mail in Check yourself; wacht op Claude
                    r = probeer_opnieuw(cfg, store, llm_factory(), int(v["id"]), agenda=lambda: agenda()[0])
                    return self._json(r)
                elif actie == "opnieuw-alles":
                    if opnieuw["bezig"]:
                        melding = "Already trying again"
                    elif not store.items(status="fout"):
                        return self._json({"ok": False, "melding": "There is no email that Claude could not handle"})
                    else:
                        opnieuw.update(bezig=True, laatste="", voortgang="")
                        threading.Thread(target=opnieuw_op_achtergrond, daemon=True).start()
                        melding = "Claude is reading these emails again"
                elif actie == "label":
                    label = v.get("label") or None
                    oud = kies_label(store, int(v["id"]), label, v.get("status"))
                    return self._json({"ok": True, "oud": oud,
                                       "melding": f"Label set to {LABEL_NAMEN.get(label, '')}" if label else "attaché chooses the label again"})
                elif actie == "ophalen":
                    if ophalen["bezig"]:
                        melding = "Already getting mail"
                    else:
                        ophalen["bezig"], ophalen["laatste"] = True, ""
                        threading.Thread(target=ophalen_op_achtergrond, daemon=True).start()
                        melding = "Getting new mail"
                else:
                    return self._json({"ok": False, "melding": "Unknown action"}, 404)
            except Exception as ex:
                return self._json({"ok": False, "melding": f"Fout: {ex}"})
            self._json({"ok": True, "melding": melding})

    Handler.bewaak_belangrijk = staticmethod(bewaak_belangrijk)
    Handler.deel_in = staticmethod(deel_in_op_achtergrond)
    Handler.indelen = indelen
    Handler.start_bewaking = staticmethod(start_bewaking)
    Handler.start_opruimen = staticmethod(start_opruimen)
    return Handler


def serveer(cfg: Config, store: Store, bronnen: dict, llm_factory) -> None:
    handler = maak_handler(cfg, store, bronnen, llm_factory)
    server = ThreadingHTTPServer((cfg.web_host, cfg.web_poort), handler)
    if cfg.meldingen_aan:
        handler.start_bewaking()
    if cfg.opruimen_na_antwoord:
        handler.start_opruimen()
    print(f"attaché: http://{cfg.web_host}:{cfg.web_poort}  (stop with Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
