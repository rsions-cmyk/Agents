"""De workflow: ophalen -> lokale regels -> sorteren -> uitwerken -> wachtrij -> goedkeuren."""

from __future__ import annotations

import fcntl
import json
import logging
import re
from contextlib import contextmanager
from email.utils import parseaddr
from datetime import datetime, timedelta
from pathlib import Path

from .config import Config, anonimiseer, mag_naar_claude, pas_instellingen_toe, sorteer_met_regels
from .llm import LLM, AanmeldFout, LLMFout, aanleiding, is_aanmeldfout
from .models import UITWERK_ACTIES, Email, OpenPunt, Sortering
from .store import OPEN_STATUSSEN, Store, normaal_message_id

log = logging.getLogger("mailagent")

OPEN_PLEK = re.compile(r"\[\s*(FILL IN|AANVULLEN)", re.IGNORECASE)   # plek die Claude voor jou openliet
HELE_PLEK = re.compile(r"\[\s*(?:FILL IN|AANVULLEN)\b[^\]\n]*\]", re.IGNORECASE)


def schone_open_punten(concept: str | None, punten: list) -> list[OpenPunt]:
    """De open punten van Claude nalopen, zodat elke knop iets in het concept kan invullen.
    Een punt bij een plek die niet in het concept staat, vervalt (of krijgt de enige plek zonder punt). Een
    [FILL IN] zonder punt krijgt alsnog een invulveld, zodat je nooit in de tekst hoeft te zoeken."""
    concept = concept or ""
    plekken = HELE_PLEK.findall(concept)
    uit: list[OpenPunt] = []
    los = []
    for p in punten[:6]:
        p = OpenPunt.model_validate(p) if not isinstance(p, OpenPunt) else p.model_copy(deep=True)
        if not (p.vraag or "").strip():
            continue
        if p.soort not in ("keuze", "invullen", "hele_mail"):
            p.soort = "keuze" if p.opties else "invullen"
        p.opties = [o for o in p.opties if (o.label or "").strip()][:4]
        if p.soort == "hele_mail":
            p.plek = None
            if len(p.opties) < 2:
                continue
            for o in p.opties:
                o.tekst = None
                if o.taak is not None:                     # werk dat volgt uit deze keuze
                    o.taak.omschrijving = (o.taak.omschrijving or "").strip()[:200]
                    if not o.taak.omschrijving:
                        o.taak = None
                        continue
                    try:
                        o.taak.minuten = max(15, min(480, int(o.taak.minuten))) if o.taak.minuten else None
                    except (TypeError, ValueError):
                        o.taak.minuten = None
                    if o.taak.deadline and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", o.taak.deadline.strip()):
                        o.taak.deadline = None
        else:
            if p.soort == "keuze" and not p.opties:
                p.soort = "invullen"
            if p.soort == "invullen":
                p.opties = []
            for o in p.opties:
                o.taak = None                              # alleen een beslissing over de hele mail brengt werk mee
                if o.tekst is None:
                    o.tekst = o.label
            if not p.plek or p.plek not in concept:
                los.append(p)
                continue
        if p.suggestie is not None and not (0 <= p.suggestie < len(p.opties)):
            p.suggestie = None
        uit.append(p)
    bezet = {p.plek for p in uit if p.plek}
    vrij = [pl for pl in dict.fromkeys(plekken) if pl not in bezet]
    # Claude schreef de plek net anders over: koppelen aan de vrije plek met de meeste woorden gemeen
    woorden = lambda t: set(re.findall(r"\w{3,}", re.sub(r"(?i)fill in|aanvullen", "", t or "").lower()))
    for p in los:
        if not vrij:
            break
        scores = [(len(woorden(p.plek) & woorden(pl)), pl) for pl in vrij]
        beste, pl = max(scores, key=lambda x: x[0])
        if beste == 0 and not (len(los) == 1 and len(vrij) == 1):
            continue
        p.plek = pl
        vrij.remove(pl)
        uit.append(p)
    for pl in vrij:
        omschrijving = re.sub(r"^\[\s*(?:FILL IN|AANVULLEN)\s*:?\s*|\]$", "", pl, flags=re.IGNORECASE).strip()
        uit.append(OpenPunt(vraag=f"Fill in: {omschrijving}" if omschrijving else "Fill in", soort="invullen", plek=pl))
    volgorde = {pl: concept.find(pl) for pl in plekken}
    return sorted(uit, key=lambda p: volgorde.get(p.plek, -1) if p.plek else -1)


GROET = re.compile(r"\b(groet|groeten|regards|wishes|hartelijk|vriendelijke|cheers|best|thanks|dank)\b", re.IGNORECASE)


def stijl_van(antwoord: str) -> str:
    """Alleen de vorm van een antwoord: aanhef zonder naam, afsluiting en lengte. Voor antwoorden aan andere mensen,
    zodat Claude je toon leert zonder iets uit dat antwoord te kunnen citeren (fout 10)."""
    regels = [r.strip() for r in (antwoord or "").strip().splitlines() if r.strip()]
    if not regels:
        return ""
    m = re.match(r"^(\S+)(\s+[^,!]+)?([,!]?)\s*$", regels[0])
    aanhef = (f"{m.group(1)}{' [naam]' if m.group(2) else ''}{m.group(3)}" if m and len(regels[0]) <= 50
              else "(geen vaste aanhef)")
    groet = max((i for i, r in enumerate(regels) if i > 0 and len(r) <= 50 and GROET.search(r)), default=None)
    afsluiting = "\n".join(regels[groet:groet + 3]) if groet is not None else "(geen vaste afsluiting)"
    woorden = len(re.findall(r"\w+", antwoord))
    alineas = len([b for b in re.split(r"\n\s*\n", antwoord.strip()) if b.strip()])
    return f"Aanhef: {aanhef}\nAfsluiting:\n{afsluiting}\nLengte: {woorden} woorden in {alineas} alinea's"


def stijlvoorbeelden(cfg: Config, store: Store, mail: Email, project: str, aantal: int = 3) -> list[dict]:
    """Eerdere antwoorden van de eigenaar: eerst aan dezelfde afzender, volledig, dan binnen hetzelfde project,
    maar daarvan alleen de vorm (aanhef, afsluiting, lengte), want dat zijn antwoorden aan andere mensen.

    Antwoorden aan afzenders op de lijst 'nooit naar Claude' gaan nooit mee.
    """
    adres = afzender_adres(mail.van)
    zelfde, project_ = [], []
    for r in store.eigen_antwoorden():
        voorbeeld_mail = Email(bron="", bron_id="", van=r["van"] or "", aan="", onderwerp=r["onderwerp"] or "",
                               datum=mail.datum, tekst="")
        if not mag_naar_claude(cfg, voorbeeld_mail):
            continue
        v = {"van": afzender_adres(r["van"] or ""), "onderwerp": r["onderwerp"] or "",
             "antwoord": anonimiseer(cfg, r["eigen_antwoord"])}
        if afzender_adres(r["van"] or "") == adres:
            zelfde.append(v)
        elif r["project"] == project:
            project_.append({**v, "onderwerp": "", "van": "", "soort": "stijl",
                             "antwoord": stijl_van(r["eigen_antwoord"] or "")})
    return (zelfde + project_)[:aantal]


def verwerk_mail(cfg: Config, store: Store, llm: LLM, mail: Email, agenda=None, item_id: int | None = None) -> int:
    """Verwerkt één mail en geeft het id van het item in de wachtrij terug, met zijn categorie (categorie.py).

    De mail wordt pas als verwerkt opgeslagen samen met zijn item (zie Store.nieuw_item). Met `item_id` (Try again)
    vult hij dat bestaande item opnieuw in plaats van een nieuw te maken."""
    from .categorie import categoriseer_item
    with aanleiding(sleutel=mail.sleutel):
        item_id = _verwerk_mail(cfg, store, llm, mail, agenda, item_id)
    try:
        categoriseer_item(cfg, store, item_id)
    except Exception as e:   # zonder categorie is de mail er wel
        log.warning("categorie voor %s: %s", mail.sleutel, e)
    return item_id


def _verwerk_mail(cfg: Config, store: Store, llm: LLM, mail: Email, agenda=None, item_id: int | None = None) -> int:
    bestaand = item_id

    def bewaar(s, u, status, opmerking=None):
        if bestaand is None:
            return store.nieuw_item(mail, s, u, status, opmerking=opmerking)
        return store.werk_item_bij(bestaand, s, u, status, opmerking=opmerking)

    vast_project, sortering = sorteer_met_regels(cfg, mail)
    belangrijk = is_belangrijk(cfg, store, mail.van)

    geleerd = store.afzender_regel(afzender_adres(mail.van))
    if sortering is None and geleerd is not None and not belangrijk:
        s = Sortering(project=geleerd["project"] or vast_project or "overig", actie=geleerd["actie"],
                      prioriteit="laag", deadline=None, samenvatting=mail.onderwerp,
                      reden="sender is on your list of senders to skip")
        return bewaar(s, None, "genegeerd")

    if mail.extra.get("uitnodiging"):   # een uitnodiging: de afspraak staat in het agendadeel, Claude is niet nodig
        s, status, u = sorteer_uitnodiging(cfg, store, mail, mail.extra["uitnodiging"], agenda, vast_project, belangrijk)
        item_id = bewaar(s, None, status)
        store.zet_uitnodiging(item_id, u)
        return item_id

    if not mag_naar_claude(cfg, mail):
        s = Sortering(project=vast_project or "overig", actie="antwoorden", prioriteit="hoog" if belangrijk else "normaal",
                      deadline=None, samenvatting=mail.onderwerp, reden="on the list of senders never sent to Claude")
        lokaal = getattr(llm, "lokaal", None)
        if lokaal is not None:   # menu Settings: een model op je Mac vat hem samen; er gaat niets naar Claude
            try:
                l = lokaal.sorteer(mail, mail.tekst, vast_project)
                s = s.model_copy(update={"project": vast_project or l.project, "samenvatting": l.samenvatting,
                                         "deadline": l.deadline, "categorie": l.categorie,
                                         "reden": "never sent to Claude; summarised by the local model on your Mac"})
            except Exception as e:
                log.warning("lokaal model: %s", e)
        return bewaar(s, None, "handmatig")

    if cfg.bulk_overslaan and mail.extra.get("bulk") and vast_project is None and sortering is None and not belangrijk:
        s = Sortering(project="overig", actie="negeren", prioriteit="laag", deadline=None,
                      samenvatting=mail.onderwerp, reden="newsletter or advertising (has an unsubscribe link); not sent to Claude")
        return bewaar(s, None, "genegeerd")

    tekst = anonimiseer(cfg, mail.tekst)
    uitwerking, context, verzoek = None, [], None
    try:
        if sortering is None:
            sortering = llm.sorteer(mail, tekst, vast_project)
        if sortering.actie in UITWERK_ACTIES:
            extra, context = achtergrond(cfg, store, sleutel=mail.sleutel, van=mail.van, onderwerp=mail.onderwerp,
                                         thread_id=mail.thread_id, verwijzingen=mail.extra.get("verwijzingen"),
                                         datum=mail.datum)
            verzoek, check = afspraak_nakijken(cfg, llm, agenda, mail, tekst, sortering.actie, extra or None)
            if check:
                context.append({"soort": "agenda", **check["telling"]})
            uitwerking = llm.werk_uit(mail, tekst, sortering, stijlvoorbeelden(cfg, store, mail, sortering.project),
                                      achtergrond=extra or None, agenda_check=check["blok"] if check else None)
            uitwerking.open_punten = schone_open_punten(uitwerking.concept_antwoord, uitwerking.open_punten)
    except Exception as e:  # ook een kapot antwoord of een onverwachte fout: de mail komt bij 'zelf doen'
        soort = "Claude-fout" if isinstance(e, LLMFout) else f"onverwachte fout ({type(e).__name__})"
        log.warning("%s bij %s: %s", soort, mail.sleutel, e)
        if isinstance(e, AanmeldFout):
            meld_aanmelding(store)
        s = sortering or Sortering(project=vast_project or "overig", actie="antwoorden", prioriteit="normaal",
                                   deadline=None, samenvatting=mail.onderwerp, reden="not sorted")
        return bewaar(s, None, "fout", opmerking=f"{soort}: {e}"[:500])
    if belangrijk:   # nooit missen: altijd in Te doen, bovenaan
        sortering = sortering.model_copy(update={"prioriteit": "hoog",
                                                 "reden": f"{sortering.reden} · belangrijke afzender".strip(" ·")})
    if sortering.actie in UITWERK_ACTIES:
        item_id = bewaar(sortering, uitwerking, "wacht")
        if context:
            store.zet_context(item_id, context)
        if verzoek:   # Afspraak plannen hoeft de mail dan niet opnieuw aan Claude voor te leggen
            store.zet_afspraak_verzoek(item_id, verzoek)
        return item_id
    if belangrijk:
        return bewaar(sortering, None, "wacht")
    status = "genegeerd" if sortering.actie == "negeren" else "ter_info"
    return bewaar(sortering, None, status)


AANMELD_MELDING = ("Your Claude sign-in has expired, so Claude can't sort or draft your email. In Terminal, run: "
                   "claude auth login. Then click Try again in attaché.")


def meld_aanmelding(store: Store) -> bool:
    """Eén melding op je Mac als je aanmelding bij Claude verloopt. Weer een melding pas nadat Claude tussendoor
    werkte, dus niet bij elke mail in de ronde en niet bij elke ronde."""
    from .melding import meld
    gemeld, laatste_ok = store.instelling("claude_aanmelding_gemeld"), store.laatste_claude_ok()
    if gemeld and (laatste_ok is None or gemeld > laatste_ok):
        return False
    meld("Claude sign-in expired", AANMELD_MELDING)
    store.zet_instelling("claude_aanmelding_gemeld", datetime.now().astimezone().isoformat(timespec="seconds"))
    return True


def mail_uit_item(it) -> Email:
    try:
        datum = datetime.fromisoformat(it["datum"])
    except (TypeError, ValueError):
        datum = datetime.now().astimezone()
    extra = {"verwijzingen": it["verwijzingen"]} if "verwijzingen" in it.keys() and it["verwijzingen"] else {}
    return Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                 onderwerp=it["onderwerp"] or "", datum=datum, tekst=it["tekst"] or "", thread_id=it["thread_id"],
                 extra=extra)


def probeer_opnieuw(cfg: Config, store: Store, llm: LLM, item_id: int, agenda=None) -> dict:
    """Try again: een mail waarbij Claude faalde (Check yourself) helemaal opnieuw laten sorteren en uitwerken, in
    hetzelfde item. Geeft {'ok', 'status', 'melding', 'aanmelding'}; 'aanmelding' als je nog steeds niet bent aangemeld."""
    it = store.item(item_id)
    if it is None:
        raise ValueError("email not found")
    if it["status"] != "fout":
        raise ValueError("Claude already handled this email")
    verwerk_mail(cfg, store, llm, mail_uit_item(it), agenda, item_id=item_id)
    nieuw = store.item(item_id)
    status = nieuw["status"]
    if status == "fout":
        if is_aanmeldfout(nieuw["opmerking"]):
            return {"ok": False, "status": status, "aanmelding": True,
                    "melding": "Your Claude sign-in has still expired. In Terminal, run claude auth login first"}
        fout = str(nieuw["opmerking"] or "").split(": ", 1)[-1][:160]
        return {"ok": False, "status": status, "aanmelding": False, "melding": f"Claude still could not handle this email ({fout})"}
    waar = {"wacht": "It is in To do", "ter_info": "It is for information, under Tidy up",
            "genegeerd": "It is set aside under Tidy up", "handmatig": "This sender is never sent to Claude, so check it yourself"}
    return {"ok": True, "status": status, "aanmelding": False,
            "melding": f"Claude handled this email. {waar.get(status, '')}".strip()}


def probeer_alles_opnieuw(cfg: Config, store: Store, llm: LLM, agenda=None, voortgang: dict | None = None) -> dict:
    """Try again voor alle mail in Check yourself waarbij Claude faalde. Stopt bij de eerste mail die mislukt omdat je
    nog niet bent aangemeld: de rest zou ook mislukken."""
    ids = [r["id"] for r in store.items(status="fout")]
    uit = {"totaal": len(ids), "gelukt": 0, "mislukt": 0, "aanmelding": False}
    for n, i in enumerate(ids, 1):
        if voortgang is not None:
            voortgang["voortgang"] = f"{n} of {len(ids)}"
        try:
            r = probeer_opnieuw(cfg, store, llm, i, agenda)
        except ValueError:   # intussen afgehandeld
            continue
        if r["ok"]:
            uit["gelukt"] += 1
        else:
            uit["mislukt"] += 1
            if r["aanmelding"]:
                uit["aanmelding"] = True
                break
    return uit


LABELS = {"reply": "Reply", "decide": "Decide", "do": "Do", "check": "Check yourself", "info": "For information"}


