"""Wat attaché zelf doet, zonder klik van jou (ontwerp/veilige-basis.md, regel 3).

Elke automatische actie komt in het logboek (tabel auto_acties) met Undo, er geldt een daglimiet, en onder Settings
staat een schakelaar die alles stopt. De eerste actie: nieuwsbrieven archiveren van afzenders die jij bevestigde.

attaché archiveert een mail alleen als beide kloppen: de afzender staat op je lijst, en de mail is herkend als
nieuwsbrief (afmeldlink of bulkmarkering). Nooit mail van een belangrijke afzender, nooit een antwoord op mail die je
zelf stuurde, en nooit mail die attaché in To do zou zetten. De mail blijft ongelezen. Claude komt er niet aan te pas."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from .config import Config
from .store import Store

log = logging.getLogger("mailagent")

DAGLIMIET = 50   # automatische acties per dag; daarna stopt alles tot morgen
DREMPEL = 3      # zo vaak ongelezen gearchiveerd, dan stelt attaché de afzender voor
TIDY_UP = ("genegeerd", "ter_info")   # alleen mail die toch al in Tidy up zou staan


def aan(cfg: Config) -> bool:
    return bool(getattr(cfg, "auto_aan", True))


def nieuwsbrieven_aan(cfg: Config) -> bool:
    return aan(cfg) and bool(getattr(cfg, "nieuwsbrieven_archiveren", False))


def begin_vandaag() -> str:
    return datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")


def over_vandaag(store: Store) -> int:
    return max(0, DAGLIMIET - store.auto_acties_sinds(begin_vandaag()))


def _adres(van: str | None) -> str:
    from .pipeline import afzender_adres
    return afzender_adres(van or "")


def waarom_niet(cfg: Config, store: Store, item, mail_bulk: bool, verwijzingen: str | None,
                eigen: set[str] | None = None) -> str | None:
    """None als attaché deze mail zelf mag archiveren, anders de reden waarom niet."""
    from .pipeline import _ids, is_belangrijk
    if not nieuwsbrieven_aan(cfg):
        return "switched off"
    if not mail_bulk:
        return "not recognised as a newsletter"
    adres = _adres(item["van"])
    regel = store.auto_afzender(adres)
    if regel is None or regel["stand"] != "aan":
        return "sender not on your list"
    if is_belangrijk(cfg, store, item["van"] or ""):
        return "important sender"
    if item["status"] not in TIDY_UP:
        return "attaché put it in To do"
    if _ids(verwijzingen) & (eigen if eigen is not None else store.eigen_message_ids()):
        return "a reply to email you sent"
    return None


def archiveer_nieuwsbrieven(cfg: Config, store: Store, bron_naam: str, bron, kandidaten: list[tuple[int, object]]) -> dict:
    """Na het sorteren in een ronde: archiveer de nieuwsbrieven die mogen, ongelezen. kandidaten: [(item_id, mail)].
    Geeft {'gearchiveerd': n, 'limiet': bool}."""
    from .pipeline import verplaats_bij_bron
    uit = {"gearchiveerd": 0, "limiet": False}
    if not nieuwsbrieven_aan(cfg) or not kandidaten or bron is None or not hasattr(bron, "verplaats"):
        return uit
    eigen = store.eigen_message_ids()
    items = []
    for item_id, mail in kandidaten:
        it = store.item(item_id)
        if it is None:
            continue
        if waarom_niet(cfg, store, it, bool(mail.extra.get("bulk")), mail.extra.get("verwijzingen"), eigen) is None:
            items.append(it)
    if not items:
        return uit
    ruimte = over_vandaag(store)
    if len(items) > ruimte:
        uit["limiet"] = True
        meld_limiet(store)
        items = items[:ruimte]
    if not items:
        return uit
    try:
        res = verplaats_bij_bron(bron, items, [it["bron_id"] for it in items], "archief", gelezen=False)
    except Exception as e:
        log.warning("%s: nieuwsbrieven archiveren mislukt: %s", bron_naam, e)
        return uit
    for it in items:
        if res.get(it["bron_id"], "no result") is not None:   # WEG of een fout: niets gedaan
            continue
        store.bewaar_vorige_status(it["id"], it["status"])
        store.zet_status(it["id"], "gearchiveerd")
        adres = _adres(it["van"])
        store.nieuwe_auto_actie("archief", it["id"], adres, "newsletter from a sender on your list")
        store.log(it["id"], "automatisch gearchiveerd (ongelezen): nieuwsbrief van een afzender op je lijst")
        uit["gearchiveerd"] += 1
    return uit


def meld_limiet(store: Store) -> None:
    """Eén melding per dag als de daglimiet bereikt is."""
    vandaag = begin_vandaag()[:10]
    if store.instelling("auto_limiet_gemeld") == vandaag:
        return
    store.zet_instelling("auto_limiet_gemeld", vandaag)
    store.log(None, f"daglimiet van {DAGLIMIET} automatische acties bereikt; gestopt tot morgen")
    from .melding import meld
    meld("Automatic archiving stopped for today",
         f"attaché reached its limit of {DAGLIMIET} automatic actions today. It starts again tomorrow.")


def maak_ongedaan(store: Store, bronnen: dict, actie_id: int) -> str:
    """Undo: de mail terug in je inbox en in Tidy up."""
    from .pipeline import zet_terug
    a = store.auto_actie(actie_id)
    if a is None:
        raise ValueError("unknown action")
    if a["ongedaan"]:
        return "Already undone"
    melding = zet_terug(store, bronnen, [a["item_id"]])
    if melding.startswith("1 "):
        store.auto_ongedaan(actie_id)
        store.log(a["item_id"], "automatisch archiveren ongedaan gemaakt (Undo)")
        return "Back in your inbox and in Tidy up"
    raise ValueError(melding)


def voorstellen(cfg: Config, store: Store, maximum: int = 3) -> list[dict]:
    """Afzenders van wie je minstens DREMPEL keer mail archiveerde zonder hem te openen, van wie mail als
    nieuwsbrief herkend werd, en over wie je nog niets besliste. Belangrijke afzenders nooit."""
    from .pipeline import is_belangrijk
    tel: dict[str, dict] = {}
    for r in store.ongelezen_gearchiveerd():
        adres = _adres(r["van"])
        if not adres:
            continue
        t = tel.setdefault(adres, {"adres": adres, "naam": "", "aantal": 0, "nieuwsbrief": False})
        t["aantal"] += 1
        t["nieuwsbrief"] = t["nieuwsbrief"] or bool(r["nieuwsbrief"])
        if not t["naam"]:
            from email.utils import parseaddr
            t["naam"] = parseaddr(r["van"] or "")[0]
    uit = []
    for t in sorted(tel.values(), key=lambda t: -t["aantal"]):
        if t["aantal"] < DREMPEL or store.auto_afzender(t["adres"]) is not None:
            continue
        if not (t["nieuwsbrief"] or store.nieuwsbrief_van(t["adres"])):
            continue   # dan zou attaché hun mail toch nooit archiveren
        if is_belangrijk(cfg, store, t["adres"]):
            continue
        uit.append({"adres": t["adres"], "naam": t["naam"] or t["adres"], "aantal": t["aantal"]})
        if len(uit) >= maximum:
            break
    return uit


def overzicht(cfg: Config, store: Store, dagen: int = 14) -> dict:
    """Voor de app: wat attaché zelf deed (vandaag en eerder), de voorstellen, de lijst afzenders en de schakelaars."""
    sinds = (datetime.now().astimezone() - timedelta(days=dagen)).replace(hour=0, minute=0, second=0, microsecond=0)
    vandaag = begin_vandaag()
    acties = []
    for a in store.auto_acties(sinds.isoformat(timespec="seconds")):
        acties.append({"id": a["id"], "tijd": a["tijd"], "vandaag": a["tijd"] >= vandaag, "soort": a["soort"],
                       "item_id": a["item_id"], "adres": a["adres"], "onderwerp": a["onderwerp"] or "",
                       "van": a["van"] or a["adres"] or "", "ongedaan": bool(a["ongedaan"]),
                       "kan_ongedaan": not a["ongedaan"] and a["status"] == "gearchiveerd",
                       "afzender_aan": (store.auto_afzender(a["adres"] or "") or {"stand": ""})["stand"] == "aan"})
    n_vandaag = store.auto_acties_sinds(vandaag)
    return {"aan": aan(cfg), "nieuwsbrieven": bool(getattr(cfg, "nieuwsbrieven_archiveren", False)),
            "daglimiet": DAGLIMIET, "vandaag": sum(1 for a in acties if a["vandaag"] and not a["ongedaan"]),
            "limiet_bereikt": n_vandaag >= DAGLIMIET, "acties": acties, "voorstellen": voorstellen(cfg, store),
            "afzenders": [{"adres": r["adres"], "door": r["door"], "sinds": r["tijd"]} for r in store.auto_afzenders("aan")]}
