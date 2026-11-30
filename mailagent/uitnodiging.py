"""Uitnodigingen voor afspraken: het agendadeel (text/calendar, een .ics) van een mail lezen.

Exchange zet een uitnodiging in een apart deel van het bericht. De tekst van de mail is dan vaak leeg; de tijd,
de plaats en de organisator staan alleen in dat deel. Dit bestand leest dat deel zonder extra pakketten, en
stuurt niets naar Claude."""
from __future__ import annotations

import email
import email.policy
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

# Exchange en Outlook schrijven tijdzones met Windows-namen. De gangbare, naar de namen die Python kent.
WINDOWS_TZ = {
    "w. europe standard time": "Europe/Amsterdam",
    "romance standard time": "Europe/Paris",
    "central europe standard time": "Europe/Budapest",
    "central european standard time": "Europe/Warsaw",
    "gmt standard time": "Europe/London",
    "greenwich standard time": "Atlantic/Reykjavik",
    "utc": "UTC", "coordinated universal time": "UTC",
    "fle standard time": "Europe/Helsinki",
    "gtb standard time": "Europe/Bucharest",
    "e. europe standard time": "Europe/Chisinau",
    "russian standard time": "Europe/Moscow",
    "turkey standard time": "Europe/Istanbul",
    "israel standard time": "Asia/Jerusalem",
    "south africa standard time": "Africa/Johannesburg",
    "arabian standard time": "Asia/Dubai",
    "india standard time": "Asia/Kolkata",
    "china standard time": "Asia/Shanghai",
    "singapore standard time": "Asia/Singapore",
    "tokyo standard time": "Asia/Tokyo",
    "korea standard time": "Asia/Seoul",
    "aus eastern standard time": "Australia/Sydney",
    "new zealand standard time": "Pacific/Auckland",
    "eastern standard time": "America/New_York",
    "central standard time": "America/Chicago",
    "mountain standard time": "America/Denver",
    "pacific standard time": "America/Los_Angeles",
    "atlantic standard time": "America/Halifax",
    "sa pacific standard time": "America/Bogota",
    "e. south america standard time": "America/Sao_Paulo",
    "hawaiian standard time": "Pacific/Honolulu",
    "alaskan standard time": "America/Anchorage",
}
# Soms staat er de naam uit Outlook, zoals "(UTC+01:00) Amsterdam, Berlin, Bern, Rome, Stockholm, Vienna".
STEDEN = {"amsterdam": "Europe/Amsterdam", "brussels": "Europe/Brussels", "paris": "Europe/Paris",
          "berlin": "Europe/Berlin", "london": "Europe/London", "dublin": "Europe/Dublin", "lisbon": "Europe/Lisbon",
          "helsinki": "Europe/Helsinki", "athens": "Europe/Athens", "new york": "America/New_York",
          "eastern time": "America/New_York", "pacific time": "America/Los_Angeles", "tokyo": "Asia/Tokyo",
          "beijing": "Asia/Shanghai", "sydney": "Australia/Sydney"}


def _ontvouw(ics: str) -> list[str]:
    """Regels die met een spatie of tab beginnen, horen bij de regel erboven (RFC 5545)."""
    regels: list[str] = []
    for r in ics.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if r[:1] in (" ", "\t") and regels:
            regels[-1] += r[1:]
        elif r:
            regels.append(r)
    return regels


def _splits(regel: str) -> tuple[str, dict, str]:
    """'DTSTART;TZID="W. Europe Standard Time":20261201T130000' -> ('DTSTART', {'TZID': ...}, '20261201T130000')."""
    kop, waarde, binnen = "", "", False
    for i, c in enumerate(regel):
        if c == '"':
            binnen = not binnen
        elif c == ":" and not binnen:
            kop, waarde = regel[:i], regel[i + 1:]
            break
    else:
        return regel.upper(), {}, ""
    delen = re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', kop)
    params = {}
    for p in delen[1:]:
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return delen[0].upper(), params, waarde


def _tekst(v: str) -> str:
    return (v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";")
             .replace("\\\\", "\\")).strip()