def kies_label(store: Store, item_id: int, label: str | None, status: str | None = None) -> dict:
    """Het label van een mail in To do zelf kiezen. Een mail waarbij Claude faalde gaat dan uit Check yourself
    (status 'wacht'); een mail van een afzender die nooit naar Claude gaat houdt zijn status, zodat er niets naar
    Claude gaat. `status` is voor Undo: de status van vóór de keuze. Geeft de oude stand terug, voor Undo."""
    it = store.item(item_id)
    if it is None:
        raise ValueError("email not found")
    if label is not None and label not in LABELS:
        raise ValueError("unknown label")
    if it["status"] not in ("wacht", "fout", "handmatig"):
        raise ValueError("this email is no longer in To do")
    oud = {"label": it["label_jij"], "status": it["status"]}
    nieuw_status = None
    if status in ("wacht", "fout") and it["status"] in ("wacht", "fout"):
        nieuw_status = status
    elif it["status"] == "fout" and label not in (None, "check"):
        nieuw_status = "wacht"
    store.zet_label(item_id, label, nieuw_status)
    return oud


WEEKDAG = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MAAND = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def wanneer(u: dict) -> str:
    """'Tue 1 Dec, 09:00–12:30' in de tijd van je Mac, of 'Tue 1 Dec (all day)'."""
    try:
        start, eind = datetime.fromisoformat(u["start"]), datetime.fromisoformat(u["eind"])
    except (KeyError, TypeError, ValueError):
        return ""
    dag = lambda d: f"{WEEKDAG[d.weekday()]} {d.day} {MAAND[d.month - 1]}"
    if u.get("heledag"):
        laatste = (eind - timedelta(days=1)).date() if eind.date() > start.date() else start.date()
        return f"{dag(start)} (all day)" if laatste == start.date() else f"{dag(start)} to {dag(laatste)} (all day)"
    start, eind = start.astimezone(), eind.astimezone()
    if start.date() == eind.date():
        return f"{dag(start)}, {start:%H:%M}–{eind:%H:%M}"
    return f"{dag(start)} {start:%H:%M} to {dag(eind)} {eind:%H:%M}"


def _agenda_bij_uitnodiging(u: dict, agenda) -> dict:
    """Staat de afspraak al in je agenda (Exchange zet hem er meestal zelf in), wat heb je geantwoord, en botst hij?"""
    ag = agenda() if callable(agenda) else agenda
    if ag is None or not hasattr(ag, "afspraken") or u.get("heledag"):
        return {}
    try:
        start, eind = datetime.fromisoformat(u["start"]).astimezone(), datetime.fromisoformat(u["eind"]).astimezone()
        lijst = ag.afspraken(start - timedelta(minutes=1), eind + timedelta(minutes=1))
    except Exception as e:
        log.warning("agenda bij uitnodiging: %s", e)
        return {}
    titel = (u.get("titel") or "").strip().casefold()
    uit: dict = {"agenda_gecheckt": True, "in_agenda": False, "botsingen": []}
    for a in lijst:
        a_start, a_eind = a["start"].astimezone(), a["eind"].astimezone()
        eigen = (str(a.get("titel") or "").strip().casefold() == titel
                 and abs((a_start - start).total_seconds()) < 90 and abs((a_eind - eind).total_seconds()) < 90)
        if eigen:
            uit["in_agenda"] = True
            mij = next((d for d in a.get("deelnemers") or [] if d.get("ik")), None)
            if mij and mij.get("status"):
                uit["mijn_status"] = mij["status"]
            continue
        if a.get("heledag") or a.get("vrij") or not (a_start < eind and a_eind > start):
            continue
        uit["botsingen"].append({"titel": str(a.get("titel") or "Busy"), "start": a_start.isoformat(),
                                 "eind": a_eind.isoformat()})
    uit["botsingen"] = uit["botsingen"][:3]
    return uit


def sorteer_uitnodiging(cfg: Config, store: Store, mail: Email, u: dict, agenda, vast_project: str | None,
                        belangrijk: bool) -> tuple[Sortering, str, dict]:
    """Sortering, status en de aangevulde uitnodiging, zonder Claude. Een nieuwe uitnodiging of een tegenvoorstel
    vraagt om je besluit (Decide); een wijziging of afzegging hoef je alleen na te kijken (Check yourself); een
    antwoord op je eigen uitnodiging is ter informatie (Tidy up)."""
    from .uitnodiging import soort_van
    u = dict(u)
    u["soort"] = soort_van(u, mail.onderwerp)
    vorige = store.vorige_uitnodiging(u.get("uid", ""))
    if vorige and u["soort"] in ("gewijzigd", "nieuw"):   # bij een afzegging doet wat er eerder anders was er niet toe
        was = {k: vorige.get(k) for k in ("start", "eind", "plaats") if vorige.get(k) != u.get(k)}
        if was:
            oud = {**u, **was}
            u["was"] = {**was, "wanneer": wanneer(oud) if "start" in was or "eind" in was else None}
            if u["was"]["wanneer"] and str(oud["start"])[:10] == str(u["start"])[:10] and not u.get("heledag"):
                u["was"]["wanneer"] = wanneer(oud).split(", ", 1)[-1]       # zelfde dag: alleen de oude tijd
            if u["soort"] == "nieuw":
                u["soort"] = "gewijzigd"
    u["wanneer"] = wanneer(u)
    u.update(_agenda_bij_uitnodiging(u, agenda))
    org = u.get("organisator") or {}
    wie = org.get("naam") or org.get("adres") or parseaddr(mail.van)[0] or afzender_adres(mail.van)
    adres = org.get("adres") or afzender_adres(mail.van)
    geleerd = store.afzender_regel(afzender_adres(mail.van))
    project = (vast_project or (geleerd["project"] if geleerd else None) or store.project_van_afzender(adres)
               or store.project_van_afzender(afzender_adres(mail.van)) or "overig")
    titel = u.get("titel") or mail.onderwerp
    plek = f", {u['plaats']}" if u.get("plaats") else ""
    soort = u["soort"]
    if soort == "antwoord":
        a = u.get("antwoord") or {}
        werkwoord = {"ACCEPTED": "accepted", "DECLINED": "declined", "TENTATIVE": "tentatively accepted",
                     "DELEGATED": "delegated"}.get(a.get("status", ""), "answered")
        samenvatting = f"{a.get('naam') or a.get('adres') or wie} {werkwoord} your invitation: {titel}, {u['wanneer']}."
    elif soort == "afgezegd":
        samenvatting = f"Cancelled by {wie}: {titel}, {u['wanneer']}."
    elif soort == "gewijzigd":
        samenvatting = f"Changed invitation from {wie}: {titel}, now {u['wanneer']}{plek}."
    elif soort == "tegenvoorstel":
        samenvatting = f"{wie} proposes another time for {titel}: {u['wanneer']}."
    elif soort == "bestand":
        samenvatting = f"Calendar file from {wie}: {titel}, {u['wanneer']}{plek}."
    else:
        samenvatting = f"Invitation from {wie}: {titel}, {u['wanneer']}{plek}."
    reden = "calendar invitation, read from its calendar part; not sent to Claude"
    if soort == "antwoord":
        s = Sortering(project=project, actie="ter_info", prioriteit="laag", deadline=None,
                      samenvatting=samenvatting, reden=reden)
        return s, ("wacht" if belangrijk else "ter_info"), u
    s = Sortering(project=project, actie="agenda", prioriteit="hoog" if belangrijk else "normaal", deadline=None,
                  samenvatting=samenvatting, reden=reden)
    return s, "wacht", u


def herken_uitnodigingen(cfg: Config, store: Store, bronnen: dict, agenda=None) -> int:
    """Mail in To do die eigenlijk een uitnodiging is (verwerkt vóór deze versie): omzetten naar een uitnodiging.
    Leest per mail het hele bericht uit Mail; verstuurt en verplaatst niets."""
    from .models import Email as _Email
    aantal = 0
    for status in ("wacht", "handmatig", "fout"):
        for r in store.items(status=status):
            it = store.item(r["id"])
            if it is None or it["uitnodiging"]:
                continue
            bron = bronnen.get(it["bron"])
            if bron is None or not hasattr(bron, "lees_uitnodiging"):
                continue
            u = bron.lees_uitnodiging(it["bron_id"], it["thread_id"])
            if not u:
                continue
            mail = _Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                          onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]),
                          tekst=it["tekst"] or "", thread_id=it["thread_id"])
            vast_project, _ = sorteer_met_regels(cfg, mail)
            s, nieuwe_status, u = sorteer_uitnodiging(cfg, store, mail, u, agenda, vast_project,
                                                      is_belangrijk(cfg, store, mail.van))
            store.zet_als_uitnodiging(it["id"], s, nieuwe_status, u)
            if it["categorie_door"] != "jij":   # een les uit het rooster wordt Teaching
                from .categorie import categoriseer_item
                store.zet_categorie(it["id"], None, None)
                categoriseer_item(cfg, store, it["id"])
            aantal += 1
    return aantal


# Een mail waarin iemand wil afspreken of een moment noemt: eerst de agenda nakijken, zodat het concept niets toezegt
# op een moment dat je niet kunt. Alleen de nieuwe tekst telt, niet het geciteerde origineel.
AFSPRAAK_WOORDEN = re.compile(
    r"\b(afspraak|afspreken|afspreekt|meeting|meet|call|bellen|koffie|coffee|kennismak\w*|overleg|gesprek|zoom|teams|"
    r"beschikbaar|available|availability|schikt|uitkomt|past het|inplannen|plannen|schedule)\b", re.IGNORECASE)
MOMENT_WOORDEN = re.compile(
    r"\b(maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag|monday|tuesday|wednesday|thursday|friday|"
    r"saturday|sunday|morgen|overmorgen|tomorrow|volgende week|next week)\b|\b\d{1,2}[.:]\d{2}\b|\b\d{1,2}\s*(uur|u|am|pm)\b|"
    r"\b\d{1,2}\s+(jan|feb|mrt|maart|apr|mei|may|jun|jul|aug|sep|okt|oct|nov|dec)", re.IGNORECASE)


def lijkt_afspraak(actie: str, tekst: str) -> bool:
    eigen = _eigen_tekst(tekst or "")
    return actie == "agenda" or bool(AFSPRAAK_WOORDEN.search(eigen) and MOMENT_WOORDEN.search(eigen))


def agenda_check(cfg: Config, agenda, verzoek: dict) -> dict:
    """Wat de app in je agenda zag bij de voorgestelde momenten, als blok voor Claude, plus een telling voor het
    paneel. Zonder titels van afspraken: Claude hoort alleen vrij of bezet."""
    from datetime import date as _date
    morgen = _date.today() + timedelta(days=1)

    def dag(x, standaard):
        try:
            return _date.fromisoformat(str(x)[:10]) if x else standaard
        except ValueError:
            return standaard
    vanaf = max(morgen, dag(verzoek.get("vroegst"), morgen))
    uiterlijk = dag(verzoek.get("uiterlijk"), vanaf + timedelta(days=14))
    if uiterlijk < vanaf:
        uiterlijk = vanaf + timedelta(days=7)
    duur = max(15, min(480, int(verzoek.get("duur_minuten") or 30)))
    m = afspraak_momenten(cfg, agenda, verzoek, vanaf, uiterlijk, "", duur)
    noem = lambda d: f"{d:%A} {d.day} {d:%B %Y}"
    regels, bezet = [], 0
    for p in m["voorgesteld"]:
        d = _date.fromisoformat(p["dag"])
        if p["verleden"]:
            stand = "ligt in het verleden"
        elif p["te_vroeg"]:
            stand = "vandaag, te kort dag"
        elif p["vrij"]:
            stand = f"vrij, bijvoorbeeld om {p['vrij'][11:16]}"
        else:
            stand, bezet = "bezet", bezet + 1
        regels.append(f"- {p['omschrijving']} ({noem(d)}): {stand}")
    vrij = [datetime.fromisoformat(x) for x in m["vrij"]]
    blok = ["<agenda_check>", "De app heeft de agenda van de eigenaar nagekeken (werktijd en bestaande afspraken)."]
    if regels:
        blok += ["Momenten uit de mail:"] + regels
    blok.append(f"Vrije momenten van {duur} minuten: " + ", ".join(f"{noem(v)} om {v:%H:%M}" for v in vrij)
                if vrij else "Geen vrije momenten gevonden in de komende twee weken.")
    blok.append("</agenda_check>")
    return {"blok": "\n".join(blok), "telling": {"bezet": bezet, "vrij": len(vrij), "voorgesteld": len(regels)}}


def afspraak_nakijken(cfg: Config, llm, agenda, mail: Email, tekst: str, actie: str, achtergrond: str | None):
    """Bij een mail over een afspraak: wat de afzender wil (Claude) en of je dan kunt (agenda).
    Geeft (verzoek, check) of (None, None). Een fout hier houdt het concept niet tegen; Claude zegt dan niets toe."""
    if not lijkt_afspraak(actie, mail.tekst) or not hasattr(llm, "afspraak_uit_mail"):
        return None, None
    ag = agenda() if callable(agenda) else agenda
    if ag is None:
        return None, None
    try:
        verzoek = llm.afspraak_uit_mail(mail, tekst, achtergrond)
        return verzoek, agenda_check(cfg, ag, verzoek)
    except Exception as e:
        log.warning("agenda nakijken voor %s mislukt: %s", mail.sleutel, e)
        return None, None


def afzender_adres(van: str) -> str:
    return parseaddr(van)[1].lower() or van.strip().lower()


def map_voorstellen(store: Store, item, mappen: list[str], aantal: int = 3) -> list[dict]:
    """Waarschijnlijke mappen voor een mail: eerst waar je deze afzender eerder opborg, dan dit project,
    dan mappen waarvan de naam in het onderwerp voorkomt (ENTER27 -> 'ENTER÷IFITT')."""
    import re
    adres = afzender_adres(item["van"] or "")
    score: dict[str, float] = {}
    reden: dict[str, str] = {}
    for r in store.map_keuzes(item["bron"]):
        if r["map"] not in mappen:
            continue
        if r["adres"] == adres:
            score[r["map"]] = score.get(r["map"], 0) + 10 * r["aantal"]
            reden[r["map"]] = f"used {r['aantal']}× before for this sender"
        elif r["project"] and r["project"] == item["project"]:
            score[r["map"]] = score.get(r["map"], 0) + r["aantal"]
            reden.setdefault(r["map"], f"often used for {item['project']}")
    woorden = {w for w in re.findall(r"[a-z0-9]+", (item["onderwerp"] or "").lower()) if len(w) >= 4}
    for m in mappen:
        mapwoorden = {w for w in re.findall(r"[a-z0-9]+", m.split("/")[-1].lower()) if len(w) >= 4}
        if any(w.startswith(mw) or mw.startswith(w) for w in woorden for mw in mapwoorden):
            score[m] = score.get(m, 0) + 5
            reden.setdefault(m, "name matches the subject")
    project = (item["project"] or "").lower()
    for m in mappen:
        if project and project != "overig" and m.split("/")[-1].strip().lower() == project:
            score[m] = score.get(m, 0) + 3
            reden.setdefault(m, "same name as the project")
    beste = sorted(score, key=lambda m: -score[m])[:aantal]
    return [{"map": m, "reden": reden[m]} for m in beste]


AFGEHANDELD = ("gedaan", "taak", "goedgekeurd", "verzonden")   # uit To do, de stand blijft als de mail verhuist


def kies_plek(store: Store, item, keuzes: list | None = None) -> tuple[str, str]:
    """Waar afgehandelde mail heen gaat: de map waar je eerdere mail van deze afzender opborg, anders de map die je
    voor dit project bijna altijd kiest (minstens drie keer, en in 60% of meer), anders het archief. De app leert
    alleen van mappen die jij kiest, niet van wat hij zelf opbergt."""
    from collections import Counter
    adres = afzender_adres(item["van"] or "")
    keuzes = store.map_keuzes(item["bron"]) if keuzes is None else keuzes
    van_afzender = sorted((r for r in keuzes if r["adres"] == adres), key=lambda r: -r["aantal"])
    if van_afzender:
        return "map:" + van_afzender[0]["map"], "where you filed email from this sender before"
    per_map = Counter()
    for r in keuzes:
        if r["project"] and r["project"] == item["project"]:
            per_map[r["map"]] += r["aantal"]
    if per_map:
        m, n = per_map.most_common(1)[0]
        if n >= 3 and n / sum(per_map.values()) >= 0.6:
            return "map:" + m, f"your usual folder for {item['project']}"
    return "archief", "no usual folder yet"


def plek_naam(plek: str | None) -> str | None:
    if not plek:
        return None
    return "your archive" if plek == "archief" else plek[4:].split("/")[-1] if plek.startswith("map:") else plek


def _mid(it) -> str | None:
    try:
        return it["thread_id"]
    except (KeyError, IndexError, TypeError):
        return None


