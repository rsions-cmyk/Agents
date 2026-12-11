"""Wat kan een lokaal model met jouw mail? Deze vergelijking legt mail die Claude al sorteerde en uitwerkte opnieuw
voor aan een model op je Mac (oMLX of Ollama) en zet de antwoorden naast die van Claude en jouw correcties.

Er gaat niets naar Claude: de vergelijking gebruikt wat Claude eerder antwoordde. Ze verandert niets aan je mail,
items of taken. Elke vraag aan het lokale model komt wel in het logboek van modelgebruik (aanleiding 'vergelijking').

Het verslag in data/ bevat onderwerpen en conceptteksten. Het blijft op je Mac; stuur het niet door."""

from __future__ import annotations

import dataclasses
import html
import statistics
import time
from datetime import datetime
from pathlib import Path

from .categorie import adres_van, kies
from .config import Config, anonimiseer, mag_naar_claude, sorteer_met_regels
from .llm import aanleiding, maak_lokaal
from .models import UITWERK_ACTIES, Email, Sortering
from .store import Store, schrijf_ai_gebruik

# items waar Claude niet aan te pas kwam (afzenderregel, nieuwsbrief, nooit naar Claude, mislukt)
NIET_VAN_CLAUDE = ("sender is on your list of senders to skip", "newsletter or advertising", "never sent to Claude",
                   "on the list of senders never sent to Claude", "not sorted")
VELDEN = ("project", "actie", "prioriteit", "categorie", "deadline")
VELD_NAAM = {"project": "project", "actie": "action", "prioriteit": "priority", "categorie": "category",
             "deadline": "deadline"}


def _mail(it) -> Email:
    return Email(bron=it["bron"], bron_id=it["bron_id"], van=it["van"] or "", aan=it["aan"] or "",
                 onderwerp=it["onderwerp"] or "", datum=datetime.fromisoformat(it["datum"]), tekst=it["tekst"] or "",
                 thread_id=it["thread_id"])


def kandidaten(cfg: Config, store: Store, aantal: int) -> list:
    """De laatste mails die Claude zelf sorteerde, met hun tekst."""
    rijen = store.db.execute(
        "SELECT i.id FROM items i JOIN mails m USING(sleutel) WHERE length(coalesce(m.tekst, '')) > 40 "
        "AND i.status != 'fout' AND i.uitnodiging IS NULL ORDER BY i.id DESC LIMIT ?", (max(aantal, 1) * 6,)).fetchall()
    uit = []
    for r in rijen:
        it = store.item(r["id"])
        reden = it["reden"] or ""
        if any(x in reden for x in NIET_VAN_CLAUDE):
            continue
        mail = _mail(it)
        if not mag_naar_claude(cfg, mail) or sorteer_met_regels(cfg, mail)[1] is not None:
            continue
        uit.append(it)
        if len(uit) >= aantal:
            break
    return uit


def _door_jou(store: Store, it) -> set[str]:
    """Velden die je zelf corrigeerde; dan is jouw keuze de maatstaf."""
    uit = set()
    if store.db.execute("SELECT 1 FROM log WHERE item_id=? AND gebeurtenis LIKE 'project gecorrigeerd%'",
                        (it["id"],)).fetchone():
        uit.add("project")
    if it["categorie_door"] == "jij":
        uit.add("categorie")
    return uit


def _belangrijk(cfg: Config, store: Store, van: str) -> bool:
    from .pipeline import is_belangrijk
    return is_belangrijk(cfg, store, van)


def vergelijk_sortering(cfg: Config, store: Store, it, s: Sortering) -> dict:
    """Het lokale antwoord, met dezelfde stappen als de pipeline erna zet (belangrijke afzender, categoriekeuze),
    naast wat er nu bij de mail staat."""
    prioriteit = "hoog" if _belangrijk(cfg, store, it["van"] or "") else s.prioriteit
    cat, _ = kies(cfg, store, adres_van(it["van"] or ""), s.categorie, s.project, it["onderwerp"])
    lokaal = {"project": s.project, "actie": s.actie, "prioriteit": prioriteit, "categorie": cat,
              "deadline": (s.deadline or None)}
    ref = {v: (it[v] or None) for v in VELDEN}
    zelfde = {v: lokaal[v] == ref[v] for v in VELDEN}
    if it["categorie_door"] is None:   # deze mail kreeg nog nooit een categorie: niets om mee te vergelijken
        zelfde["categorie"] = None
    return {"lokaal": lokaal, "ref": ref, "zelfde": zelfde, "samenvatting": s.samenvatting}


