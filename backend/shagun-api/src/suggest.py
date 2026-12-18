"""Reverse Shagun calculator: what to give back to a relative.

    suggestion = last gift they gave us x (CPI now / CPI in that gift's year),
                 rounded UP to a "shagun" amount ending in 1 (501, 1001, 1501, 2001 ...)

CPI values come from cpi.csv (year,cpi). The current file is a PLACEHOLDER until
Lakshmi Nandakumar's real CSV is dropped in; nothing else needs to change.
"""

import csv
import math
import os
from datetime import date

CPI_FILE = os.path.join(os.path.dirname(__file__), "cpi.csv")
_cpi = None


def load_cpi(path=CPI_FILE):
    """Read cpi.csv into {year: cpi}. Skips # comments, the header and bad lines."""
    table = {}
    with open(path, encoding="utf-8-sig") as fh:
        for row in csv.reader(line for line in fh if line.strip() and not line.lstrip().startswith("#")):
            try:
                table[int(float(row[0]))] = float(row[1])
            except (ValueError, IndexError):
                continue  # header or a bad line
    if not table:
        raise ValueError(f"no CPI values found in {path}")
    return table


def cpi_for(year):
    """CPI for a year; years outside the table use the nearest year we have."""
    global _cpi
    if _cpi is None:
        _cpi = load_cpi()
    year = max(min(year, max(_cpi)), min(_cpi))
    if year not in _cpi:  # gap in the table: use the closest earlier year
        year = max(y for y in _cpi if y <= year)
    return year, _cpi[year]


def round_up_shagun(value):
    """Round UP to an amount ending in 1.

    Below 1,000 in steps of 100 (101, 201 ... 501), up to 10,000 in steps of 500
    (1001, 1501, 2001 ...), above that in steps of 1,000 (10001, 11001 ...).
    """
    value = max(1, math.ceil(value))
    step = 100 if value <= 1001 else 500 if value <= 10001 else 1000
    return math.ceil((value - 1) / step) * step + 1


def gift_year(gift):
    for field in ("date", "createdAt"):
        text = str(gift.get(field) or "")
        if len(text) >= 4 and text[:4].isdigit():
            return int(text[:4])
    return date.today().year


def suggest(gifts, today=None):
    """Suggest a return gift from a person's gift history.

    Uses the latest gift they GAVE US ("received"). If we never received one, uses the latest
    gift WE gave them instead, so there is still a sensible number. Returns None if no history.
    """
    today = today or date.today()
    received = [g for g in gifts if g.get("direction", "received") == "received" and g.get("amount")]
    given = [g for g in gifts if g.get("direction") == "given" and g.get("amount")]
    pool, basis = (received, "received") if received else (given, "given")
    if not pool:
        return None
    last = max(pool, key=lambda g: (str(g.get("date") or g.get("createdAt") or ""), str(g.get("giftId", ""))))
    then_year, cpi_then = cpi_for(gift_year(last))
    now_year, cpi_now = cpi_for(today.year)
    adjusted = int(last["amount"]) * cpi_now / cpi_then
    amount = round_up_shagun(adjusted)
    return {
        "amount": amount,
        "basedOn": {"giftId": last.get("giftId"), "amount": int(last["amount"]), "year": gift_year(last),
                    "direction": basis, "occasion": last.get("occasion") or last.get("event")},
        "cpiThen": cpi_then, "cpiNow": cpi_now, "cpiYears": [then_year, now_year],
        "inflationAdjusted": round(adjusted),
        "explain": (f"They gave {int(last['amount'])} in {gift_year(last)}. Prices have changed by "
                    f"x{cpi_now / cpi_then:.2f} since then (CPI {cpi_then:g} -> {cpi_now:g}), "
                    f"so that is about {round(adjusted)} today; rounded up to {amount}."
                    if basis == "received" else
                    f"No gift from them yet; we gave {int(last['amount'])} in {gift_year(last)}, "
                    f"which is about {round(adjusted)} today; rounded up to {amount}."),
        "placeholderCpi": _is_placeholder(),
    }


def _is_placeholder():
    try:
        with open(CPI_FILE, encoding="utf-8") as fh:
            return "PLACEHOLDER" in fh.readline().upper()
    except OSError:
        return False