def verplaats_bij_bron(bron, items: list, bron_ids: list[str], doel: str, gelezen: bool = True) -> dict:
    """bron.verplaats, met de Message-ID's erbij als de bron die kent: het nummer van een mail verandert soms.
    gelezen=False: de mail ongelezen laten (alleen als de bron dat kan)."""
    import inspect
    try:
        params = inspect.signature(bron.verplaats).parameters
    except (TypeError, ValueError):
        params = {}
    extra = {}
    if "message_ids" in params:
        extra["message_ids"] = [_mid(it) for it in items]
    if not gelezen and "gelezen" in params:
        extra["gelezen"] = False
    return bron.verplaats(bron_ids, doel, **extra)


def _berg_op_bij_bron(bron, paren: list, slot) -> dict:
    """paren: [(item, bron_id, doel)] -> per item-id de plek waar hij landde, of None. Een map die niet meer bestaat:
    dan het archief."""
    from collections import defaultdict
    uit: dict = {}
    per_doel = defaultdict(list)
    for it, bid, doel in paren:
        per_doel[doel].append((it, bid))
    for doel, lijst in per_doel.items():
        try:
            with slot:
                res = verplaats_bij_bron(bron, [it for it, _ in lijst], [bid for _, bid in lijst], doel)
        except Exception as e:
            log.warning("opbergen in %s mislukt: %s", doel, e)
            res = {}
        mislukt = []
        for it, bid in lijst:
            if bid in res and res[bid] is None:
                uit[it["id"]] = doel
            else:
                mislukt.append((it, bid))
        if mislukt and doel != "archief":
            try:
                with slot:
                    res2 = verplaats_bij_bron(bron, [it for it, _ in mislukt], [bid for _, bid in mislukt], "archief")
            except Exception:
                res2 = {}
            for it, bid in mislukt:
                uit[it["id"]] = "archief" if bid in res2 and res2[bid] is None else None
        else:
            for it, _ in mislukt:
                uit[it["id"]] = None
    return uit


def berg_op(cfg: Config, store: Store, bronnen: dict, item_ids: list[int], slot=None) -> dict:
    """Afgehandelde mail (Done, een taak, Move tasks to Planning, de achterstand) naar de plek waar hij hoort
    (kies_plek). De stand blijft: Done blijft Done; opgeborgen_in onthoudt waar hij ging, voor Undo. Mail die al
    niet meer in je inbox staat, laat de app staan. Geeft per item de plek, of None."""
    from collections import defaultdict
    from contextlib import nullcontext
    if not cfg.opbergen_na_afhandelen:
        return {}
    slot = slot or nullcontext()
    per_bron = defaultdict(list)
    for i in item_ids:
        it = store.item(i)
        if it is not None and not it["opgeruimd"]:
            per_bron[it["bron"]].append(it)
    uit: dict = {}
    for naam, items in per_bron.items():
        bron = bronnen.get(naam)
        if bron is None or not hasattr(bron, "verplaats"):
            continue
        huidig = {it["bron_id"]: it["bron_id"] for it in items}
        if hasattr(bron, "beantwoord"):        # staat hij er nog, en onder welk nummer
            try:
                with slot:
                    stand = bron.beantwoord([(it["bron_id"], it["thread_id"]) for it in items])
            except Exception as e:
                log.warning("%s: niet na te gaan wat er nog in je inbox staat: %s", naam, e)
                continue
            for it in list(items):
                wat, nr = stand.get(it["bron_id"], ("nee", None))
                if wat == "weg":
                    store.zet_opgeruimd(it["id"], "weg")
                    items.remove(it)
                elif nr:
                    huidig[it["bron_id"]] = nr
        res = _berg_op_bij_bron(bron, [(it, huidig[it["bron_id"]], kies_plek(store, it)[0]) for it in items], slot)
        for it in items:
            plek = res.get(it["id"])
            if plek:
                store.zet_opgeborgen(it["id"], plek)
                store.log(it["id"], f"opgeborgen na afhandelen: {plek}")
        uit.update(res)
    return uit


def haal_terug_in_inbox(store: Store, bronnen: dict, it) -> None:
    """Mail die de app na afhandelen opborg, terug naar je inbox (bij Undo en Back to To do)."""
    if not it["opgeruimd"] or it["opgeruimd"] == "weg":
        return
    plek = it["opgeborgen_in"] or "archief"
    bron = bronnen.get(it["bron"])
    if bron is None or not hasattr(bron, "terugzetten") or not it["thread_id"]:
        raise ValueError("couldn't bring the email back to your inbox")
    nieuw = bron.terugzetten([it["thread_id"]], plek).get(it["thread_id"], "FOUT:no response")
    if nieuw.startswith("FOUT"):
        raise ValueError(f"couldn't bring the email back to your inbox ({nieuw[5:]})")
    if nieuw != it["bron_id"]:
        store.nieuw_bron_id(it["sleutel"], it["bron"], nieuw)
    store.zet_opgeruimd(it["id"], None)


def berg_slim_op(store: Store, bronnen: dict, item_ids: list[int]) -> str:
    """'Put in their folders' in Tidy up: elke mail naar de plek die kies_plek kiest, na een klik van jou. De app
    leert hier niet van, want het is zijn eigen keuze."""
    from collections import defaultdict
    per_doel = defaultdict(list)
    for i in item_ids:
        it = store.item(i)
        if it is not None:
            per_doel[kies_plek(store, it)[0]].append(i)
    if not per_doel:
        return "Nothing to file"
    meldingen, n_map, n_archief, mislukt = [], 0, 0, []
    for doel, ids in per_doel.items():
        m = verplaats_items(store, bronnen, ids, doel, leer=False)
        gelukt = int(m.split(" ", 1)[0]) if m[:1].isdigit() else 0
        if doel == "archief":
            n_archief += gelukt
        else:
            n_map += gelukt
        if "failed:" in m:
            mislukt.append(m.split("failed:", 1)[1].strip())
    delen = ([f"{n_map} in {'its folder' if n_map == 1 else 'their folders'}"] if n_map else []) + \
            ([f"{n_archief} in your archive"] if n_archief else [])
    melding = (f"{n_map + n_archief} " + ("email" if n_map + n_archief == 1 else "emails") + " filed: " + " and ".join(delen)
               if delen else "Nothing filed")
    return melding + (f"; failed: {'; '.join(mislukt)[:300]}" if mislukt else "")


def verwerk_oude_mail(cfg: Config, store: Store, llm, mail: Email) -> int:
    """Oudere mail, binnengehaald om op te ruimen: geen concept en geen taken, en hij komt in Tidy up onder Older
    email. Het project komt uit je vaste regels en eerdere keuzes; met llm laat je Claude het project kiezen."""
    vast_project, sortering = sorteer_met_regels(cfg, mail)
    geleerd = store.afzender_regel(afzender_adres(mail.van))
    if sortering is None and llm is not None and mag_naar_claude(cfg, mail) and not mail.extra.get("bulk"):
        try:
            with aanleiding(sleutel=mail.sleutel):
                sortering = llm.sorteer(mail, anonimiseer(cfg, mail.tekst), vast_project)
        except Exception as e:   # Claude kan even niet: dan zonder, de mail is er wel
            log.warning("oudere mail %s zonder Claude: %s", mail.sleutel, e)
    if sortering is None:
        project = vast_project or (geleerd["project"] if geleerd is not None else None) or "overig"
        sortering = Sortering(project=project, actie="ter_info", prioriteit="laag", deadline=None,
                              samenvatting=mail.onderwerp, reden="older email, brought in to tidy up")
    item_id = store.nieuw_item(mail, sortering, None, "oud")
    try:
        from .categorie import categoriseer_item
        categoriseer_item(cfg, store, item_id)
    except Exception as e:
        log.warning("categorie voor %s: %s", mail.sleutel, e)
    return item_id


MAANDEN_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]


def tel_oude_mail(cfg: Config, store: Store, bronnen: dict) -> dict:
    """Hoeveel oudere mail staat er nog in je inbox (ouder dan de gewone ronde), en hoeveel daarvan kent attaché nog
    niet, per maand. Leest alleen de lijst (nummer, datum, Message-ID): niets wordt opgehaald, verplaatst of naar
    Claude gestuurd, en er verandert niets in attaché."""
    nu_ = datetime.now().astimezone()
    grens = nu_ - timedelta(days=cfg.terugkijken_dagen)
    per_maand: dict = {}
    totaal = nieuw = 0
    oudste = None
    for naam, bron in bronnen.items():
        if not hasattr(bron, "lijst"):
            continue
        for bid, datum, mid in bron.lijst(nu_ - timedelta(days=3650), grens):
            bekend = store.is_bekend_sleutel(f"{naam}:{bid}") or (bool(mid) and store.item_bij_message_id(naam, mid) is not None)
            d = datum.astimezone()
            sleutel = f"{d.year}-{d.month:02d}"
            m = per_maand.setdefault(sleutel, {"maand": sleutel, "label": f"{MAANDEN_EN[d.month - 1]} {d.year}",
                                               "nieuw": 0, "bekend": 0})
            totaal += 1
            if bekend:
                m["bekend"] += 1
            else:
                m["nieuw"] += 1
                nieuw += 1
                oudste = d if oudste is None or d < oudste else oudste
    return {"totaal": totaal, "nieuw": nieuw, "bekend": totaal - nieuw, "grens": grens.isoformat(timespec="minutes"),
            "oudste_nieuw": oudste.isoformat(timespec="minutes") if oudste else None,
            "per_maand": sorted(per_maand.values(), key=lambda m: m["maand"], reverse=True)}


def haal_oude_mail(cfg: Config, store: Store, bronnen: dict, dagen: int = 30, maximum: int = 150,
                   llm=None, voortgang: dict | None = None, alles: bool = False) -> dict:
    """Oudere mail binnenhalen om op te ruimen, in partijen: elke keer de `dagen` vóór wat er al is, hoogstens
    `maximum` mails per keer. Past een venster niet in één keer, dan gaat de volgende keer daar verder. Zonder
    Claude, tenzij je llm meegeeft (alleen het project, geen concepten). Alleen na een klik."""
    with ronde_slot(store):
        nu_ = datetime.now().astimezone()
        uit = {}
        for naam, bron in bronnen.items():
            tot = store.laatst_opgehaald(f"oud:{naam}") or (nu_ - timedelta(days=cfg.terugkijken_dagen))
            van = tot - timedelta(days=dagen)
            if alles:   # alles wat nog niet in attaché staat, van de gewone ronde terug, hoogstens `maximum` per keer
                tot, van = nu_ - timedelta(days=cfg.terugkijken_dagen), nu_ - timedelta(days=3650)
            try:
                mails = bron.haal_op(van, maximum, tot=tot,
                                     overslaan=lambda bid, mid=None, n=naam: herken_mail(store, n, bid, mid))
            except Exception as e:
                log.error("oudere mail uit %s ophalen mislukt: %s", naam, e)
                uit[naam] = {"nieuw": -1, "rest": 0, "tot": tot}
                continue
            totaal = getattr(bron, "laatste_totaal", len(mails))
            nieuw = 0
            for i, mail in enumerate(mails, 1):
                if store.is_bekend(mail):
                    continue
                verwerk_oude_mail(cfg, store, llm, mail)
                nieuw += 1
                if voortgang is not None:
                    voortgang[naam] = f"{i} of {len(mails)}"
            rest = max(0, totaal - len(mails))
            if rest == 0 and alles:   # alles is binnen: de stand gaat naar de oudste mail uit je inbox
                data = [r[1] for r in (getattr(bron, "laatste_rijen_venster", None) or [])] or [m.datum for m in mails]
                if data:
                    store.zet_laatst_opgehaald(f"oud:{naam}", min(data).astimezone())
            elif rest == 0:
                store.zet_laatst_opgehaald(f"oud:{naam}", van)   # dit venster is binnen: de volgende keer verder terug
            venster = len(getattr(bron, "laatste_rijen_venster", None) or [])   # alles in je inbox uit die periode
            store.log(None, f"oudere mail {naam}: {nieuw} nieuw van {van:%d-%m-%Y} tot {tot:%d-%m-%Y}, nog {rest}, "
                            f"{venster} in de inbox uit die periode")
            uit[naam] = {"nieuw": nieuw, "rest": rest, "tot": van if rest == 0 else tot, "van": van, "tot_was": tot,
                         "venster": venster}
        return uit


def verplaats_items(store: Store, bronnen: dict, item_ids: list[int], doel: str, leer: bool = True) -> str:
    """Archiveren of naar de prullenbak, na een klik van de gebruiker. Niets wordt definitief verwijderd.
    leer: een gekozen map onthouden voor de volgende keer (niet als de app zelf de map koos)."""
    if doel not in ("archief", "prullenbak") and not (doel.startswith("map:") and len(doel) > 4):
        raise ValueError(f"onbekend doel: {doel}")
    per_bron: dict[str, list] = {}
    gelukt, mislukt = 0, []
    for i in item_ids:
        item = store.item(i)
        if item is None or item["status"] in ("gearchiveerd", "verwijderd", "opgeborgen", "verplaatst"):
            continue
        if item["status"] in AFGEHANDELD and item["opgeruimd"] and item["opgeruimd"] != "weg":
            try:                                # al opgeborgen: eerst terug, dan naar de nieuwe plek
                haal_terug_in_inbox(store, bronnen, item)
            except ValueError as e:
                mislukt.append(f"{item['onderwerp'][:40]} ({e})")
                continue
            item = store.item(i)
        per_bron.setdefault(item["bron"], []).append(item)

    nieuwe_status = {"archief": "gearchiveerd", "prullenbak": "verwijderd"}.get(doel, "opgeborgen")
    weg = 0
    for bron_naam, items in per_bron.items():
        bron = bronnen.get(bron_naam)
        if bron is None or not hasattr(bron, "verplaats"):
            mislukt += [f"{it['onderwerp'][:40]} (account {bron_naam} can't move email)" for it in items]
            continue
        try:
            res = verplaats_bij_bron(bron, items, [it["bron_id"] for it in items], doel)
        except Exception as e:
            mislukt += [f"{it['onderwerp'][:40]} ({e})" for it in items]
            continue
        for it in items:
            fout = res.get(it["bron_id"], "no result")
            if fout == "WEG":   # al weg uit je inbox (in Outlook of op je telefoon weggegooid): dan is het al gebeurd
                if it["status"] not in AFGEHANDELD:
                    store.bewaar_vorige_status(it["id"], it["status"])
                    store.zet_status(it["id"], "verplaatst")
                    store.zet_niet_in_inbox(it["id"], None)
                store.log(it["id"], f"niet meer in je inbox bij {doel}: buiten attaché weggegooid of verplaatst")
                weg += 1
            elif fout is None and it["status"] in AFGEHANDELD:   # Done blijft Done; alleen de plek verandert
                store.zet_opgeborgen(it["id"], doel)
                if doel.startswith("map:") and leer:
                    store.onthoud_map(bron_naam, doel[4:], afzender_adres(it["van"] or ""), it["project"])
                gelukt += 1
            elif fout is None:
                store.bewaar_vorige_status(it["id"], it["status"])
                store.zet_status(it["id"], nieuwe_status, opmerking=doel[4:] if doel.startswith("map:") else None)
                if doel.startswith("map:") and leer:
                    store.onthoud_map(bron_naam, doel[4:], afzender_adres(it["van"] or ""), it["project"])
                gelukt += 1
            else:
                mislukt.append(f"{it['onderwerp'][:40]} ({fout})")

    waar = ("the archive" if doel == "archief" else "the Bin (you can restore it in Apple Mail)"
            if doel in ("archief", "prullenbak") else f"folder {doel[4:]}")
    delen = []
    if gelukt or not weg:
        delen.append(f"{gelukt} " + ("email" if gelukt == 1 else "emails") + f" moved to {waar}")
    if weg:
        delen.append(("1 email was" if weg == 1 else f"{weg} emails were") + " no longer in your inbox (deleted or moved "
                     "in Outlook or Mail), so attaché put " + ("it" if weg == 1 else "them") + " under Handled as Moved in Mail")
    melding = "; ".join(delen)
    if mislukt:
        melding += f"; failed: {'; '.join(mislukt[:5])}"
    return melding


def markeer_mail(store: Store, bronnen: dict, item_id: int | None, aan: bool, kleur: int = 4) -> str | None:
    """Vlag op de mail achter een taak. Geeft een waarschuwing terug als het niet lukt; de taak gaat altijd door."""
    if not item_id:
        return None
    item = store.item(item_id)
    bron = bronnen.get(item["bron"]) if item else None
    if bron is None or not hasattr(bron, "markeer"):
        return None
    if not aan and store.open_taken_bij_mail(item_id) > 0:
        return None   # er staat nog een andere open taak bij deze mail
    try:
        bron.markeer(item["bron_id"], item["thread_id"], aan, kleur)
        store.log(item_id, "vlag gezet" if aan else "vlag weggehaald")
        return None
    except Exception as e:
        return f"couldn't {'set' if aan else 'remove'} the flag in Mail ({e})"