def _reden(e: Exception) -> str:
    """De reden van een mislukking, met de soort fout als het geen fout van het model zelf was."""
    from .llm import LLMFout
    tekst = " ".join(str(e).split())[:800]
    return tekst if isinstance(e, LLMFout) else f"{type(e).__name__}: {tekst}"


def _mediaan(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def vergelijk(cfg: Config, store: Store, modellen: list[str] | None = None, aantal: int = 20, concepten: int = 3,
              uit=print, map_: Path | None = None) -> dict:
    """Vergelijk een of meer lokale modellen met Claude. modellen: namen, ['alle'], of leeg voor het gekozen model."""
    from .pipeline import achtergrond_voor_item, stijlvoorbeelden
    basis = maak_lokaal(cfg)
    beschikbaar = basis.modellen()
    if not beschikbaar:
        raise RuntimeError(f"{basis.NAAM} has no language model")
    if modellen == ["alle"]:
        modellen = list(beschikbaar)
    modellen = modellen or [cfg.lokaal_model or beschikbaar[0]]
    items = kandidaten(cfg, store, aantal)
    if not items:
        raise RuntimeError("no email that Claude sorted, with its text, to compare with")
    met_concept = [it for it in items if it["actie"] in UITWERK_ACTIES and (it["concept"] or "").strip()][:max(concepten, 0)]
    uit(f"{len(items)} emails that Claude sorted, {len(met_concept)} of them with a draft. Nothing goes to Claude.")

    resultaten = []
    for model in modellen:
        if model not in beschikbaar:
            uit(f"\n{model}: not on {basis.NAAM}, skipped")
            continue
        uit(f"\n{model}")
        lokaal = maak_lokaal(dataclasses.replace(cfg, lokaal_model=model))
        lokaal.logboek = lambda rij: schrijf_ai_gebruik(store.pad, rij)
        res = {"model": model, "server": basis.NAAM, "mails": [], "concepten": [], "past_niet": None}
        vorige = [None]   # de reden van een mislukking alleen tonen als hij anders is dan de vorige
        def stand(wat: str, fout: str | None, sec: float) -> None:
            uit(f"  {wat}: {'failed' if fout else 'done'} in {sec:.0f} s"
                + (f". Reason: {fout}" if fout and fout != vorige[0] else ""))
            if fout:
                vorige[0] = fout
        for n, it in enumerate(items, 1):
            mail = _mail(it)
            vast, _ = sorteer_met_regels(cfg, mail)
            t0 = time.monotonic()
            try:
                with aanleiding("vergelijking", it["sleutel"]):
                    s = lokaal.sorteer(mail, anonimiseer(cfg, mail.tekst), vast)
                r = vergelijk_sortering(cfg, store, it, s)
                fout = None
            except Exception as e:
                r, fout = None, _reden(e)
            sec = time.monotonic() - t0
            res["mails"].append({"id": it["id"], "onderwerp": it["onderwerp"] or "", "van": it["van"] or "",
                                 "seconden": sec, "fout": fout, "door_jou": sorted(_door_jou(store, it)), **(r or {})})
            stand(f"sorting {n}/{len(items)}", fout, sec)
            if fout and "has no room in memory" in fout:   # dan lukt geen enkele vraag; ook de concepten niet
                res["past_niet"] = fout
                break
        for n, it in enumerate([] if res["past_niet"] else met_concept, 1):
            mail = _mail(it)
            sortering = Sortering(project=it["project"], actie=it["actie"], prioriteit=it["prioriteit"],
                                  deadline=it["deadline"], samenvatting=it["samenvatting"] or "", reden=it["reden"] or "",
                                  categorie=it["categorie"])
            t0 = time.monotonic()
            try:
                extra, _ = achtergrond_voor_item(cfg, store, it)
                with aanleiding("vergelijking", it["sleutel"]):
                    u = lokaal.werk_uit(mail, anonimiseer(cfg, mail.tekst), sortering,
                                        stijlvoorbeelden(cfg, store, mail, it["project"]), achtergrond=extra or None)
                concept, taken, fout = u.concept_antwoord or "", [t.omschrijving for t in u.taken], None
            except Exception as e:
                concept, taken, fout = "", [], _reden(e)
            sec = time.monotonic() - t0
            res["concepten"].append({"id": it["id"], "onderwerp": it["onderwerp"] or "", "van": it["van"] or "",
                                     "tekst": (it["tekst"] or "")[:1500], "claude": it["concept"] or "",
                                     "lokaal": concept, "taken": taken, "seconden": sec, "fout": fout})
            stand(f"draft {n}/{len(met_concept)}", fout, sec)
        res["samenvatting"] = samenvatting(res)
        for regel in regels(res):
            uit("  " + regel)
        resultaten.append(res)

    pad = None
    if resultaten:
        map_ = map_ or cfg.data_dir
        pad = Path(map_) / f"vergelijking-{datetime.now():%Y%m%d-%H%M}.html"
        pad.write_text(verslag_html(resultaten), encoding="utf-8")
    return {"resultaten": resultaten, "pad": pad}


def samenvatting(res: dict) -> dict:
    gelukt = [m for m in res["mails"] if not m["fout"]]
    per_veld = {v: sum(1 for m in gelukt if m["zelfde"][v]) for v in VELDEN}
    per_veld_n = {v: sum(1 for m in gelukt if m["zelfde"][v] is not None) for v in VELDEN}
    gemist = sum(1 for m in gelukt if m["ref"]["actie"] in UITWERK_ACTIES and m["lokaal"]["actie"] not in UITWERK_ACTIES)
    extra = sum(1 for m in gelukt if m["ref"]["actie"] not in UITWERK_ACTIES and m["lokaal"]["actie"] in UITWERK_ACTIES)
    jouw = [(m, v) for m in gelukt for v in m["door_jou"]]
    concepten = [c for c in res["concepten"] if not c["fout"]]
    return {"mails": len(res["mails"]), "mislukt": len(res["mails"]) - len(gelukt), "per_veld": per_veld,
            "per_veld_n": per_veld_n,
            "vergeleken": len(gelukt), "gemist": gemist, "extra": extra,
            "jouw_correcties": len(jouw), "jouw_goed": sum(1 for m, v in jouw if m["zelfde"][v]),
            "sec_sorteren": _mediaan([m["seconden"] for m in gelukt]),
            "concepten": len(concepten), "concepten_mislukt": len(res["concepten"]) - len(concepten),
            "sec_concept": _mediaan([c["seconden"] for c in concepten])}


def _meervoud(n: int, woord: str) -> str:
    return f"{n} {woord}" + ("" if n == 1 else "s")


def regels(res: dict) -> list[str]:
    s = res["samenvatting"]
    if res.get("past_niet"):
        return ["stopped, because the model doesn't fit in memory; the other emails and the drafts were skipped"]
    uit = [f"sorting: {_meervoud(s['mails'], 'email')}, {s['mislukt']} failed"
           + (f", {s['sec_sorteren']:.0f} s per email (median)" if s["sec_sorteren"] is not None else "")]
    if s["vergeleken"]:
        n = s["vergeleken"]
        delen = [f"{VELD_NAAM[v]} {s['per_veld'][v]} of {s['per_veld_n'][v]}" for v in VELDEN if s["per_veld_n"][v]]
        uit.append("same answer as Claude or you: " + ", ".join(delen))
        if s["per_veld_n"]["categorie"] < n:
            uit.append(f"category compared for {s['per_veld_n']['categorie']} of {n}, because the others came in "
                       f"before the categories and never got one")
        uit.append(f"emails that need you (reply, task, meeting or delegate): the model missed {s['gemist']} that Claude "
                   f"flagged, and flagged {s['extra']} that Claude didn't")
        if s["jouw_correcties"]:
            uit.append(f"your own corrections: {s['jouw_correcties']}; the model chose what you chose in {s['jouw_goed']}")
    if res["concepten"]:
        uit.append(f"drafts: {s['concepten']} written, {s['concepten_mislukt']} failed"
                   + (f", {s['sec_concept']:.0f} s each (median)" if s["sec_concept"] is not None else "")
                   + ("; read them side by side in the report" if s["concepten"] else ""))
    return uit


def verslag_html(resultaten: list[dict]) -> str:
    e = lambda x: html.escape(str(x if x is not None else "none"))
    delen = []
    for res in resultaten:
        s = res["samenvatting"]
        rijen = []
        for m in res["mails"]:
            if m["fout"]:
                rijen.append(f"<tr><td>{e(m['onderwerp'])}</td><td colspan='5' class='fout'>{e(m['fout'])}</td>"
                             f"<td class='n'>{m['seconden']:.0f}</td></tr>")
                continue
            cellen = []
            for v in VELDEN:
                jij = " (you)" if v in m["door_jou"] else ""
                if m["zelfde"][v] is None:   # niets om mee te vergelijken
                    cellen.append(f"<td>{e(m['lokaal'][v])}<div class='klein'>not compared</div></td>")
                elif m["zelfde"][v]:
                    cellen.append(f"<td>{e(m['ref'][v])}</td>")
                else:
                    cellen.append(f"<td class='anders'><span class='ref'>{e(m['ref'][v])}{jij}</span>"
                                  f"<span class='lok'>{e(m['lokaal'][v])}</span></td>")
            rijen.append(f"<tr><td>{e(m['onderwerp'])}<div class='klein'>{e(m['samenvatting'])}</div></td>"
                         f"{''.join(cellen)}<td class='n'>{m['seconden']:.0f}</td></tr>")
        concepten = []
        for c in res["concepten"]:
            lokaal = (f"<p class='fout'>{e(c['fout'])}</p>" if c["fout"] else
                      f"<pre>{e(c['lokaal'] or '(no draft)')}</pre>"
                      + (f"<ul>{''.join(f'<li>{e(t)}</li>' for t in c['taken'])}</ul>" if c["taken"] else ""))
            concepten.append(
                f"<section class='concept'><h3>{e(c['onderwerp'])}</h3>"
                f"<details><summary>The email</summary><pre>{e(c['tekst'])}</pre></details>"
                f"<div class='naast'><div><h4>Claude</h4><pre>{e(c['claude'])}</pre></div>"
                f"<div><h4>{e(res['model'])} <span class='klein'>{c['seconden']:.0f} s</span></h4>{lokaal}</div></div></section>")
        if res.get("past_niet"):
            delen.append(f"<h2>{e(res['model'])} <span class='klein'>via {e(res['server'])}</span></h2>"
                         f"<p class='fout'>{e(regels(res)[0])}</p><p>{e(res['past_niet'])}</p>")
            continue
        delen.append(
            f"<h2>{e(res['model'])} <span class='klein'>via {e(res['server'])}</span></h2>"
            f"<ul class='sam'>{''.join(f'<li>{e(r)}</li>' for r in regels(res))}</ul>"
            f"<table><thead><tr><th>Email</th>{''.join(f'<th>{VELD_NAAM[v].capitalize()}</th>' for v in VELDEN)}"
            f"<th class='n'>s</th></tr></thead><tbody>{''.join(rijen)}</tbody></table>"
            + (f"<h2 class='sub'>Drafts</h2>{''.join(concepten)}" if concepten else ""))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Local model comparison</title><style>
:root{{--bg:#fbfaf8;--t1:#1d1d1f;--t2:#6e6e73;--lijn:#e3e1dc;--ref:#b42318;--lok:#067647;--vak:#f3f1ed}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1c1c1e;--t1:#f2f2f7;--t2:#a1a1a6;--lijn:#3a3a3c;--ref:#ff8a80;--lok:#7ee2a8;--vak:#2c2c2e}}}}
body{{background:var(--bg);color:var(--t1);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:0 auto;max-width:1200px;padding:24px 16px}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:18px;margin:32px 0 8px}} h2.sub{{font-size:16px}} h3{{font-size:15px;margin:0 0 8px}} h4{{margin:0 0 6px;font-size:13px}}
.klein{{color:var(--t2);font-size:12px;font-weight:400}} .uitleg{{color:var(--t2);max-width:760px}}
table{{border-collapse:collapse;width:100%}} th,td{{text-align:left;vertical-align:top;padding:6px 8px;border-bottom:1px solid var(--lijn)}}
th{{font-size:12px;color:var(--t2);font-weight:600}} .n{{text-align:right;white-space:nowrap}}
td.anders span{{display:block}} .ref{{color:var(--ref);text-decoration:line-through}} .lok{{color:var(--lok);font-weight:600}}
.fout{{color:var(--ref)}} .sam{{padding-left:18px}}
.concept{{border-top:1px solid var(--lijn);padding:16px 0}} .naast{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
pre{{white-space:pre-wrap;font:inherit;background:var(--vak);padding:10px;border-radius:8px;margin:0}}
@media (max-width:700px){{.naast{{grid-template-columns:1fr}} table{{font-size:12px}}}}
</style></head><body><h1>Local model comparison</h1>
<p class="klein">{datetime.now():%d %B %Y, %H:%M}</p>
<p class="uitleg">Email that Claude sorted earlier, put again to a model on this Mac. Where the answers differ, Claude's
(or yours, where you corrected it) is struck through and the local model's is in green. The line under each
subject is the local model's summary. Nothing went to Claude.
This file holds subjects and draft text, so it stays on this Mac.</p>
{''.join(delen)}</body></html>"""