def _offset(s: str) -> Optional[timezone]:
    m = re.fullmatch(r"([+-])(\d{2})(\d{2})", (s or "").strip())
    if not m:
        return None
    t = timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
    return timezone(t if m.group(1) == "+" else -t)


def zone(tzid: str, vtimezones: dict) -> tuple[object, bool]:
    """(tijdzone, onzeker). Onzeker betekent dat de app de naam niet kende en een vaste afwijking gebruikt."""
    naam = (tzid or "").strip().strip('"')
    if not naam:
        return None, False
    try:
        return ZoneInfo(naam), False
    except Exception:
        pass
    klein = naam.lower()
    if klein in WINDOWS_TZ:
        return ZoneInfo(WINDOWS_TZ[klein]), False
    for stad, iana in STEDEN.items():
        if stad in klein:
            return ZoneInfo(iana), False
    vt = vtimezones.get(naam) or {}
    std, zomer = _offset(vt.get("standaard", "")), _offset(vt.get("zomer", ""))
    if std == timezone(timedelta(hours=1)) and zomer == timezone(timedelta(hours=2)):
        return ZoneInfo("Europe/Amsterdam"), False      # Midden-Europese tijd met de Europese zomertijd
    if std is not None:
        return std, True
    return None, True


def _tijd(waarde: str, params: dict, vtimezones: dict) -> tuple[Optional[datetime | date], bool, bool]:
    """(moment, hele dag, tijdzone onzeker)."""
    w = waarde.strip()
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", w):
        try:
            return datetime.strptime(w[:8], "%Y%m%d").date(), True, False
        except ValueError:
            return None, False, False
    m = re.fullmatch(r"(\d{8})T(\d{6})(Z?)", w)
    if not m:
        return None, False, False
    t = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    if m.group(3):
        return t.replace(tzinfo=timezone.utc), False, False
    tz, onzeker = zone(params.get("TZID", ""), vtimezones)
    if tz is None:          # 'zwevende' tijd: geldt in de tijdzone van wie hem leest
        return t.astimezone(), False, onzeker
    return t.replace(tzinfo=tz), False, onzeker


def _persoon(waarde: str, params: dict) -> dict:
    adres = re.sub(r"^mailto:", "", waarde.strip(), flags=re.IGNORECASE)
    return {"naam": params.get("CN", "").strip(), "adres": adres}