def maak_taak(store: Store, bronnen: dict, agenda, item_id: int, titel: str, stappen: list[str],
              minuten: int, deadline: str | None, start: datetime | None, archiveren: bool,
              vlag: int | None = 4) -> str:
    """Taak opslaan, eventueel inplannen in de agenda en de mail archiveren. Alleen na een klik."""
    item = store.item(item_id)
    if item is None:
        raise ValueError(f"Item {item_id} does not exist")
    meldingen = []
    gepland = None
    if start is not None:
        if agenda is None:
            raise ValueError("no calendar connected; create the task without scheduling it")
        notities = "\n".join(f"- {s}" for s in stappen) + f"\n\nRegarding: {item['onderwerp']} ({item['van']})"
        meldingen.append(agenda.maak_afspraak(afspraak_titel(titel, stappen), start, start + timedelta(minutes=minuten), notities))
        gepland = start.isoformat(timespec="minutes")
    from .categorie import PROJECT_CATEGORIE
    categorie = item["categorie"] if item["categorie_door"] else PROJECT_CATEGORIE.get(item["project"])
    taak_id = store.nieuwe_taak(item_id, item["project"], titel, deadline, minuten, stappen, gepland, categorie)
    if gepland:
        store.zet_afspraak_id(taak_id, getattr(agenda, "laatste_id", None))
    meldingen.insert(0, "Task created and linked to the email")
    if vlag is not None:   # eerst markeren, dan pas eventueel archiveren
        fout = markeer_mail(store, bronnen, item_id, True, vlag)
        meldingen.append(fout or "flagged as scheduled in Mail")
    if archiveren and item["status"] in ("ter_info", "genegeerd"):
        meldingen.append(verplaats_items(store, bronnen, [item_id], "archief"))
    elif item["status"] in ("ter_info", "genegeerd", "wacht", "fout", "handmatig"):
        # weg uit Beoordelen en Opruimen; het concept-antwoord blijft bewaard en staat klaar bij Beantwoorden
        store.zet_status(item_id, "taak", opmerking="turned into a task; the email stays in the inbox")
    return "; ".join(meldingen)


STOPWOORDEN = set("""de het een en of van voor met op aan te in uit over naar bij om als dat die dit deze is zijn mijn
je jij we wij ze zij er nog ook wel niet maar dan the a an and or of for with on to in at by from about into my me i we you
your it is are be this that these those do did done task taak taken mail email""".split())


def mail_bij_taak(store: Store, tekst: str, maximum: int = 5, dagen: int = 180) -> list[dict]:
    """Verwerkte mail die bij een taak kan horen die je zelf intypt: op de woorden uit je taak, in onderwerp, afzender,
    samenvatting en tekst. Alleen in attaché zelf, zonder Claude. De beste eerst; recente mail telt iets zwaarder."""
    import unicodedata
    def kaal(x: str) -> str:
        return unicodedata.normalize("NFD", str(x or "")).encode("ascii", "ignore").decode().lower()
    woorden = [w for w in re.findall(r"[a-z0-9]{3,}", kaal(tekst))
               if w not in STOPWOORDEN and not re.fullmatch(r"(19|20)\d\d", w)][:8]     # een jaartal zegt weinig
    if not woorden:
        return []
    nu_ = datetime.now().astimezone()
    grens = (nu_ - timedelta(days=dagen)).isoformat()
    rijen = store.db.execute(
        "SELECT i.id, i.status, i.project, i.samenvatting, m.van, m.onderwerp, m.datum, substr(m.tekst, 1, 4000) AS tekst "
        "FROM items i JOIN mails m USING(sleutel) WHERE m.datum >= ? ORDER BY m.datum DESC LIMIT 3000", (grens,)).fetchall()
    uit = []
    for r in rijen:
        velden = [(kaal(r["onderwerp"]), 3), (kaal(r["van"]), 3), (kaal(r["samenvatting"]), 2), (kaal(r["tekst"]), 1)]
        score, raak, sterk = 0.0, [], False
        for w in woorden:
            beste = 0
            for veld, gewicht in velden:
                if re.search(rf"\b{re.escape(w)}", veld):
                    beste = max(beste, gewicht)
            if beste:
                score += beste
                raak.append(w)
                sterk = sterk or beste >= 2
        if not raak or (not sterk and len(raak) < 2):
            continue
        try:
            leeftijd = (nu_ - datetime.fromisoformat(r["datum"])).days
        except (TypeError, ValueError):
            leeftijd = dagen
        score *= (len(raak) / len(woorden)) * (1.0 + max(0, 60 - leeftijd) / 120)
        if r["status"] == "genegeerd":   # nieuwsbrieven en reclame: zelden de mail bij een taak
            score *= 0.5
        uit.append({"id": r["id"], "van": r["van"], "onderwerp": r["onderwerp"], "datum": r["datum"], "status": r["status"],
                    "project": r["project"], "samenvatting": r["samenvatting"], "score": round(score, 2), "woorden": raak})
    return sorted(uit, key=lambda x: -x["score"])[:maximum]


def maak_losse_taak(store: Store, agenda, titel: str, stappen: list[str], minuten: int, deadline: str | None,
                    start: datetime | None, project: str, categorie: str | None = None) -> str:
    """Een taak zonder mail, die je zelf intypte; eventueel meteen ingepland. Alleen na een klik."""
    gepland = None
    meldingen = ["Task created"]
    if start is not None:
        if agenda is None:
            raise ValueError("no calendar connected; create the task without scheduling it")
        notities = "\n".join(f"- {s}" for s in stappen)
        meldingen.append(agenda.maak_afspraak(afspraak_titel(titel, stappen), start, start + timedelta(minutes=minuten), notities))
        gepland = start.isoformat(timespec="minutes")
    taak_id = store.nieuwe_taak(None, project, titel, deadline, minuten, stappen, gepland, categorie)
    if gepland:
        store.zet_afspraak_id(taak_id, getattr(agenda, "laatste_id", None))
    return "; ".join(meldingen)


def plan_bestaande_taak(store: Store, agenda, taak_id: int, start: datetime, minuten: int) -> str:
    """Een open taak in de agenda zetten (vanuit Planning). Alleen na een klik."""
    if agenda is None:
        raise ValueError("no calendar connected")
    t = store.taak(taak_id)
    if t is None:
        raise ValueError("task not found")
    if t["gepland"]:
        raise ValueError("this task is already in your calendar")   # geen dubbele afspraken
    if t["klaar"]:
        raise ValueError("this task is already ticked off")
    stappen = json.loads(t["stappen"] or "[]")
    notities = "\n".join(f"- {s}" for s in stappen)
    if t["item_id"]:
        it = store.item(t["item_id"])
        if it is not None:
            notities += f"\n\nRegarding: {it['onderwerp']} ({it['van']})"
    melding = agenda.maak_afspraak(afspraak_titel(t["omschrijving"], stappen), start,
                                   start + timedelta(minutes=minuten), notities.strip())
    store.plan_taak(taak_id, start.isoformat(timespec="minutes"), minuten)
    store.zet_afspraak_id(taak_id, getattr(agenda, "laatste_id", None))
    return melding


def verzet_taak(store: Store, agenda, taak_id: int, start: datetime, minuten: int) -> str:
    """Ingeplande taak naar een ander moment of een andere duur (slepen in Planning). Overlappen mag."""
    if agenda is None:
        raise ValueError("no calendar connected")
    t = store.taak(taak_id)
    if t is None or not t["gepland"]:
        raise ValueError("this task isn't in your calendar")
    oud = datetime.fromisoformat(t["gepland"])
    stappen = json.loads(t["stappen"] or "[]")
    afspraak = t["afspraak_id"]
    if not afspraak and hasattr(agenda, "zoek_afspraak"):
        afspraak = agenda.zoek_afspraak(oud, t["omschrijving"])
    eind = start + timedelta(minutes=minuten)
    if afspraak and hasattr(agenda, "verplaats_afspraak"):
        melding = agenda.verplaats_afspraak(afspraak, oud, start, eind)
    else:   # de afspraak is weg uit de agenda: een nieuwe maken
        melding = agenda.maak_afspraak(afspraak_titel(t["omschrijving"], stappen), start, eind, "\n".join(f"- {s}" for s in stappen))
        afspraak = getattr(agenda, "laatste_id", None)
    store.plan_taak(taak_id, start.isoformat(timespec="minutes"), minuten)
    store.zet_afspraak_id(taak_id, afspraak)
    return melding


def volg_verzette_afspraken(store: Store, agenda, dag, afspraken: list[dict]) -> int:
    """Een ingeplande taak volgt zijn afspraak als je die buiten attaché verzette, in Outlook of in de app Agenda.

    `afspraken` is wat de agenda nu op `dag` heeft. Staat de afspraak van een taak daartussen, dan krijgt de taak die
    tijd en duur. Stond de taak op `dag` en is zijn afspraak daar weg, dan zoekt attaché hem op id (verzet naar een
    andere dag). Herhaalde afspraken en afspraken van een hele dag tellen niet mee, omdat het id daar niet zegt welk
    moment bij de taak hoort. Is de afspraak nergens te vinden, dan blijft de taak staan: Exchange verandert een id
    soms, en dan zou attaché een taak ten onrechte uit je planning halen. Geeft het aantal bijgewerkte taken."""
    op_id = {a["id"]: a for a in afspraken if a.get("id") and not a.get("heledag") and not a.get("herhaalt")}
    op_dag = {a["id"] for a in afspraken if a.get("id")}
    dag_iso = dag.isoformat()
    bijgewerkt = 0
    for t in store.open_taken():
        aid, gepland = t["afspraak_id"], t["gepland"]
        if not aid or not gepland:
            continue
        a = op_id.get(aid)
        if a is None:
            if aid in op_dag or gepland[:10] != dag_iso or not hasattr(agenda, "afspraak"):
                continue
            try:
                a = agenda.afspraak(aid)
            except Exception as e:
                log.warning("afspraak van taak %s niet te lezen: %s", t["id"], e)
                continue
            if a is None or a.get("heledag") or a.get("herhaalt"):
                continue
        start = a["start"].astimezone()
        minuten = max(5, min(24 * 60, round((a["eind"] - a["start"]).total_seconds() / 60)))
        try:
            oud = datetime.fromisoformat(gepland)
            oud = oud.astimezone() if oud.tzinfo is None else oud
        except ValueError:
            oud = None
        if oud is not None and abs((oud - start).total_seconds()) < 60 and minuten == (t["minuten"] or 30):
            continue
        store.plan_taak(t["id"], start.isoformat(timespec="minutes"), minuten)
        bijgewerkt += 1
    return bijgewerkt


def haal_uit_agenda(store: Store, agenda, taak_id: int) -> str:
    """Ingeplande taak weer uit je agenda: de afspraak weg, de taak terug bij 'Nog in te plannen'. Na een klik."""
    if agenda is None:
        raise ValueError("no calendar connected")
    t = store.taak(taak_id)
    if t is None or not t["gepland"]:
        raise ValueError("this task isn't in your calendar")
    if t["afspraak_eigen"]:   # je eigen afspraak: alleen de koppeling los, de afspraak blijft staan
        store.ontplan_taak(taak_id)
        return "Unlinked; your event stays in your calendar and the task is back under To schedule"
    afspraak = t["afspraak_id"]
    if not afspraak and hasattr(agenda, "zoek_afspraak"):   # taken van vóór deze versie: zoeken op tijd en titel
        afspraak = agenda.zoek_afspraak(datetime.fromisoformat(t["gepland"]), t["omschrijving"])
    weg = bool(afspraak) and hasattr(agenda, "verwijder_afspraak") and agenda.verwijder_afspraak(afspraak)
    store.ontplan_taak(taak_id)
    return ("Removed from your calendar; the task is back under To schedule" if weg else
            "The event was no longer in your calendar; the task is back under To schedule")


def open_antwoord(store: Store, bronnen: dict, item_id: int, tekst: str) -> str:
    """Antwoordvenster openen voor de mail achter een taak. Verandert niets aan taak of status."""
    item = store.item(item_id)
    if item is None:
        raise ValueError("email not found")
    bron = bronnen.get(item["bron"])
    if bron is None:
        raise ValueError(f"Account '{item['bron']}' is no longer in the configuration")
    store.zet_concept(item_id, tekst)
    if tekst.strip():
        store.zet_eigen_antwoord(item_id, tekst)
    melding = bron.maak_concept(item["bron_id"], tekst, item["onderwerp"], item["van"], message_id=item["thread_id"])
    store.log(item_id, "antwoord geopend vanuit taak")
    return melding


def zet_terug(store: Store, bronnen: dict, item_ids: list[int]) -> str:
    """Ongedaan maken van archiveren, opbergen of verwijderen: mail terug naar de inbox, item terug in de lijst."""
    gelukt, mislukt = 0, []
    for i in item_ids:
        it = store.item(i)
        if it is not None and it["status"] in AFGEHANDELD and it["opgeruimd"] and it["opgeruimd"] != "weg":
            try:
                haal_terug_in_inbox(store, bronnen, it)
                gelukt += 1
            except ValueError as e:
                mislukt.append(f"{it['onderwerp'][:40]} ({e})")
            continue
        if it is None or it["status"] not in ("gearchiveerd", "verwijderd", "opgeborgen"):
            continue
        van = {"gearchiveerd": "archief", "verwijderd": "prullenbak"}.get(it["status"]) or f"map:{it['opmerking']}"
        bron = bronnen.get(it["bron"])
        if bron is None or not hasattr(bron, "terugzetten") or not it["thread_id"]:
            mislukt.append(it["onderwerp"][:40])
            continue
        try:
            res = bron.terugzetten([it["thread_id"]], van)
        except Exception as e:
            mislukt.append(f"{it['onderwerp'][:40]} ({e})")
            continue
        nieuw = res.get(it["thread_id"], "FOUT:geen antwoord")
        if nieuw.startswith("FOUT"):
            mislukt.append(f"{it['onderwerp'][:40]} ({nieuw[5:]})")
            continue
        if nieuw != it["bron_id"]:
            store.nieuw_bron_id(it["sleutel"], it["bron"], nieuw)
        store.zet_status(i, it["vorige_status"] or "ter_info")
        store.db.execute("UPDATE items SET opmerking=NULL WHERE id=?", (i,))   # mapnaam e.d. niet als melding tonen
        store.db.commit()
        gelukt += 1
    melding = f"{gelukt} " + ("email" if gelukt == 1 else "emails") + " back in your inbox"
    if mislukt:
        melding += f"; failed: {'; '.join(mislukt[:3])}"
    return melding


def afspraak_titel(titel: str, stappen: list[str]) -> str:
    """Titel met de eerste concrete stap erin (als-dan-plan: om 14:00 begin ik met X)."""
    eerste = next((s.strip() for s in stappen if s.strip()), "")
    if not eerste:
        return titel
    return f"{titel} · start with: {eerste[0].lower() + eerste[1:]}"


class RondeBezig(RuntimeError):
    """Er loopt al een mailronde (gepland of vanuit de app)."""


WEGGEZET = ("gearchiveerd", "opgeborgen", "verwijderd", "verplaatst")   # verplaatst: door jou, buiten attaché om


def herken_mail(store: Store, bron: str, bron_id: str, message_id: str | None) -> bool:
    """Is deze mail al verwerkt? Eerst op het nummer van Apple Mail, dan op het Message-ID. Dat nummer verandert
    als een mail verplaatst wordt of Mail de inbox opnieuw opbouwt; het Message-ID nooit (fout 5).

    Een bekende mail met een nieuw nummer krijgt dat nummer, zonder Claude. Had attaché hem weggezet (archief,
    een map, de prullenbak, of na je antwoord gearchiveerd) en staat hij nu weer in je inbox, dan heb je hem
    zelf teruggezet: het item komt terug in To do of Tidy up. Stond hij al die tijd in je inbox (Mail bouwde
    hem opnieuw op), dan verandert er niets."""
    if store.is_bekend_sleutel(f"{bron}:{bron_id}"):
        return True
    it = store.item_bij_message_id(bron, message_id) if message_id else None
    if it is None:
        return False
    store.nieuw_bron_id(it["sleutel"], bron, bron_id)
    if it["status"] in WEGGEZET or it["opgeruimd"]:
        if store.open_taken_bij_mail(it["id"]) > 0:
            store.log(it["id"], "zelf teruggezet in de inbox; staat al in Planning bij een taak")
        else:
            vorige = it["vorige_status"] if it["status"] in WEGGEZET else None
            status = vorige if vorige in OPEN_STATUSSEN else "wacht"
            store.zet_terug_in_inbox(it["id"], status, wis_concept=bool(it["eigen_antwoord"]) and status == "wacht")
    else:
        store.log(it["id"], f"nieuw nummer in Mail ({bron_id}), zelfde mail")
    return True


