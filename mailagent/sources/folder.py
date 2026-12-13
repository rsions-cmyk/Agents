"""Bron die .eml-bestanden uit een map leest. Bedoeld om te testen zonder echte mailbox."""

from __future__ import annotations

import email
import email.policy
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from ..models import Email


class MapBron:
    def __init__(self, naam: str, pad: Path, data_dir: Path):
        self.naam = naam
        self.pad = Path(pad)
        self.uit = Path(data_dir) / "concepten"
        self.vlaggen: dict[str, int] = {}   # bron_id -> kleur; alleen voor tests
        self.gelezen: set[str] = set()      # mail waarop je antwoordde; alleen voor tests
        self.beantwoorde: set[str] = set()  # mail die 'Mail' als beantwoord markeerde; alleen voor tests

    def haal_op(self, sinds, maximum: int, overslaan=None, tot=None) -> list[Email]:
        mails = []
        rijen = []   # (id, datum, Message-ID) van alles in de 'inbox', zoals Apple Mail
        for f in sorted(self.pad.glob("*.eml")):
            msg = email.message_from_bytes(f.read_bytes(), policy=email.policy.default)
            try:
                datum = parsedate_to_datetime(msg["Date"])
            except (TypeError, ValueError):
                datum = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            if sinds and datum <= sinds:
                continue
            if tot and datum >= tot:
                continue
            rijen.append((f.name, datum, str(msg["Message-ID"] or "")))
            if overslaan and overslaan(f.name, str(msg["Message-ID"] or "")):
                continue
            deel = msg.get_body(preferencelist=("plain", "html"))
            tekst = deel.get_content() if deel else ""
            if deel is not None and deel.get_content_type() == "text/html":
                tekst = re.sub(r"<[^>]+>", " ", tekst)
            extra = {"bulk": bool(msg["List-Unsubscribe"]) or str(msg["Precedence"] or "").lower() in ("bulk", "list"),
                     "verwijzingen": f"{msg['In-Reply-To'] or ''} {msg['References'] or ''}".strip()}
            u = self.lees_uitnodiging(f.name, None)
            if u:
                extra["uitnodiging"] = u
            mails.append(Email(bron=self.naam, bron_id=f.name, van=str(msg["From"] or ""),
                               aan=str(msg["To"] or ""), onderwerp=str(msg["Subject"] or ""),
                               datum=datum, tekst=tekst.strip(), thread_id=msg["Message-ID"], extra=extra))
        mails.sort(key=lambda m: m.datum)
        if tot is None:
            self.laatste_rijen = rijen
        self.laatste_totaal = len(mails)
        return mails[:maximum]

    def maak_concept(self, bron_id: str, tekst: str, onderwerp: str, aan: str, message_id: str | None = None,
                     verzenden: bool = False) -> str:
        self.uit.mkdir(parents=True, exist_ok=True)
        self.gelezen.add(bron_id)
        if verzenden:
            self.beantwoorde.add(bron_id)
        msg = email.message.EmailMessage()
        msg["To"] = aan
        msg["Subject"] = onderwerp if onderwerp.lower().startswith("re:") else f"Re: {onderwerp}"
        msg.set_content(tekst)
        map_ = self.uit.parent / "verzonden" if verzenden else self.uit
        map_.mkdir(parents=True, exist_ok=True)
        doel = map_ / f"{'verzonden' if verzenden else 'concept'}-{Path(bron_id).stem}.eml"
        doel.write_bytes(bytes(msg))
        self.laatste_uitkomst = "verzonden" if verzenden else "geplakt"
        return "verzonden" if verzenden else f"saved as {doel}"

    def recente(self, seconden: int) -> list[tuple[str, str, str]]:
        """Voor tests: alle .eml-bestanden gelden als net binnengekomen."""
        uit = []
        for f in sorted(self.pad.glob("*.eml")):
            msg = email.message_from_bytes(f.read_bytes(), policy=email.policy.default)
            uit.append((f.name, str(msg["From"] or ""), str(msg["Subject"] or "")))
        return uit

    def verzonden_sinds(self, sinds) -> list[dict]:
        """Voor tests: .eml-bestanden in de submap _verzonden gelden als door jou verstuurde mail."""
        uit = []
        for f in sorted((self.pad / "_verzonden").glob("*.eml")):
            msg = email.message_from_bytes(f.read_bytes(), policy=email.policy.default)
            datum = parsedate_to_datetime(msg["Date"])
            if sinds and datum <= sinds:
                continue
            deel = msg.get_body(preferencelist=("plain",))
            uit.append({"message_id": str(msg["Message-ID"] or f.name), "aan": f"{msg['To'] or ''}, {msg['Cc'] or ''}".lower(),
                        "onderwerp": str(msg["Subject"] or ""), "datum": datum,
                        "in_reply_to": str(msg["In-Reply-To"] or ""), "references": str(msg["References"] or ""),
                        "tekst": deel.get_content().strip() if deel else ""})
        return uit

    def verplaats(self, bron_ids: list[str], doel: str, message_ids=None, gelezen: bool = True) -> dict[str, str | None]:
        doelmap = self.pad / (f"_map_{doel[4:].replace('/', '_')}" if doel.startswith("map:") else f"_{doel}")
        doelmap.mkdir(exist_ok=True)
        resultaat: dict[str, str | None] = {}
        for i in bron_ids:
            bron = self.pad / i
            if bron.exists():
                bron.rename(doelmap / i)
                resultaat[i] = None
            else:
                resultaat[i] = "WEG"              # zoals Apple Mail: niet meer in de inbox
        return resultaat

    def markeer_gelezen(self, mails: list[tuple[str, str | None]]) -> None:
        self.gelezen.update(bid for bid, _ in mails)

    def beantwoord(self, mails: list[tuple[str, str | None]]) -> dict[str, tuple[str, str | None]]:
        return {bid: ("weg" if not (self.pad / bid).exists() else "ja" if bid in self.beantwoorde else "nee", bid)
                for bid, _ in mails}

    def markeer(self, bron_id: str, message_id: str | None, aan: bool, kleur: int = 4) -> None:
        if aan:
            self.vlaggen[bron_id] = kleur
        else:
            self.vlaggen.pop(bron_id, None)

    def mappenlijst(self) -> list[str]:
        return ["Projecten/ENTER÷IFITT", "ISTTE", "Reviews & tijdschriften", "BUas intern"] + getattr(self, "nieuwe_mappen", [])

    def nieuw_pad(self, naam: str) -> str:
        return naam.strip().strip("/")

    def maak_map(self, pad: str) -> None:
        self.nieuwe_mappen = getattr(self, "nieuwe_mappen", []) + [pad]

    def terugzetten(self, message_ids: list[str], van: str) -> dict[str, str]:
        import email as _email
        map_ = self.pad / (f"_map_{van[4:].replace('/', '_')}" if van.startswith("map:") else f"_{van}")
        res = {}
        for f in map_.glob("*.eml") if map_.exists() else []:
            mid = _email.message_from_bytes(f.read_bytes())["Message-ID"]
            if mid in message_ids:
                f.rename(self.pad / f.name)
                res[mid] = f.name
        return {m: res.get(m, "FOUT:not found") for m in message_ids}

    def lijst(self, sinds, tot=None) -> list:
        """(id, datum, Message-ID) van alles in de 'inbox' tussen sinds en tot, oudste eerst (zoals Apple Mail)."""
        rijen = []
        for f in sorted(self.pad.glob("*.eml")):
            msg = email.message_from_bytes(f.read_bytes(), policy=email.policy.default)
            try:
                datum = parsedate_to_datetime(msg["Date"])
            except (TypeError, ValueError):
                datum = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            if (sinds and datum <= sinds) or (tot and datum >= tot):
                continue
            rijen.append((f.name, datum, str(msg["Message-ID"] or "")))
        return sorted(rijen, key=lambda r: r[1])

    def lees_uitnodiging(self, bron_id: str, message_id: str | None) -> dict | None:
        from ..uitnodiging import uit_mime
        try:
            return uit_mime(self.bron(bron_id, message_id).encode("utf-8", errors="replace"))
        except FileNotFoundError:
            return None

    def bron(self, bron_id: str, message_id: str | None) -> str:
        for f in [self.pad / bron_id, *self.pad.glob(f"_*/{bron_id}")]:
            if f.exists():
                return f.read_text(errors="replace")
        raise FileNotFoundError(bron_id)