def lees_ics(ics: str) -> Optional[dict]:
    """De afspraak uit een iCalendar-tekst, of None als er geen afspraak in staat."""
    methode, vtimezones = "", {}
    events: list[list[tuple[str, dict, str]]] = []
    huidig: Optional[list] = None
    tz_naam, tz_deel = None, None
    for regel in _ontvouw(ics):
        naam, params, waarde = _splits(regel)
        if naam == "METHOD" and huidig is None:
            methode = waarde.strip().upper()
        elif naam == "BEGIN" and waarde.upper() == "VTIMEZONE":
            tz_naam = ""
        elif naam == "END" and waarde.upper() == "VTIMEZONE":
            tz_naam = None
        elif tz_naam is not None:
            if naam == "TZID":
                tz_naam = waarde.strip()
                vtimezones.setdefault(tz_naam, {})
            elif naam == "BEGIN":
                tz_deel = {"STANDARD": "standaard", "DAYLIGHT": "zomer"}.get(waarde.upper())
            elif naam == "TZOFFSETTO" and tz_deel and tz_naam:
                vtimezones.setdefault(tz_naam, {})[tz_deel] = waarde.strip()
        elif naam == "BEGIN" and waarde.upper() == "VEVENT":
            huidig = []
        elif naam == "END" and waarde.upper() == "VEVENT" and huidig is not None:
            events.append(huidig)
            huidig = None
        elif huidig is not None:
            huidig.append((naam, params, waarde))
    if not events:
        return None
    # bij een herhaalde afspraak met uitzonderingen: de afspraak zelf, niet een losse uitzondering
    ev = next((e for e in events if not any(n == "RECURRENCE-ID" for n, _, _ in e)), events[0])
    velden = {}
    for naam, params, waarde in ev:
        velden.setdefault(naam, (params, waarde))
    start = eind = None
    heledag = onzeker = False
    if "DTSTART" in velden:
        start, heledag, onzeker = _tijd(velden["DTSTART"][1], velden["DTSTART"][0], vtimezones)
    if "DTEND" in velden:
        eind, _, o2 = _tijd(velden["DTEND"][1], velden["DTEND"][0], vtimezones)
        onzeker = onzeker or o2
    elif start is not None and "DURATION" in velden:
        m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", velden["DURATION"][1].strip())
        if m:
            eind = start + timedelta(days=int(m.group(1) or 0), hours=int(m.group(2) or 0), minutes=int(m.group(3) or 0))
    if start is None:
        return None
    if eind is None:
        eind = start + (timedelta(days=1) if heledag else timedelta(hours=1))
    status = velden.get("STATUS", ({}, ""))[1].strip().upper()
    try:
        volgnummer = int(velden.get("SEQUENCE", ({}, "0"))[1].strip() or 0)
    except ValueError:
        volgnummer = 0
    antwoord = None
    if methode == "REPLY":
        for naam, params, waarde in ev:
            if naam == "ATTENDEE":
                antwoord = {**_persoon(waarde, params), "status": params.get("PARTSTAT", "").upper()}
                break
    tzid = velden.get("DTSTART", ({}, ""))[0].get("TZID", "")
    return {
        "methode": methode or "PUBLISH",
        "uid": velden.get("UID", ({}, ""))[1].strip(),
        "volgnummer": volgnummer,
        "status": status,
        "titel": _tekst(velden.get("SUMMARY", ({}, ""))[1]),
        "plaats": _tekst(velden.get("LOCATION", ({}, ""))[1]),
        "organisator": _persoon(*reversed(velden["ORGANIZER"])) if "ORGANIZER" in velden else None,
        "start": start.isoformat(),
        "eind": eind.isoformat(),
        "heledag": heledag,
        "herhaalt": "RRULE" in velden,
        "tijdzone": tzid,
        "tijdzone_onzeker": onzeker,
        "antwoord": antwoord,
    }


WIJZIGING_IN_ONDERWERP = re.compile(r"^\s*(updated|bijgewerkt|gewijzigd|changed)\s*(invitation\s*)?:", re.IGNORECASE)


def soort_van(u: dict, onderwerp: str = "") -> str:
    """nieuw | gewijzigd | afgezegd | antwoord | tegenvoorstel | bestand (een .ics om toe te voegen)."""
    m = u.get("methode", "")
    if m == "CANCEL" or u.get("status") == "CANCELLED":
        return "afgezegd"
    if m == "REPLY":
        return "antwoord"
    if m == "COUNTER":
        return "tegenvoorstel"
    if m == "REQUEST":
        return "gewijzigd" if u.get("volgnummer", 0) > 0 or WIJZIGING_IN_ONDERWERP.match(onderwerp or "") else "nieuw"
    return "bestand"


def uit_mime(bron: str | bytes) -> Optional[dict]:
    """De afspraak uit een volledige mail (MIME-bron), of None als de mail geen uitnodiging is."""
    try:
        msg = (email.message_from_bytes(bron, policy=email.policy.default) if isinstance(bron, bytes)
               else email.message_from_string(bron, policy=email.policy.default))
    except Exception:
        return None
    for deel in msg.walk():
        soort = deel.get_content_type()
        naam = (deel.get_filename() or "").lower()
        if soort not in ("text/calendar", "application/ics") and not naam.endswith(".ics"):
            continue
        try:
            inhoud = deel.get_payload(decode=True) or b""
            tekst = inhoud.decode(deel.get_content_charset() or "utf-8", errors="replace")
        except Exception:
            continue
        u = lees_ics(tekst)
        if u is not None:
            if not u["methode"] or u["methode"] == "PUBLISH":
                u["methode"] = (deel.get_param("method") or u["methode"] or "PUBLISH").upper()
            return u
    return None