def sluit_verplaatste(store: Store, bron_naam: str, bron, sinds: datetime, nu_: datetime | None = None) -> int:
    """Fout 9: mail die je buiten attaché uit je inbox haalde (in Mail, op je telefoon of in Outlook) gaat uit
    To do en Tidy up. De app vergelijkt met de lijst van je inbox van deze ronde, op nummer en Message-ID. Hij
    sluit pas af als een mail twee rondes achter elkaar ontbreekt, minstens tien minuten na elkaar, zodat een
    haperende synchronisatie niets weghaalt. Een lege lijst (een storing) doet niets. Zet je de mail terug in
    je inbox, dan herkent herken_mail hem en komt hij terug."""
    rijen = getattr(bron, "laatste_rijen", None)
    if not rijen:
        return 0
    nu_ = nu_ or datetime.now().astimezone()
    ids = {r[0] for r in rijen}
    mids = {normaal_message_id(r[2]) for r in rijen if len(r) > 2 and r[2]}
    grens = sinds + timedelta(days=1)          # alleen mail ruim binnen de periode die de lijst beslaat
    gesloten = 0
    for it in store.open_items_van_bron(bron_naam):
        try:
            if datetime.fromisoformat(it["datum"]) <= grens:
                continue
        except (TypeError, ValueError):
            continue
        if it["bron_id"] in ids or (it["thread_id"] and normaal_message_id(it["thread_id"]) in mids):
            if it["niet_in_inbox"]:
                store.zet_niet_in_inbox(it["id"], None)        # was even weg, staat er weer
            continue
        if not it["niet_in_inbox"]:
            store.zet_niet_in_inbox(it["id"], nu_.isoformat(timespec="seconds"))
            continue
        if nu_ - datetime.fromisoformat(it["niet_in_inbox"]) < timedelta(minutes=10):
            continue
        store.bewaar_vorige_status(it["id"], it["status"])
        store.zet_status(it["id"], "verplaatst")
        store.zet_niet_in_inbox(it["id"], None)
        store.log(it["id"], "niet meer in je inbox: buiten attaché verplaatst of weggegooid")
        gesloten += 1
    return gesloten


@contextmanager
def ronde_slot(store: Store):
    """Eén mailronde tegelijk, ook tussen de geplande ronde en de knop Mail ophalen."""
    pad = Path(store.pad)
    slot = pad.with_name(pad.name + ".ronde.lock") if store.pad != ":memory:" else None
    if slot is None:
        yield
        return
    with open(slot, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RondeBezig("A mail round is already running. Try again in a few minutes.") from None
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def run(cfg: Config, store: Store, bronnen: dict, llm: LLM, dagen: int | None = None,
        maximum: int | None = None, voortgang: dict | None = None, agenda=None) -> dict[str, int]:
    """Verwerkt per bron de mail van de afgelopen `terugkijken_dagen` die nog niet verwerkt is, oudste eerst.

    Elke ronde neemt hoogstens `maximum` mails per bron; de volgende ronde gaat verder.
    Al verwerkte mail wordt herkend en niet opnieuw naar Claude gestuurd.
    `voortgang` krijgt per bron het aantal mails dat daarna nog te gaan is.
    """
    if agenda is None:   # pas koppelen als een mail over een afspraak gaat
        cache: dict = {}

        def agenda():
            if "ag" not in cache:
                from .agenda import maak_agenda
                cache["ag"] = maak_agenda(cfg)[0] if (cfg.agenda or {}).get("kalender") else None
            return cache["ag"]
    with ronde_slot(store), aanleiding("ronde"):
        pas_instellingen_toe(cfg, store)
        if getattr(cfg, "lokaal_aan", False):   # wie de eigenaar is, voor de lokale modellen (eenmalig uit Mail)
            from .config import ken_eigenaar
            ken_eigenaar(cfg, store, bronnen)
        if not store.instelling("categorieen_ingedeeld"):   # eenmalig: mail en taken van vóór de categorieën
            try:
                from .categorie import deel_bestaande_in
                n = deel_bestaande_in(cfg, store, llm)
                log.info("%d mail(s) van vóór de categorieën ingedeeld", n)
                store.zet_instelling("categorieen_ingedeeld", datetime.now().astimezone().isoformat(timespec="seconds"))
            except Exception as e:
                log.warning("categorieën indelen mislukt: %s", e)
        if not store.instelling("uitnodigingen_nagekeken"):   # eenmalig: uitnodigingen van vóór deze versie
            try:
                n = herken_uitnodigingen(cfg, store, bronnen, agenda)
                if n:
                    log.info("%d mail(s) in To do herkend als uitnodiging", n)
                store.zet_instelling("uitnodigingen_nagekeken", "1")
            except Exception as e:
                log.warning("uitnodigingen nakijken mislukt: %s", e)
        resultaat: dict[str, int] = {}
        uitgaand: dict[str, list] = {}   # per bron: je verstuurde mail van de laatste 30 dagen
        maximum = maximum or cfg.max_mails_per_run
        nu = datetime.now().astimezone()
        sinds = nu - timedelta(days=dagen or cfg.terugkijken_dagen)
        for naam, bron in bronnen.items():
            log.info("%s: mail van de afgelopen %d dagen doorzoeken…", naam, dagen or cfg.terugkijken_dagen)
            try:
                mails = bron.haal_op(sinds, maximum,
                                     overslaan=lambda bid, mid=None, n=naam: herken_mail(store, n, bid, mid))
            except Exception as e:  # een kapotte bron mag de andere niet tegenhouden
                log.error("Ophalen uit %s mislukt: %s", naam, e)
                store.log(None, f"ophalen {naam} mislukt: {e}")
                resultaat[naam] = -1
                continue

            if hasattr(bron, "verzonden_sinds"):   # eerst: als achtergrond bij de nieuwe concepten
                try:
                    uitgaand[naam] = bron.verzonden_sinds(nu - timedelta(days=30))
                    bewaar_verstuurd(store, naam, uitgaand[naam])
                except Exception as e:
                    log.warning("%s: verzonden mail niet te lezen: %s", naam, e)
            totaal = getattr(bron, "laatste_totaal", len(mails))
            te_doen = [m for m in sorted(mails, key=lambda m: (not is_belangrijk(cfg, store, m.van), m.datum))
                       if not store.is_bekend(m)]   # belangrijke afzenders eerst
            log.info("%s: %d onverwerkte mail(s) sinds %s, deze ronde %d", naam, totaal, f"{sinds:%d-%m}", len(te_doen))
            nieuw = 0
            nieuwsbrieven = []   # (item, mail): voor archiveren na het sorteren (automatisch.py)
            for i, mail in enumerate(te_doen, 1):
                log.info("%s %d/%d: %s", naam, i, len(te_doen), mail.onderwerp[:70])
                try:
                    item_id = verwerk_mail(cfg, store, llm, mail, agenda)
                except Exception as e:  # deze mail is niet opgeslagen; de volgende ronde probeert hem opnieuw
                    log.error("%s: %s overgeslagen door een fout, volgende ronde opnieuw: %s", naam, mail.sleutel, e)
                    continue
                item = store.item(item_id)
                log.info("   -> %s, %s (%s)", item["project"], item["actie"], item["status"])
                nieuw += 1
                if mail.extra.get("bulk"):
                    nieuwsbrieven.append((item_id, mail))
            if nieuwsbrieven:
                from .automatisch import archiveer_nieuwsbrieven, nieuwsbrieven_aan
                if nieuwsbrieven_aan(cfg):
                    try:
                        a = archiveer_nieuwsbrieven(cfg, store, naam, bron, nieuwsbrieven)
                        if a["gearchiveerd"]:
                            log.info("%s: %d nieuwsbrief/nieuwsbrieven automatisch gearchiveerd (ongelezen)", naam,
                                     a["gearchiveerd"])
                        if a["limiet"]:
                            log.warning("daglimiet automatische acties bereikt; archiveren gestopt tot morgen")
                    except Exception as e:   # het archiveren mag de ronde niet laten mislukken
                        log.warning("%s: nieuwsbrieven archiveren mislukt: %s", naam, e)
            try:
                weg = sluit_verplaatste(store, naam, bron, sinds)
                if weg:
                    log.info("%s: %d mail(s) uit To do en Tidy up gehaald; je verplaatste ze buiten attaché", naam, weg)
            except Exception as e:
                log.warning("%s: nakijken wat je zelf verplaatste mislukt: %s", naam, e)
            if mails:
                store.zet_laatst_opgehaald(naam, max(m.datum for m in mails))
            rest = max(0, totaal - len(mails))
            if voortgang is not None:
                voortgang[naam] = rest
            if rest:
                log.info("%s: nog %d mail(s) te gaan; de volgende ronde gaat verder", naam, rest)
            store.log(None, f"run {naam}: {len(mails)} van {totaal} verwerkt, nog {rest}")
            resultaat[naam] = nieuw
        try:
            telling = controleer_uitgaand(cfg, store, bronnen, llm, uitgaand=uitgaand)
            log.info("controle: %(taken)d taken en %(beantwoord)d mails lijken al gedaan; wacht op antwoord: "
                     "%(wacht_nieuw)d nieuw, %(wacht_opgelost)d beantwoord", telling)
        except Exception as e:  # de controle mag de ronde niet laten mislukken
            log.warning("controle na de ronde mislukt: %s", e)
        try:
            n = ruim_beantwoord_op(cfg, store, bronnen)
            if n:
                log.info("%d beantwoorde mail(s) gearchiveerd", n)
        except Exception as e:
            log.warning("opruimen na de ronde mislukt: %s", e)
        return resultaat


def keur_goed(store: Store, bronnen: dict, item_id: int, concept: str | None,
              taken: list[dict] | None = None, verzenden: bool = False) -> str:
    """Goedkeuren: concept in Mail zetten (of na jouw bevestigde klik meteen versturen) en taken opslaan.
    Versturen gebeurt alleen vanuit de app na een klik van de gebruiker, nooit tijdens een ronde."""
    item = store.item(item_id)
    if item is None:
        raise ValueError(f"Item {item_id} does not exist")
    if item["status"] not in ("wacht", "fout", "handmatig"):
        raise ValueError(f"Item {item_id} has already been handled ({item['status']})")

    meldingen = []
    concept = (concept or "").strip() or None
    if verzenden and not concept:
        raise ValueError("there is no text to send")
    if verzenden and OPEN_PLEK.search(concept):
        raise ValueError("the draft still contains [FILL IN: …]; fill that in first")
    verzonden = False
    if concept:
        bron = bronnen.get(item["bron"])
        if bron is None:
            raise ValueError(f"Account '{item['bron']}' is no longer in the configuration")
        store.zet_concept(item_id, concept)   # jouw tekst blijft bewaard, ook als Mail hierna faalt
        if verzenden:
            uitkomst = bron.maak_concept(item["bron_id"], concept, item["onderwerp"], item["van"],
                                         message_id=item["thread_id"], verzenden=True)
            verzonden = getattr(bron, "laatste_uitkomst", None) == "verzonden"
            if not verzonden:
                # niet aantoonbaar verstuurd: de mail blijft in Te doen, met jouw tekst bewaard
                store.log(item_id, f"verzenden niet bevestigd: {uitkomst}")
                return uitkomst
            meldingen.append(f"sent to {item['van']}")
        else:
            meldingen.append(bron.maak_concept(item["bron_id"], concept, item["onderwerp"], item["van"],
                                               message_id=item["thread_id"]))
    if taken is None:   # niet aangepast: de taken zoals Claude ze voorstelde
        taken = json.loads(item["taken"] or "[]")
    taken = [t for t in schone_taken(taken) if not t["antwoord"]]   # je antwoordt nu, dus die taak vervalt
    al = [t for t in taken if t.get("al_in_agenda")]   # staat al in je agenda, zonder koppeling: niet naar Planning
    taken = [t for t in taken if not t.get("al_in_agenda")]
    if taken:
        store.voeg_taken_toe(item_id, item["project"], taken)
        meldingen += _taken_melding(taken)
    if al:
        meldingen.append("1 task already in your calendar" if len(al) == 1 else f"{len(al)} tasks already in your calendar")
        store.log(item_id, f"{len(al)} taken niet naar Planning: staan al in je agenda")
    melding = "; ".join(meldingen) or "approved without a draft or tasks"
    store.zet_status(item_id, "verzonden" if verzonden else "goedgekeurd", concept=concept, opmerking=melding)
    if concept:
        store.zet_eigen_antwoord(item_id, concept)
    store.log(item_id, "VERZONDEN na bevestigde klik" if verzonden else "concept in Mail gezet")
    return melding


def ruim_beantwoord_op(cfg: Config, store: Store, bronnen: dict, item_ids: list[int] | None = None,
                       slot=None) -> int:
    """Mail die je via de app beantwoordde naar het archief, zodra je antwoord echt verstuurd is: na Send meteen,
    na Reply in Mail zodra Mail het origineel als beantwoord markeert (dat doet Mail zelf bij versturen).
    Een concept dat je weggooit, laat de mail dus in je inbox. Archiveren zet hem ook op gelezen.
    Mail die al niet meer in je inbox staat, omdat je hem zelf verplaatste, laat de app met rust."""
    from collections import defaultdict
    from contextlib import nullcontext

    if not cfg.opruimen_na_antwoord:
        return 0
    rijen = store.op_te_ruimen(cfg.terugkijken_dagen)
    if item_ids is not None:
        rijen = [r for r in rijen if r["id"] in set(item_ids)]
    per_bron = defaultdict(list)
    for r in rijen:
        per_bron[r["bron"]].append(r)
    slot = slot or nullcontext()
    gelukt = 0
    for bron_naam, items in per_bron.items():
        bron = bronnen.get(bron_naam)
        if bron is None or not hasattr(bron, "verplaats") or not hasattr(bron, "beantwoord"):
            continue
        try:
            with slot:
                stand = bron.beantwoord([(it["bron_id"], it["thread_id"]) for it in items])
        except Exception as e:
            log.warning("%s: niet na te gaan welke mail beantwoord is: %s", bron_naam, e)
            continue
        klaar = []
        for it in items:
            wat, huidig = stand.get(it["bron_id"], ("nee", None))
            if wat == "weg":
                store.zet_opgeruimd(it["id"], "weg")
            elif it["status"] == "verzonden" or wat == "ja":
                klaar.append((it, huidig or it["bron_id"]))
        if not klaar:
            continue
        # niet zomaar het archief: de map waar mail van deze afzender of dit project hoort (kies_plek)
        volledig = {it["id"]: store.item(it["id"]) for it, _ in klaar}
        res = _berg_op_bij_bron(bron, [(volledig[it["id"]], bid, kies_plek(store, volledig[it["id"]])[0]) for it, bid in klaar], slot)
        for it, bid in klaar:
            plek = res.get(it["id"])
            if plek:
                store.zet_opgeborgen(it["id"], plek)
                store.log(it["id"], f"na je antwoord opgeborgen ({plek}) en op gelezen gezet")
                gelukt += 1
            else:
                log.warning("%s: opbergen na je antwoord mislukt voor item %s", bron_naam, it["id"])
    return gelukt


VOORVOEGSEL = re.compile(r"^\s*((re|aw|antw|fw|fwd|wg|doorst)\s*:\s*)+", re.IGNORECASE)
DOORSTUREN = re.compile(r"^\s*(fw|fwd|wg|doorst)\s*:", re.IGNORECASE)
CITAAT = re.compile(r"^\s*(>|Op .+ schreef|On .+ wrote|-{3,}\s*Original Message|Van:\s|From:\s|_{8,})", re.IGNORECASE | re.MULTILINE)


def _kaal_onderwerp(onderwerp: str) -> str:
    return VOORVOEGSEL.sub("", onderwerp or "").strip().lower()


def _eigen_tekst(tekst: str) -> str:
    """Alleen wat je zelf schreef: alles vanaf het geciteerde origineel valt weg."""
    m = CITAAT.search(tekst or "")
    return (tekst[:m.start()] if m else tekst or "").strip()[:3000]


AANHEF = re.compile(r"^(beste|geachte|hoi|hallo|hi|hey|dear|hello|good (morning|afternoon)|goedemorgen|goedemiddag)\b.{0,40},?$", re.IGNORECASE)
KOPREGEL = re.compile(r"^\s*(van|from|aan|to|cc|verzonden|sent|datum|date|onderwerp|subject)\s*:", re.IGNORECASE)


def mail_begin(tekst: str, regels: int = 4, tekens: int = 420) -> tuple[str, bool]:
    """De eerste regels van wat de afzender schreef, voor boven het concept; met of er meer is.

    Zonder citaat; bij een doorgestuurde mail zonder eigen tekst het doorgestuurde deel zonder kopregels."""
    eigen = _eigen_tekst(tekst)
    bron = eigen or "\n".join(r for r in (tekst or "").splitlines() if not KOPREGEL.match(r) and not CITAAT.match(r))
    vol = [r.strip() for r in bron.splitlines() if r.strip()]
    if len(vol) > 1 and AANHEF.match(vol[0]):
        vol = vol[1:]                                     # 'Beste Ruud,' zegt boven het concept weinig
    begin = "\n".join(vol[:regels])
    meer = len(vol) > regels or len(begin) > tekens or len(eigen) < len((tekst or "").strip())
    if len(begin) > tekens:
        begin = begin[:tekens].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return begin, meer


def bewaarde_verstuurd(store: Store, bron_naam: str) -> list[dict]:
    """De verstuurde mail die attaché eerder bewaarde, in de vorm van verzonden_sinds (voor zoek_antwoorden)."""
    uit = []
    for r in store.verstuurd_lijst():
        if r["bron"] != bron_naam:
            continue
        try:
            datum = datetime.fromisoformat(r["datum"])
        except (TypeError, ValueError):
            continue
        uit.append({"message_id": r["message_id"], "aan": r["aan"] or "", "onderwerp": r["onderwerp"] or "",
                    "datum": datum, "tekst": r["tekst"] or "", "in_reply_to": r["verwijzingen"] or "", "references": ""})
    return uit


def zoek_antwoorden(item, verstuurd: list[dict]) -> list[dict]:
    """Door jou verstuurde mail die een antwoord (of doorgestuurde versie) is op deze mail, oudste eerst.

    Zeker: het Message-ID van de mail staat in In-Reply-To of References. Anders: zelfde onderwerp
    (zonder Re:/Fw:) en verstuurd aan de afzender, of doorgestuurd."""
    mid = (item["thread_id"] or "").strip().strip("<>").lower()
    afzender = afzender_adres(item["van"] or "")
    onderwerp = _kaal_onderwerp(item["onderwerp"])
    na = datetime.fromisoformat(item["datum"])
    treffers = []
    for v in verstuurd:
        if v["datum"] <= na:
            continue
        verwijst = f"{v['in_reply_to']} {v['references']}".lower()
        zeker = bool(mid) and mid in verwijst
        zelfde = bool(onderwerp) and _kaal_onderwerp(v["onderwerp"]) == onderwerp and (
            afzender in v["aan"] or bool(DOORSTUREN.match(v["onderwerp"] or "")))
        if zeker or zelfde:
            treffers.append(v)
    return sorted(treffers, key=lambda v: v["datum"])


MID = re.compile(r"<([^<>\s]+)>")


def _ids(tekst: str | None) -> set[str]:
    """Message-ID's uit In-Reply-To/References (of één losse ID), zonder haakjes, in kleine letters."""
    tekst = tekst or ""
    gevonden = {m.lower() for m in MID.findall(tekst)}
    if not gevonden and tekst.strip() and " " not in tekst.strip():
        gevonden = {tekst.strip().strip("<>").lower()}
    return gevonden


def bewaar_verstuurd(store: Store, bron: str, verstuurd: list[dict]) -> None:
    """Je verstuurde mail onthouden als achtergrond voor latere antwoorden (alleen je eigen tekst)."""
    store.bewaar_verstuurd(bron, [{**v, "eigen": _eigen_tekst(v["tekst"])} for v in verstuurd])


def achtergrond(cfg: Config, store: Store, *, sleutel: str, van: str, onderwerp: str, thread_id: str | None,
                verwijzingen: str | None, datum: datetime, dagen: int = 120) -> tuple[str, list[dict]]:
    """Wat Claude moet weten om goed te antwoorden: eerdere mail in dit gesprek (ook jouw antwoorden vanaf
    een ander apparaat), eerdere gesprekken met dezelfde afzender, en wat er met die persoon nog openstaat.

    Alleen je eigen tekst en de nieuwe tekst van elke mail, zonder citaten, en niets van afzenders of
    ontvangers op de lijst 'nooit naar Claude'. Geeft (tekst voor Claude, lijst voor de app)."""
    adres = afzender_adres(van or "")
    kaal = _kaal_onderwerp(onderwerp)
    draad_ids = _ids(thread_id) | _ids(verwijzingen)
    grens = datum - timedelta(days=dagen)
    stukken = []   # (datum, in_draad, richting, wie, onderwerp, tekst)

    def mag(wie: str, ond: str) -> bool:
        return mag_naar_claude(cfg, Email(bron="", bron_id="", van=wie, aan="", onderwerp=ond or "", datum=datum, tekst=""))

    for m in store.mails_met_tekst():
        if m["sleutel"] == sleutel:
            continue
        try:
            d = datetime.fromisoformat(m["datum"])
        except (TypeError, ValueError):
            continue
        if d < grens or d > datum + timedelta(days=1):
            continue
        m_adres = afzender_adres(m["van"] or "")
        in_draad = bool(draad_ids & (_ids(m["thread_id"]) | _ids(m["verwijzingen"]))) or (
            bool(kaal) and _kaal_onderwerp(m["onderwerp"]) == kaal and m_adres == adres)
        if not (in_draad or (adres and m_adres == adres)) or not mag(m["van"] or "", m["onderwerp"]):
            continue
        stukken.append((d, in_draad, "in", m["van"] or m_adres, m["onderwerp"] or "", _eigen_tekst(m["tekst"] or "")))
    for v in store.verstuurd_lijst():
        try:
            d = datetime.fromisoformat(v["datum"])
        except (TypeError, ValueError):
            continue
        if d < grens or d > datum + timedelta(days=1):
            continue
        aan = (v["aan"] or "").lower()
        in_draad = bool(draad_ids & _ids(v["verwijzingen"])) or (bool(kaal) and _kaal_onderwerp(v["onderwerp"]) == kaal
                                                                  and adres in aan)
        if not (in_draad or (adres and adres in aan)) or not mag(aan, v["onderwerp"]):
            continue
        stukken.append((d, in_draad, "uit", aan.split(",")[0].strip(), v["onderwerp"] or "", v["tekst"] or ""))

    draad = sorted([x for x in stukken if x[1]], key=lambda x: x[0])[-8:]
    eerder = sorted([x for x in stukken if not x[1]], key=lambda x: x[0], reverse=True)[:6]
    regels, lijst, ruimte = [], [], 6000

    def blok(x, maat):
        nonlocal ruimte
        d, _, richting, wie, ond, tekst = x
        kop = f"{d.astimezone():%d-%m-%Y} · " + (f"jij aan {wie}" if richting == "uit" else f"van {wie}") + f" · {ond}"
        stuk = f"{kop}\n{tekst[:maat].strip()}"
        if len(stuk) > ruimte:
            return None
        ruimte -= len(stuk)
        lijst.append({"soort": "draad" if x[1] else "eerder", "richting": richting, "datum": d.isoformat(),
                      "wie": wie, "onderwerp": ond})
        return stuk

    if draad:
        regels.append("Eerder in dit gesprek (oud naar nieuw):")
        regels += [b for b in (blok(x, 900) for x in draad) if b]
    if eerder:
        regels.append("Andere recente mail met dezelfde persoon (nieuw naar oud):")
        regels += [b for b in (blok(x, 450) for x in eerder) if b]

    open_taken = []
    for t in store.open_taken():
        if t["item_id"]:
            it = store.item(t["item_id"])
            if it is not None and afzender_adres(it["van"] or "") == adres:
                open_taken.append(f"- {t['omschrijving']}" + (f" (deadline {t['deadline']})" if t["deadline"] else ""))
    if open_taken:
        regels.append("Open taken die al bij deze afzender horen:\n" + "\n".join(open_taken[:6]))
        lijst.append({"soort": "taken", "aantal": len(open_taken)})
    wacht = [w for w in store.wacht_op_lijst("wacht") if adres and adres in (w["aan"] or "").lower()]
    if wacht:
        regels.append("Je wacht nog op antwoord van deze persoon op:\n" + "\n".join(
            f"- {w['onderwerp']} (verstuurd {w['verstuurd'][:10]}){': ' + w['wat'] if w['wat'] else ''}" for w in wacht[:4]))
        lijst.append({"soort": "wacht", "aantal": len(wacht)})
    return anonimiseer(cfg, "\n\n".join(regels)), lijst


def achtergrond_voor_item(cfg: Config, store: Store, it) -> tuple[str, list[dict]]:
    return achtergrond(cfg, store, sleutel=it["sleutel"], van=it["van"] or "", onderwerp=it["onderwerp"] or "",
                       thread_id=it["thread_id"], verwijzingen=it["verwijzingen"],
                       datum=datetime.fromisoformat(it["datum"]))


def is_belangrijk(cfg: Config, store: Store, van: str) -> bool:
    """Staat de afzender op je lijst belangrijke afzenders (config of sterretje in de app)?"""
    adres = afzender_adres(van or "")
    if not adres:
        return False
    for e in list(cfg.belangrijk) + [r["adres"] for r in store.belangrijke()]:
        e = e.strip().lower()
        if not e:
            continue
        if "@" not in e:
            e = "@" + e                       # alleen een domein: istte.org
        if adres == e or (e.startswith("@") and adres.endswith(e)):
            return True
    return False


def plus_werkdagen(dag, n: int, werkdagen: set[int]) -> "date":
    d = dag.date() if isinstance(dag, datetime) else dag   # datetime is ook een date: eerst die
    while n > 0:
        d += timedelta(days=1)
        if d.isoweekday() in werkdagen:
            n -= 1
    return d


VRAAGT = re.compile(r"\?|\b(graag|kun je|kunt u|zou je|zou u|wil je|laat (je|u) .*weten|hoor (ik )?graag|"
                    r"could you|can you|would you|please|let me know|looking forward to)\b", re.IGNORECASE)


def _later_contact(item, verstuurd: list[dict], dagen: int = 14):
    """Laatste mail die je na deze mail aan dezelfde afzender stuurde (ander onderwerp), binnen `dagen`."""
    afzender = afzender_adres(item["van"] or "")
    na = datetime.fromisoformat(item["datum"])
    kandidaten = [v for v in verstuurd if afzender and afzender in v["aan"] and na < v["datum"] <= na + timedelta(days=dagen)]
    return max(kandidaten, key=lambda v: v["datum"]) if kandidaten else None


def controleer_taken(cfg: Config, store: Store, bronnen: dict, llm: LLM | None = None, slot=None) -> int:
    return controleer_uitgaand(cfg, store, bronnen, llm, slot)["taken"]


def controleer_uitgaand(cfg: Config, store: Store, bronnen: dict, llm: LLM | None = None, slot=None,
                        uitgaand: dict | None = None) -> dict:
    """Leest per bron je map Verzonden (van elk apparaat) en doet daar drie dingen mee.

    1. Taken bij een mail die je al beantwoordde krijgen 'lijkt gedaan' (andere taken: Claude kijkt mee).
    2. Mail in Te doen die je al beantwoordde krijgt 'lijkt beantwoord'.
    3. Nieuwe mail waarin jij iets vraagt, komt op de lijst 'wacht op antwoord'.
    Daarna sluit hij 'wacht op antwoord' af voor mail waarop een antwoord binnenkwam.
    De app vinkt en handelt niets zelf af. Geeft tellingen terug."""
    from collections import defaultdict
    from contextlib import nullcontext

    telling = {"taken": 0, "beantwoord": 0, "wacht_nieuw": 0, "wacht_opgelost": 0}
    nu_ = datetime.now().astimezone()
    per_item = defaultdict(list)
    for t in store.open_taken():
        if t["item_id"]:
            per_item[t["item_id"]].append(t)
    taak_items, te_doen, opruimen = defaultdict(list), defaultdict(list), defaultdict(list)
    for item_id in per_item:
        it = store.item(item_id)
        if it is not None:
            taak_items[it["bron"]].append(it)
    for status in ("wacht", "fout", "handmatig"):
        for r in store.items(status=status):
            it = store.item(r["id"])
            te_doen[it["bron"]].append(it)
    for status in ("ter_info", "genegeerd", "oud"):     # Tidy up: alleen een zeker antwoord, geen gok
        for r in store.items(status=status)[:500]:
            it = store.item(r["id"])
            if not it["lijkt_beantwoord"]:
                opruimen[it["bron"]].append(it)

    for bron_naam, bron in bronnen.items():
        if not hasattr(bron, "verzonden_sinds"):
            continue
        items = taak_items[bron_naam] + te_doen[bron_naam]
        # de laatste week; wat al bekeken is, onthoudt de lijst (ook mail die later van je telefoon binnenkomt)
        nieuw_vanaf = nu_ - timedelta(days=7)
        sinds = min([datetime.fromisoformat(it["datum"]) for it in items] + [nieuw_vanaf])
        sinds = max(sinds, nu_ - timedelta(days=30))
        if uitgaand and bron_naam in uitgaand:          # al gelezen aan het begin van de ronde
            verstuurd = [v for v in uitgaand[bron_naam] if v["datum"] > sinds]
        else:
            try:
                with (slot or nullcontext()):
                    verstuurd = bron.verzonden_sinds(sinds)
            except Exception as e:
                log.warning("%s: verzonden mail niet te lezen: %s", bron_naam, e)
                continue
            bewaar_verstuurd(store, bron_naam, verstuurd)

        # 1. taken
        for it in taak_items[bron_naam]:
            telling["taken"] += _taken_met_antwoord(cfg, store, llm, it, per_item[it["id"]], verstuurd)
        # 2. Te doen
        for it in te_doen[bron_naam]:
            antwoorden = zoek_antwoorden(it, verstuurd)
            if antwoorden:
                v = antwoorden[-1]
                soort = "forwarded" if DOORSTUREN.match(v["onderwerp"] or "") else "answered"
                ontvanger = v["aan"].split(",")[0].strip() or "the sender"
                d = v["datum"].astimezone()
                reden = f"You {soort} this email on {d.day} {d:%b %H:%M} (to {ontvanger})."
            else:
                # geen antwoord in dit gesprek, maar wel daarna gemaild met deze persoon: vragen of dat het was
                v = _later_contact(it, verstuurd)
                if v is None:
                    continue
                d = v["datum"].astimezone()
                reden = (f"You emailed this person afterwards, on {d.day} {d:%b %H:%M}, with the subject "
                         f"\u201c{v['onderwerp'] or '(none)'}\u201d. Was that your reply?")
            if it["bewijs"] == v["message_id"]:
                continue          # al gemeld met dit bericht, of door jou op 'nog niet' gezet
            store.zet_lijkt_beantwoord(it["id"], reden, v["message_id"])
            telling["beantwoord"] += 1
        # 2b. Tidy up: ook ouder dan 30 dagen, uit de verstuurde mail die attaché al bewaarde
        if opruimen[bron_naam]:
            bekend = {v["message_id"] for v in verstuurd}
            grens = nu_ - timedelta(days=120)
            alle = list(verstuurd) + [v for v in bewaarde_verstuurd(store, bron_naam)
                                      if v["message_id"] not in bekend and v["datum"] > grens]
            # snel voorfilter: alleen mail waarnaar je verstuurde mail verwijst, of met een onderwerp dat je gebruikte
            verwezen, onderwerpen = set(), set()
            for v in alle:
                verwezen.update(t.strip("<>").lower() for t in f"{v['in_reply_to']} {v['references']}".split() if t)
                onderwerpen.add(_kaal_onderwerp(v["onderwerp"]))
            for it in opruimen[bron_naam]:
                mid = (it["thread_id"] or "").strip().strip("<>").lower()
                if mid not in verwezen and _kaal_onderwerp(it["onderwerp"]) not in onderwerpen:
                    continue
                antwoorden = zoek_antwoorden(it, alle)
                if not antwoorden:
                    continue
                v = antwoorden[-1]
                soort = "forwarded" if DOORSTUREN.match(v["onderwerp"] or "") else "replied to"
                ontvanger = v["aan"].split(",")[0].strip() or "the sender"
                d = v["datum"].astimezone()
                store.zet_lijkt_beantwoord(it["id"], f"You {soort} this email on {d.day} {d:%b %H:%M} (to {ontvanger}).",
                                           v["message_id"])
                telling["beantwoord"] += 1
        # 3. wacht op antwoord
        if cfg.opvolgen_aan:
            telling["wacht_nieuw"] += _nieuwe_wacht_op(cfg, store, llm, bron_naam,
                                                       [v for v in verstuurd if v["datum"] > nieuw_vanaf])

    telling["wacht_opgelost"] = _sluit_wacht_op(store)
    return telling


def _taken_met_antwoord(cfg: Config, store: Store, llm, it, taken: list, verstuurd: list[dict]) -> int:
    """Taak 'Beantwoorden: …' lijkt gedaan zodra er een antwoord is; andere taken legt de app aan Claude voor."""
    antwoorden = zoek_antwoorden(it, verstuurd)
    if not antwoorden:
        return 0
    laatste = antwoorden[-1]
    bewijs = laatste["message_id"]
    ontvanger = laatste["aan"].split(",")[0].strip() or "the sender"
    _d = laatste["datum"].astimezone()
    wanneer = f"{_d.day} {_d:%b %H:%M}"
    nieuw, te_vragen = 0, []
    for t in taken:
        if t["bewijs"] == bewijs:
            continue          # al bekeken met dit antwoord (of door jou op 'nog niet' gezet)
        if t["soort"] == "antwoord":
            soort = "forwarded" if DOORSTUREN.match(laatste["onderwerp"] or "") else "answered"
            store.zet_lijkt_klaar(t["id"], f"You {soort} this email on {wanneer} (to {ontvanger})", bewijs)
            nieuw += 1
        else:
            te_vragen.append(t)
    mail = Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                 onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst="")
    if not te_vragen or llm is None or not hasattr(llm, "taken_gedaan") or not mag_naar_claude(cfg, mail):
        return nieuw
    eigen = "\n\n---\n\n".join(_eigen_tekst(v["tekst"]) for v in antwoorden)
    try:
        oordeel = llm.taken_gedaan(it["onderwerp"] or "", [(t["id"], t["omschrijving"]) for t in te_vragen],
                                   anonimiseer(cfg, eigen))
    except Exception as e:
        log.warning("taakcontrole voor %s mislukt: %s", it["sleutel"], e)
        return nieuw
    klaar = {o.taak_id: o.reden for o in oordeel.taken if o.klaar}
    for t in te_vragen:
        if t["id"] in klaar:
            store.zet_lijkt_klaar(t["id"], f"Your email of {wanneer} to {ontvanger}: {klaar[t['id']]}", bewijs)
            nieuw += 1
        else:
            store.zet_lijkt_klaar(t["id"], None, bewijs)   # bekeken, niet gedaan
    return nieuw


def _nieuwe_wacht_op(cfg: Config, store: Store, llm, bron_naam: str, verstuurd: list[dict]) -> int:
    """Verstuurde mail waarin je iets vraagt: op de lijst, terug in Te doen na x werkdagen zonder antwoord."""
    from .agenda import lees_werktijd
    kandidaten = []
    for v in verstuurd:
        mid = v["message_id"]
        if mid and store.wacht_op_bekend(mid):
            store.vul_wacht_tekst(mid, _eigen_tekst(v["tekst"]))   # oudere regels kregen nog geen tekst
            continue
        if not mid or not v["aan"].strip(" ,"):
            continue
        if all(re.search(r"no-?reply|donotreply|niet-?beantwoorden", a) for a in v["aan"].split(",") if a.strip()):
            continue          # op een no-reply-adres komt geen antwoord
        eigen = _eigen_tekst(v["tekst"])
        ontvangers = Email(bron="", bron_id="", van=v["aan"], aan="", onderwerp=v["onderwerp"] or "",
                           datum=v["datum"], tekst="")
        if not VRAAGT.search(eigen) or not mag_naar_claude(cfg, ontvangers):
            store.nieuw_wacht_op(bron_naam, mid, v["aan"], v["onderwerp"], v["datum"].isoformat(), None,
                                 v["datum"].date().isoformat(), status="geen")   # onthouden: niet opnieuw bekijken
            continue
        kandidaten.append((v, eigen))
    if not kandidaten or llm is None or not hasattr(llm, "verwacht_antwoord"):
        return 0
    werkdagen = lees_werktijd(cfg.agenda).dagen
    nieuw = 0
    for begin in range(0, len(kandidaten), 10):            # tien per vraag aan Claude
        groep = kandidaten[begin:begin + 10]
        try:
            oordeel = llm.verwacht_antwoord([{"nr": i, "aan": v["aan"], "onderwerp": v["onderwerp"],
                                              "tekst": anonimiseer(cfg, eigen)} for i, (v, eigen) in enumerate(groep)])
        except Exception as e:
            log.warning("wacht op antwoord: Claude-fout: %s", e)
            return nieuw
        per_nr = {o.nr: o for o in oordeel.mails}
        for i, (v, _) in enumerate(groep):
            o = per_nr.get(i)
            verwacht = bool(o and o.verwacht_antwoord)
            terug = plus_werkdagen(v["datum"].astimezone(), cfg.opvolgen_werkdagen, werkdagen)
            aan = ", ".join(a.strip() for a in v["aan"].split(",") if a.strip())
            store.nieuw_wacht_op(bron_naam, v["message_id"], aan, v["onderwerp"], v["datum"].isoformat(),
                                 (o.wat if o else None), terug.isoformat(), status="wacht" if verwacht else "geen",
                                 tekst=_eigen_tekst(v["tekst"]))
            nieuw += verwacht
    return nieuw


def _sluit_wacht_op(store: Store) -> int:
    """Kwam er een antwoord binnen? Zeker via In-Reply-To/References, anders zelfde onderwerp van een ontvanger."""
    opgelost = 0
    for w in store.wacht_op_lijst("wacht"):
        verstuurd = datetime.fromisoformat(w["verstuurd"])
        mid = (w["message_id"] or "").strip().strip("<>").lower()
        onderwerp = _kaal_onderwerp(w["onderwerp"])
        ontvangers = {a.strip() for a in (w["aan"] or "").split(",") if a.strip()}
        for m in store.inkomend_sinds((verstuurd - timedelta(days=1)).isoformat()):
            try:
                if datetime.fromisoformat(m["datum"]) <= verstuurd:
                    continue
            except ValueError:
                continue
            zeker = bool(mid) and mid in (m["verwijzingen"] or "").lower()
            zelfde = bool(onderwerp) and _kaal_onderwerp(m["onderwerp"]) == onderwerp and afzender_adres(m["van"] or "") in ontvangers
            if zeker or zelfde:
                store.zet_wacht_op(w["id"], status="beantwoord", antwoord=m["sleutel"])
                opgelost += 1
                break
    return opgelost


def voorstellen_voor(agenda, cfg: Config, taken: list, vanaf: datetime) -> dict[int, str]:
    """Per taak het eerste vrije moment (vóór de deadline als die er is), zonder dat voorstellen botsen."""
    from datetime import date as _date
    from .agenda import lees_werktijd, vrije_momenten
    werk = lees_werktijd(cfg.agenda)
    bezet = agenda.bezet(vanaf, vanaf + timedelta(days=werk.dagen_vooruit + 1))
    gepland: list = []
    uit = {}
    for t in sorted(taken, key=lambda t: (t["deadline"] or "9999", t["id"])):
        minuten = t["minuten"] or 30
        try:
            dl = _date.fromisoformat(t["deadline"]) if t["deadline"] else None
        except ValueError:
            dl = None
        mom = vrije_momenten(bezet + gepland, minuten, vanaf, werk, dl, aantal=1)
        if mom:
            uit[t["id"]] = mom[0].isoformat(timespec="minutes")
            gepland.append((mom[0], mom[0] + timedelta(minutes=minuten)))
    return uit


def afspraak_momenten(cfg: Config, agenda, verzoek: dict, vanaf, uiterlijk, dagdeel: str, duur: int) -> dict:
    """Bij een verzoek om een afspraak: of jij kunt op de momenten uit de mail, en vrije momenten binnen jouw
    voorwaarden (niet vóór, uiterlijk, ochtend of middag, duur). Hoogstens één voorstel per dag."""
    from datetime import date as _date, time as _time
    from .agenda import Werktijd, _volgend_kwartier, lees_werktijd, vrije_momenten
    werk = lees_werktijd(cfg.agenda)
    vandaag = _date.today()

    def dag_van(x):
        try:
            return _date.fromisoformat(str(x)[:10])
        except ValueError:
            return None

    def tijd_van(x, standaard):
        try:
            return _time.fromisoformat(str(x)[:5]) if x else standaard
        except ValueError:
            return standaard
    voorstellen = [(p, dag_van(p.get("dag"))) for p in verzoek.get("voorgesteld") or []]
    voorstellen = [(p, d) for p, d in voorstellen if d]
    begin = min([vanaf] + [d for _, d in voorstellen])
    eind = max([uiterlijk] + [d for _, d in voorstellen])
    van_dt = datetime.combine(begin, _time(0)).astimezone()
    tot_dt = datetime.combine(eind + timedelta(days=1), _time(0)).astimezone()
    if hasattr(agenda, "afspraken"):
        alle = [a for a in agenda.afspraken(van_dt, tot_dt) if not a["heledag"] and not a.get("vrij")]
    else:
        alle = [{"titel": "Bezet", "start": b, "eind": e} for b, e in agenda.bezet(van_dt, tot_dt)]
    bezet = [(a["start"], a["eind"]) for a in alle]
    lengte = timedelta(minutes=duur)
    uit_mail = []
    for p, d in voorstellen:
        start = datetime.combine(d, tijd_van(p.get("van"), werk.begin)).astimezone()
        einde = datetime.combine(d, tijd_van(p.get("tot"), werk.eind)).astimezone()
        gevonden, t = None, _volgend_kwartier(max(start, datetime.now().astimezone()))
        while d >= vandaag and t + lengte <= einde:
            botsing = next((e for b, e in sorted(bezet) if b < t + lengte and e > t), None)
            if botsing is None:
                gevonden = t
                break
            t = _volgend_kwartier(max(botsing, t + timedelta(minutes=15)))
        botsingen = [a["titel"] for a in alle if a["start"] < einde and a["eind"] > start][:3]
        uit_mail.append({"omschrijving": p.get("omschrijving") or d.isoformat(), "dag": d.isoformat(),
                         "vrij": gevonden.isoformat(timespec="minutes") if gevonden and d >= vanaf else None,
                         "botsingen": botsingen, "verleden": d < vandaag, "te_vroeg": vandaag <= d < vanaf})
    w = Werktijd(dagen=werk.dagen, begin=werk.begin, eind=werk.eind,
                 dagen_vooruit=max(1, (uiterlijk - vanaf).days + 1))
    if dagdeel == "ochtend":
        w.eind = min(werk.eind, _time(12, 0))
    elif dagdeel == "middag":
        w.begin = max(werk.begin, _time(13, 0))
    nu_ = max(datetime.now().astimezone(), datetime.combine(vanaf, _time(0)).astimezone())
    vrij = vrije_momenten(bezet, duur, nu_, w, uiterlijk, aantal=4)
    return {"voorgesteld": uit_mail, "vrij": [m.isoformat(timespec="minutes") for m in vrij]}


def houd_vast(store: Store, agenda, item_id: int, momenten: list[str], duur: int, onderwerp: str, met: str) -> str:
    """Aangeboden momenten voorlopig in je agenda, zodat er niets anders in komt. Na een klik."""
    if agenda is None or not hasattr(agenda, "maak_voorlopig"):
        raise ValueError("this calendar can't hold tentative events")
    item = store.item(item_id)
    titel = onderwerp + (f" ({met})" if met else "")
    for m in momenten:
        start = datetime.fromisoformat(m).astimezone()
        eind = start + timedelta(minutes=duur)
        aid = agenda.maak_voorlopig(f"Tentative: {titel}", start, eind,
                                    f"Proposed to {met or 'the sender'}, regarding: {item['onderwerp'] if item else ''}")
        store.bewaar_voorlopig(aid, item_id, titel, start.isoformat(timespec="minutes"), eind.isoformat(timespec="minutes"))
    return (f"{len(momenten)} times held as tentative" if len(momenten) != 1 else "1 time held as tentative")


def bevestig_voorlopig(store: Store, agenda, afspraak_id: str) -> str:
    """Het gekozen moment wordt een echte afspraak; de andere voorlopige momenten van dit verzoek gaan weg."""
    v = store.voorlopig(afspraak_id)
    if v is None:
        raise ValueError("this isn't a tentative time held by the app")
    melding = agenda.bevestig_voorlopig(afspraak_id, v["titel"])
    weg = 0
    for ander in store.voorlopige(v["item_id"]):
        if ander["afspraak_id"] != afspraak_id:
            try:
                agenda.verwijder_afspraak(ander["afspraak_id"])
            except Exception as e:
                log.warning("voorlopig moment niet weg: %s", e)
            store.wis_voorlopig(ander["afspraak_id"])
            weg += 1
    store.wis_voorlopig(afspraak_id)
    return melding + ((f"; {weg} other times released" if weg != 1 else "; 1 other time released") if weg else "")


def geef_voorlopig_vrij(store: Store, agenda, afspraak_id: str) -> str:
    if store.voorlopig(afspraak_id) is None:
        raise ValueError("this isn't a tentative time held by the app")
    agenda.verwijder_afspraak(afspraak_id)
    store.wis_voorlopig(afspraak_id)
    return "Time released"


def deadline_in_agenda(store: Store, agenda, soort: str, rij_id: int) -> str:
    """Deadline van een taak of mail als hele-dag-afspraak in je agenda. Alleen na een klik."""
    from datetime import date as _date
    if agenda is None:
        raise ValueError("no calendar connected")
    if soort == "taak":
        rij = store.taak(rij_id)
        if rij is None:
            raise ValueError("task not found")
        titel, item = rij["omschrijving"], store.item(rij["item_id"]) if rij["item_id"] else None
    else:
        rij = item = store.item(rij_id)
        if rij is None:
            raise ValueError("email not found")
        titel = rij["samenvatting"] or rij["onderwerp"]
    if not rij["deadline"]:
        raise ValueError("there is no deadline")
    if rij["deadline_in_agenda"]:
        raise ValueError("this deadline is already in your calendar")
    try:
        dag = _date.fromisoformat(rij["deadline"])
    except ValueError:
        raise ValueError(f"deadline '{rij['deadline']}' is not a date") from None
    notities = f"Regarding: {item['onderwerp']} ({item['van']})" if item is not None else ""
    melding = agenda.maak_deadline(f"Deadline: {titel}", dag, notities)
    store.zet_deadline_in_agenda(soort, rij_id, dag.isoformat())
    return melding


def ochtend(cfg: Config, store: Store, agenda=None) -> dict:
    """Overzicht voor het begin van de dag: wat er vandaag staat, wat eraan komt en wat blijft liggen."""
    from datetime import date as _date
    from .agenda import lees_werktijd
    nu_ = datetime.now().astimezone()
    vandaag = nu_.date()
    over_week = vandaag + timedelta(days=7)
    werkdagen = lees_werktijd(cfg.agenda).dagen
    open_ = store.open_taken()

    def datum(s):
        try:
            return _date.fromisoformat((s or "")[:10])
        except ValueError:
            return None

    ingepland = [{"id": t["id"], "omschrijving": t["omschrijving"], "gepland": t["gepland"], "minuten": t["minuten"] or 30}
                 for t in open_ if t["gepland"] and datum(t["gepland"]) == vandaag]
    ingepland.sort(key=lambda t: t["gepland"])
    deadlines = []
    for t in open_:
        d = datum(t["deadline"])
        if d and d <= over_week:
            deadlines.append({"soort": "taak", "id": t["id"], "titel": t["omschrijving"], "deadline": d.isoformat(),
                              "ingepland": bool(t["gepland"]), "in_agenda": bool(t["deadline_in_agenda"]),
                              "te_laat": d < vandaag})
    te_doen = [store.item(r["id"]) for st in ("wacht", "fout", "handmatig") for r in store.items(status=st)]
    for it in te_doen:
        d = datum(it["deadline"])
        if d and d <= over_week:
            deadlines.append({"soort": "mail", "id": it["id"], "titel": it["onderwerp"] or it["samenvatting"],
                              "deadline": d.isoformat(), "ingepland": False, "in_agenda": bool(it["deadline_in_agenda"]),
                              "te_laat": d < vandaag})
    deadlines.sort(key=lambda d: d["deadline"])
    grens = plus_werkdagen(vandaag, 0, werkdagen)
    for _ in range(2):                    # twee werkdagen terug
        grens -= timedelta(days=1)
        while grens.isoweekday() not in werkdagen:
            grens -= timedelta(days=1)
    blijft_liggen = [{"id": it["id"], "van": it["van"], "onderwerp": it["onderwerp"],
                      "dagen": (vandaag - datum(it["datum"])).days}
                     for it in te_doen if datum(it["datum"]) and datum(it["datum"]) < grens]
    blijft_liggen.sort(key=lambda x: -x["dagen"])
    zonder_moment = [t for t in open_ if not t["gepland"] and not t["later"] and datum(t["deadline"])
                     and datum(t["deadline"]) <= over_week]
    afspraken = []
    if agenda is not None and hasattr(agenda, "afspraken"):
        try:
            begin = datetime.combine(vandaag, datetime.min.time()).astimezone()
            afspraken = [{"titel": a["titel"], "start": a["start"].isoformat(timespec="minutes"),
                          "heledag": a["heledag"]} for a in agenda.afspraken(begin, begin + timedelta(days=1))
                         if not a.get("vrij")]
            afspraken.sort(key=lambda a: a["start"])
        except Exception as e:
            log.warning("ochtendoverzicht: agenda niet te lezen: %s", e)
    wacht = [w for w in store.wacht_op_lijst("wacht") if w["herinner_op"] <= vandaag.isoformat()]
    gedaan = sum(1 for t in open_ if t["lijkt_klaar"]) + sum(1 for it in te_doen if it["lijkt_beantwoord"])
    belangrijk = sum(1 for it in te_doen if is_belangrijk(cfg, store, it["van"]))
    return {"datum": vandaag.isoformat(), "afspraken": afspraken, "ingepland": ingepland, "deadlines": deadlines[:8],
            "blijft_liggen": blijft_liggen[:5], "blijft_liggen_n": len(blijft_liggen),
            "zonder_moment": [t["id"] for t in zonder_moment], "wacht_op": len(wacht), "lijkt_gedaan": gedaan,
            "belangrijk": belangrijk}


def ochtend_tekst(o: dict) -> str:
    """Eén of twee zinnen voor de melding om 07:45."""
    delen = []
    tijden = [a for a in o["afspraken"] if not a["heledag"]]
    if tijden:
        delen.append((f"{len(tijden)} events" if len(tijden) != 1 else "1 event") + f", the first at {tijden[0]['start'][11:16]}")
    if o["ingepland"]:
        delen.append(f"{len(o['ingepland'])} " + ("task" if len(o["ingepland"]) == 1 else "tasks") + " scheduled")
    if o["deadlines"]:
        delen.append(f"{len(o['deadlines'])} " + ("deadline" if len(o["deadlines"]) == 1 else "deadlines") + " this week")
    if o["belangrijk"]:
        delen.append(f"{o['belangrijk']} from important senders")
    if o["blijft_liggen_n"]:
        delen.append(f"{o['blijft_liggen_n']} " + ("email has" if o["blijft_liggen_n"] == 1 else "emails have") + " been waiting two working days")
    if o["wacht_op"]:
        delen.append(f"{o['wacht_op']} " + ("reply" if o["wacht_op"] == 1 else "replies") + " still outstanding")
    if o["lijkt_gedaan"]:
        delen.append(f"{o['lijkt_gedaan']} " + ("looks" if o["lijkt_gedaan"] == 1 else "look") + " done already")
    if not delen:
        return "Nothing urgent today."
    zin = ", ".join(delen) + "."
    return zin[0].upper() + zin[1:]


def schone_taken(taken: list[dict]) -> list[dict]:
    """Taken uit de app of van Claude: lege weg, minuten tussen 15 en 480, 'antwoord' voor de antwoordtaak."""
    schoon = []
    for t in taken:
        tekst = (t.get("omschrijving") or "").strip()
        if not tekst:
            continue
        try:
            minuten = int(t.get("minuten") or 0) or None
        except (TypeError, ValueError):
            minuten = None
        if minuten is not None:
            minuten = max(15, min(480, minuten))
        uit = {"omschrijving": tekst, "deadline": (t.get("deadline") or None), "minuten": minuten,
               "antwoord": bool(t.get("antwoord"))}
        agenda = _schone_agenda(t.get("agenda"))
        if agenda == "los":
            uit["al_in_agenda"] = True
        elif agenda:
            uit["afspraak"] = agenda
        schoon.append(uit)
    return schoon


def _schone_agenda(a) -> dict | str | None:
    """Wat de app over een taak en je agenda meestuurt: 'los' (staat er al, zonder koppeling) of de afspraak
    {id, start, eind} die attaché eerder vond. Alles wat daar niet op lijkt, telt niet."""
    if a == "los":
        return "los"
    if not isinstance(a, dict) or not a.get("id") or not a.get("start") or not a.get("eind"):
        return None
    try:
        start, eind = datetime.fromisoformat(str(a["start"])), datetime.fromisoformat(str(a["eind"]))
    except ValueError:
        return None
    if eind <= start:
        return None
    return {"id": str(a["id"])[:300], "start": start.isoformat(timespec="minutes"),
            "minuten": max(5, min(600, round((eind - start).total_seconds() / 60)))}


def _taken_melding(taken: list[dict]) -> list[str]:
    """Wat er met de taken gebeurde: nieuw in Planning, gekoppeld aan je afspraak, of overgeslagen."""
    nieuw = sum(1 for t in taken if not t.get("afspraak"))
    gekoppeld = sum(1 for t in taken if t.get("afspraak"))
    uit = []
    if nieuw:
        uit.append("1 task added" if nieuw == 1 else f"{nieuw} tasks added")
    if gekoppeld:
        uit.append("1 task linked to your calendar" if gekoppeld == 1 else f"{gekoppeld} tasks linked to your calendar")
    return uit


# --- taken die al in je agenda staan ---------------------------------------------------------------------------
# Woorden die in veel taken en afspraken staan en dus niets zeggen over wélke afspraak bij een taak hoort.
_ALGEMEEN = set("""
the and for with from your you this that into about over under after before their them then than what when
van voor met een het den der dat die dit naar over door bij aan uit tot nog ook wel niet maar
review reviewen feedback reply answer antwoord antwoorden email emails mail mails draft drafts concept concepten
meeting meetings call calls overleg bespreken bespreking check checken read lezen write schrijven send sturen versturen
prepare voorbereiden voorbereiding finish afronden return changes change track critically critical document documents
application aanvraag edits edit plan planning plannen task taak taken follow opvolgen look kijken team block focus
work werk werken time tijd week weekly wekelijks daily today morgen tomorrow lunch break pauze deadline update
teaching onderwijs lecture lectures college colleges werkcollege tutorial class lesson les research onderzoek
student students studenten module course cursus exam tentamen meeting colleague collega collega's online teams zoom
""".split())


def _kenmerken(tekst: str) -> set[str]:
    """De woorden uit een titel die iets zeggen: zonder accenten, zonder algemene woorden en zonder losse getallen
    (jaartallen), wel codes als 'KA171'."""
    import unicodedata
    t = unicodedata.normalize("NFKD", (tekst or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    uit = set()
    for w in re.findall(r"[a-z0-9]+", t):
        code = any(c.isdigit() for c in w) and any(c.isalpha() for c in w)
        if w in _ALGEMEEN or w.isdigit() or (len(w) < 4 and not code):
            continue
        uit.add(w)
    return uit


def _sterk(w: str) -> bool:
    return len(w) >= 5 or (any(c.isdigit() for c in w) and any(c.isalpha() for c in w))


def _gedeeld(a: set[str], b: set[str]) -> set[str]:
    """Gedeelde woorden, ook als het ene woord in het andere zit ('conceptaanvraag' en 'aanvraagformulier')."""
    uit = a & b
    for x in a:
        for y in b:
            if x != y and min(len(x), len(y)) >= 6 and (x in y or y in x):
                uit.add(min(x, y, key=len))
    return uit


def taken_in_agenda(cfg: Config, store: Store, agenda, item, taken: list[str], nu: datetime | None = None,
                    dagen: int = 35) -> list[dict | None]:
    """Per voorgestelde taak de afspraak die je er zelf al voor in je agenda zette, of None. Alleen op deze Mac:
    de titels van je afspraken gaan nergens heen. attaché kijkt van vandaag tot vijf weken vooruit, slaat
    afspraken over die de hele dag duren, die al bij een taak horen of die attaché vasthoudt, en woorden die in
    drie of meer afspraken voorkomen (terugkerende afspraken, roostercodes) of in de naam van de afzender of van
    jou staan. Een taak en een afspraak horen bij elkaar als ze een woord delen dat iets zegt."""
    uit: list[dict | None] = [None] * len(taken)
    if agenda is None or not hasattr(agenda, "afspraken") or not taken:
        return uit
    nu = nu or datetime.now().astimezone()
    van = nu.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        lijst = agenda.afspraken(van, van + timedelta(days=dagen))
    except Exception as e:
        log.warning("agenda lezen voor taken mislukt: %s", e)
        return uit
    bezet = store.gekoppelde_afspraken()
    kandidaten = [a for a in lijst if a.get("id") and not a.get("heledag") and a["id"] not in bezet
                  and store.voorlopig(a["id"]) is None and a["eind"] > a["start"]]
    hoe_vaak: dict[str, int] = {}
    for a in kandidaten:
        for w in _kenmerken(a.get("titel") or ""):
            hoe_vaak[w] = hoe_vaak.get(w, 0) + 1
    naam, adres = parseaddr(item["van"] or "")
    namen = _kenmerken(f"{naam} {adres.split('@')[0]} {getattr(cfg, 'eigenaar_naam', '') or ''}")
    onderwerp = _kenmerken(item["onderwerp"] or "") - namen
    paren = []
    for i, tekst in enumerate(taken):
        eigen = _kenmerken(tekst) - namen
        rest = onderwerp - eigen
        for a in kandidaten:
            titel = {w for w in _kenmerken(a.get("titel") or "") if hoe_vaak.get(w, 0) < 3} - namen
            gt, go = _gedeeld(eigen, titel), _gedeeld(rest, titel)
            alle = gt | go
            if not alle or not (any(_sterk(w) for w in alle) or len(alle) >= 2):
                continue
            later = a["eind"] >= nu
            paren.append((2 * len(gt) + len(go), later, -abs((a["start"] - nu).total_seconds()), i, a))
    gebruikt = set()
    for score, _, _, i, a in sorted(paren, key=lambda p: p[:3], reverse=True):
        if uit[i] is not None or a["id"] in gebruikt:
            continue
        gebruikt.add(a["id"])
        uit[i] = {"id": a["id"], "titel": a.get("titel") or "", "start": a["start"].isoformat(timespec="minutes"),
                  "eind": a["eind"].isoformat(timespec="minutes")}
    return uit


def zet_taken_klaar(store: Store, bronnen: dict, item_id: int, concept: str | None, taken: list[dict],
                    vlag: int | None = None) -> tuple[str, list[int]]:
    """Taken uit een mail naar je planning, zonder nu te antwoorden. Het concept blijft bij de mail,
    zodat Beantwoorden in Planning het klaar heeft staan. Alleen na een klik."""
    item = store.item(item_id)
    if item is None:
        raise ValueError(f"Item {item_id} does not exist")
    if item["status"] not in ("wacht", "fout", "handmatig"):
        raise ValueError("this email has already been handled")
    taken = schone_taken(taken)
    if not taken:
        raise ValueError("there are no tasks in the list")
    al = sum(1 for t in taken if t.get("al_in_agenda"))
    taken = [t for t in taken if not t.get("al_in_agenda")]
    if not taken:
        raise ValueError("these tasks are already in your calendar, so nothing goes to Planning")
    factor, n = store.tijdfactor(item["project"])
    for t in taken:   # je eigen ervaring met schattingen in dit project
        if t["minuten"] and n >= 3 and abs(factor - 1) >= 0.1 and not t.get("afspraak"):
            t["minuten"] = max(15, min(480, round(t["minuten"] * factor / 15) * 15))
    if concept is not None:
        store.zet_concept(item_id, concept.strip())
    ids = store.voeg_taken_toe(item_id, item["project"], taken)
    store.bewaar_vorige_status(item_id, item["status"])
    store.zet_status(item_id, "taak", opmerking="tasks prepared; the email stays in the inbox")
    store.log(item_id, f"{len(ids)} taken klaargezet")
    melding = ("1 task" if len(ids) == 1 else f"{len(ids)} tasks") + " ready in Planning"
    gekoppeld = sum(1 for t in taken if t.get("afspraak"))
    if gekoppeld:
        melding += f", {gekoppeld} of them on the event already in your calendar"
    if al:
        melding += f"; {al} already in your calendar, not added"
    if vlag is not None:
        fout = markeer_mail(store, bronnen, item_id, True, vlag)
        if fout:
            melding += f"; {fout}"
    return melding, ids


def zet_taken_klaar_terug(store: Store, bronnen: dict, item_id: int, taak_ids: list[int],
                          vlag: int | None = None) -> str:
    """Ongedaan maken van Taken klaarzetten: taken weg (zolang ze open en niet ingepland zijn), mail terug."""
    item = store.item(item_id)
    if item is None or item["status"] != "taak":
        raise ValueError("this email is no longer a task")
    haal_terug_in_inbox(store, bronnen, item)
    eigen = {t["id"] for t in store.open_taken() if t["item_id"] == item_id}
    store.verwijder_open_taken([i for i in taak_ids if i in eigen])
    store.zet_status(item_id, item["vorige_status"] or "wacht")
    if vlag is not None and not any(t["item_id"] == item_id for t in store.open_taken()):
        markeer_mail(store, bronnen, item_id, False, vlag)
    return "Back in To do"


def markeer_gedaan(store: Store, item_id: int) -> str:
    """Geen antwoord nodig: uit Te doen, de mail blijft waar hij staat."""
    item = store.item(item_id)
    if item is None:
        raise ValueError("email not found")
    store.bewaar_vorige_status(item_id, item["status"])
    store.zet_status(item_id, "gedaan")
    return "Done"


def zet_gedaan_terug(store: Store, item_id: int, bronnen: dict | None = None) -> str:
    item = store.item(item_id)
    if item is None or item["status"] != "gedaan":
        raise ValueError("not marked as done")
    if bronnen is not None:
        haal_terug_in_inbox(store, bronnen, item)
    store.zet_status(item_id, item["vorige_status"] or "wacht")
    return "Back in To do"


def terug_naar_te_doen(store: Store, bronnen: dict, item_id: int) -> str:
    """Een afgehandelde mail weer in Te doen zetten, om er toch nog iets mee te doen. Gearchiveerde,
    opgeborgen of weggegooide mail gaat eerst terug naar de inbox. Al verstuurde antwoorden blijven verstuurd."""
    it = store.item(item_id)
    if it is None:
        raise ValueError("email not found")
    if it["status"] in ("gearchiveerd", "opgeborgen", "verwijderd"):
        melding = zet_terug(store, bronnen, [item_id])
        if "failed" in melding:
            raise ValueError(melding)
        return "Back in your inbox and in To do"
    if it["status"] in ("wacht", "fout", "handmatig"):
        return "Already in To do"
    if it["status"] == "verplaatst":   # je verplaatste hem zelf in Mail: de mail blijft waar hij staat
        terug = it["vorige_status"] if it["vorige_status"] in OPEN_STATUSSEN else "wacht"
        store.zet_status(item_id, terug)
        waar = "Tidy up" if terug in ("ter_info", "genegeerd") else "To do"
        return f"Back in {waar}; the email itself is still where you moved it in Mail"
    haal_terug_in_inbox(store, bronnen, it)   # na afhandelen opgeborgen: eerst terug naar de inbox
    terug = it["vorige_status"] if it["vorige_status"] in ("wacht", "fout", "handmatig") else "wacht"
    store.zet_status(item_id, terug)
    store.wis_lijkt_beantwoord(item_id)
    return ("Back in To do; your reply had already been sent" if it["status"] == "verzonden" else "Back in To do")


def wijs_af(store: Store, item_id: int, reden: str | None = None) -> None:
    """Dismiss: het voorstel van Claude klopt niet. De mail blijft in je inbox; Undo zet het item terug."""
    item = store.item(item_id)
    if item is None:
        raise ValueError("email not found")
    store.bewaar_vorige_status(item_id, item["status"])
    store.zet_status(item_id, "afgewezen", opmerking=reden or None)


def zet_afwijzen_terug(store: Store, item_id: int) -> str:
    item = store.item(item_id)
    if item is None or item["status"] != "afgewezen":
        raise ValueError("not dismissed")
    store.zet_status(item_id, item["vorige_status"] if item["vorige_status"] in OPEN_STATUSSEN else "wacht")
    return "Back in To do"


def overzicht(cfg: Config, store: Store, uren: int = 24) -> str:
    """Overzicht in Markdown, per project."""
    sinds = (datetime.now().astimezone() - timedelta(hours=uren)).isoformat(timespec="seconds")
    regels = [f"# Email overview, {datetime.now():%A} {datetime.now().day} {datetime.now():%B %Y, %H:%M}", ""]
    for p in cfg.projecten:
        wacht = store.items(status="wacht", project=p)
        fout = store.items(status="fout", project=p) + store.items(status="handmatig", project=p)
        info = store.items(status="ter_info", project=p, sinds=sinds)
        taken = store.open_taken(p)
        if not (wacht or fout or info or taken):
            continue
        regels.append("## " + {"onderwijs": "Teaching", "onderzoek": "Research", "istte": "ISTTE", "overig": "Other"}.get(p, p.capitalize()))
        if wacht:
            regels.append(f"**Waiting for you ({len(wacht)})**")
            for i in wacht:
                dl = f", deadline {i['deadline']}" if i["deadline"] else ""
                regels.append(f"- [{i['prioriteit']}{dl}] {i['samenvatting']} ({i['van']})")
        if fout:
            regels.append(f"**Check yourself ({len(fout)})**")
            for i in fout:
                regels.append(f"- {i['onderwerp']} ({i['van']}): {i['opmerking'] or i['reden']}")
        if taken:
            regels.append(f"**Open tasks ({len(taken)})**")
            for t in taken:
                regels.append(f"- {t['omschrijving']}" + (f" (by {t['deadline']})" if t["deadline"] else ""))
        if info:
            regels.append(f"**FYI, last {uren} hours ({len(info)})**")
            for i in info:
                regels.append(f"- {i['samenvatting']}")
        regels.append("")
    if len(regels) == 2:
        regels.append("Nothing new.")
    return "\n".join(regels)
