"""Rank listings for one student profile and explain each one.

reply    how likely the landlord replies to this particular student (quality model). Shown as
         a level (likely or unlikely), never as a number: the weights behind it are
         assumptions, and a percentage would look more exact than it is. This is the headline
         and the default sort order.
risk %   shown separately; it never removes a listing, the UI warns instead.

There is no "match" score: budget, type and the other preferences are filters, and how a
listing compares with them is reported as plain notes, not as a number.
"""

import re
from datetime import datetime

from . import llm
from .dates import fits_period
from .geo import commute_minutes, distance_km, neighbourhood, resolve_destination
from .kinds import APARTMENT, HOUSE, ROOM, STUDIO, classify
from .ml.features import is_shared
from .ml.models import QualityModel
from .rules import REPLY
from .scraper.sources import SOURCES
from .text import FLAG_LABELS, detect_language
from .wishes import assess as assess_wishes, with_rule

SOURCE_NAMES = {source.key: source.name for source in SOURCES}

BUDGET_TOLERANCE = 1.15  # show listings up to 15 % over budget, with a warning
# The landlord's description is shown on the listing page only for these sources. studentlodge's text is
# Flatty's own summary of their table, and a pasted text or page is what the student already has.
DESCRIPTION_SOURCES = ("flatfox", "unibe")
DESCRIPTION_MAX = 6000  # characters; the longest Flatfox descriptions are about this long


# Onboarding / filter choices → kinds from app/kinds.py (plus a room-count condition for flats).
TYPE_CHOICES = {
    "Shared apartment": lambda kind, rooms: kind == ROOM,
    "Studio": lambda kind, rooms: kind == STUDIO,
    "Proper flat": lambda kind, rooms: kind in (APARTMENT, HOUSE),
    "2-person flat": lambda kind, rooms: kind in (APARTMENT, HOUSE) and (rooms is None or 2 <= rooms <= 3.5),
    "3-person flat": lambda kind, rooms: kind in (APARTMENT, HOUSE) and (rooms is None or rooms >= 3.5),
}


def matches_type(listing: dict, wanted: list[str]) -> bool:
    kind, rooms = classify(listing), listing.get("rooms")
    return not wanted or any(TYPE_CHOICES[item](kind, rooms) for item in wanted if item in TYPE_CHOICES)


def in_wanted_area(area: str, city: str, wanted: list[str]) -> bool | None:
    """None if the student didn't choose an area."""
    if not wanted or "Anywhere" in wanted:
        return None
    return any(item.lower() in {area.lower(), (city or "").lower()} for item in wanted)


# What each reply-likelihood feature means for the student: (icon, title, detail), from
# rules.toml [reply.factors]. Whether it helps or hurts comes from the sign of its weight.
REPLY_FACTORS = {name: (rule["icon"], rule["title"], rule["detail"]) for name, rule in REPLY["factors"].items()}

# Reply likelihood shown to the student: "likely" from this probability on (rules.toml).
LIKELY_FROM = REPLY["likely_from"]


def reply_level(probability: float) -> tuple[str, str]:
    return ("likely", "Likely") if probability >= LIKELY_FROM else ("unlikely", "Unlikely")


def shares(weights: list[float]) -> list[int]:
    """Each weight's share of the total absolute weight, in whole percent that add up to 100."""
    total = sum(abs(w) for w in weights)
    if not total:
        return [0] * len(weights)
    exact = [100 * abs(w) / total for w in weights]
    result = [int(x) for x in exact]
    # Largest remainder: hand out the missing points to the largest fractions.
    for i in sorted(range(len(exact)), key=lambda i: result[i] - exact[i])[:100 - sum(result)]:
        result[i] += 1
    return result


def reply_reasons(features: dict[str, float], weights: dict[str, float], language: str,
                  overrides: dict[str, tuple[str, str]] | None = None) -> list[dict]:
    """The facts behind the reply likelihood, strongest first.

    `share` is how much each fact counts towards the score, as a percentage of all facts that
    apply (they add up to 100); `tone` says whether it raises ("yes") or lowers ("warn") it.
    A fact counts with its weight times its value (a preferred wish counts 0.6, a required one 1).
    """
    contribution = {name: weights.get(name, 0) * value for name, value in features.items()}
    active = [name for name in sorted(features, key=lambda name: -abs(contribution[name])) if contribution[name]]
    reasons = []
    for name, share in zip(active, shares([contribution[name] for name in active])):
        icon, title, detail = REPLY_FACTORS[name]
        if name == "language_barrier":
            title = f"Listing written in {language}"
        if overrides and name in overrides:
            title, detail = overrides[name]
        reasons.append({
            "tone": "yes" if contribution[name] > 0 else "warn", "icon": icon, "title": title, "detail": detail,
            "share": share,
        })
    return reasons


def card(listing: dict, profile: dict, market: dict, quality_model: QualityModel, enforce_budget: bool = True) -> dict | None:
    budget = float(profile.get("budget") or 1800)
    price = listing.get("price") or 0
    if enforce_budget and price > budget * BUDGET_TOLERANCE:
        return None

    area = neighbourhood(listing.get("city"), listing.get("lat"), listing.get("lng"))
    destination_name, destination, exact = resolve_destination(profile.get("destination"))
    minutes = commute_minutes((listing["lat"], listing["lng"]), destination) if listing.get("lat") else None
    type_ok = matches_type(listing, profile.get("apartmentTypes") or [])
    language = detect_language(f"{listing.get('title')} {listing.get('description')}")

    quality, quality_features = quality_model.predict(listing, profile, market)
    level, level_label = reply_level(quality)
    risk = round(100 * (listing.get("risk_score") or 0))

    # Why the reply likelihood is what it is.
    # Stored AI wishes, plus a plain "Ich suche eine Mitbewohnerin" the AI missed (wishes.rule_gender).
    listing_wishes = with_rule(listing, listing.get("wishes"))
    wishes = assess_wishes(listing_wishes, profile)
    # Who the listing is for, if it says (a woman, a man): shown in the listing facts and used by the
    # "women-only homes" filter.
    gender_wish = next((w for w in listing_wishes or [] if w.get("topic") == "gender" and w.get("gender") in ("female", "male")), None)
    reasons = reply_reasons(quality_features, quality_model.weights(), language, wishes["overrides"])

    # How the listing compares with what the student asked for. Not part of any score.
    notes = []
    if price <= budget:
        notes.append({"tone": "yes", "icon": "check", "title": "Within your budget", "detail": f"CHF {budget - price:,.0f} below your maximum".replace(",", "’")})
    else:
        notes.append({"tone": "warn", "icon": "check", "title": "Slightly over budget", "detail": f"CHF {price - budget:,.0f} above your maximum".replace(",", "’")})
    if minutes is not None:
        place = destination_name if exact else f"{destination_name} (we couldn't place “{profile.get('destination')}”)"
        notes.append({
            "tone": "yes" if minutes <= 20 else "warn", "icon": "train",
            "title": "Easy commute" if minutes <= 20 else "Longer commute",
            "detail": f"About {minutes} min to {place} by public transport (estimate)",
        })
    wanted_areas = [a for a in profile.get("areas") or [] if a]
    in_area = in_wanted_area(area, listing.get("city"), wanted_areas)
    if in_area is not None:
        notes.append({
            "tone": "yes" if in_area else "warn", "icon": "map",
            "title": "In an area you chose" if in_area else "Outside the areas you chose",
            "detail": f"{area}; you chose {', '.join(wanted_areas)}",
        })
    if not type_ok:
        chosen = ", ".join(TYPE_NAMES.get(t, t).lower() for t in profile.get("apartmentTypes") or [])
        notes.append({"tone": "warn", "icon": "home", "title": "Different type than you chose", "detail": f"This is a {KIND_NAMES[classify(listing)].lower()}; you chose {chosen}"})
    if classify(listing) == ROOM and re.search(r"studio", listing.get("title") or "", re.IGNORECASE):
        notes.append({"tone": "warn", "icon": "home", "title": "Called a studio, but the kitchen is shared", "detail": "Flatty counts it as a room: a studio has its own kitchen and bathroom"})
    if listing.get("surface") and price and not is_shared(listing):
        typical = price / market["per_sqm"]  # m² that this rent usually buys in Bern
        if listing["surface"] < typical * 0.9:
            notes.append({"tone": "warn", "icon": "home", "title": "Smaller than average", "detail": f"{typical - listing['surface']:.0f} m² below similar listings for this price"})

    tags = [f"{minutes} min to {destination_name.split(' (')[0]}"] if minutes is not None else []
    tags += [label for flag, label in (("is_furnished", "Furnished"), ("is_temporary", "Temporary")) if listing.get(flag)]
    tags.append("Private landlord" if listing.get("is_private") else (listing.get("agency") or "Agency"))

    original_title = listing.get("title") or _type_label(listing)
    # Stored LLM translation if there is one, otherwise the instant glossary translation.
    # Never call the LLM here: this runs for every listing on every search.
    title_en = listing.get("title_en") or llm.quick_title(original_title)

    features = list(listing.get("attributes") or [])
    if listing.get("is_furnished"):
        features.insert(0, "Furnished")

    return {
        "id": listing["id"],
        "source": listing["source"],
        "sourceName": SOURCE_NAMES.get(listing["source"], "Pasted listing"),
        "url": listing["url"],
        # The listing text in the landlord's own words (user test T11: the risk score cited a description
        # she couldn't see). Plain text with Flatfox's Markdown; the web app tidies it for display.
        "description": (listing.get("description") or "")[:DESCRIPTION_MAX] if listing["source"] in DESCRIPTION_SOURCES else "",
        # The company that lists it, for "Look up reviews" on the listing page. None for private landlords.
        "agency": None if listing.get("is_private") else listing.get("agency"),
        # Listed by a private person (the tags can't tell: only the first three reach the page).
        "isPrivate": bool(listing.get("is_private")),
        "kind": _type_label(listing),
        "rooms": listing.get("rooms"),
        "surface": listing.get("surface"),
        "rentNet": listing.get("rent_net"),
        "rentCharges": listing.get("rent_charges"),
        "floor": listing.get("floor"),
        "yearBuilt": listing.get("year_built"),
        "availableText": listing.get("available_text"),
        "published": listing.get("published"),
        "isTemporary": bool(listing.get("is_temporary")),
        "features": features,
        "images": listing.get("images") or [],
        "lat": listing.get("lat"),
        "lng": listing.get("lng"),
        "area": area,
        # Flatfox's address: a street address or only postcode and town ("3007 Bern"); none for the other sites.
        "address": _tidy_address(listing.get("address")) if listing["source"] == "flatfox" else None,
        "genderWish": {"gender": gender_wish["gender"], "strength": gender_wish["strength"]} if gender_wish else None,
        "city": listing.get("city"),
        "title": title_en or original_title,
        "originalTitle": original_title,
        "price": price,
        "rent": f"CHF {price:,.0f}".replace(",", "’"),
        "meta": " · ".join(part for part in (_surface_label(listing), _rooms_label(listing)) if part),
        "replyLevel": level,
        "replyLabel": level_label,
        "replyScore": round(quality, 4),  # for ordering only; the app never shows it
        "risk": max(1, min(99, risk)),
        "commuteMinutes": minutes,
        "language": language,
        "movingDate": listing.get("moving_date"),
        "tags": tags[:3],
        "reasons": reasons,  # all of them, so the shares add up to 100
        # Who the landlord is looking for, as read by the local LLM. None = not read yet.
        "wishes": wishes["shown"] if listing.get("wishes") is not None else None,
        "notes": notes[:5],
        **risk_explanation(listing),
        "modelVersion": {"risk": listing.get("model_version"), "quality": quality_model.version},
    }


def risk_explanation(listing: dict) -> dict:
    """What raised and what lowered the risk score, for the result page."""
    details = listing.get("risk_details") or {}
    signals = details.get("signals", [])
    return {
        "riskFlags": [FLAG_LABELS.get(flag, flag) for flag in details.get("text_flags", [])]
        + [s["label"] for s in sorted(signals, key=lambda s: -s["weight"]) if s["weight"] > 0],
        "riskPositives": [s["label"] for s in sorted(signals, key=lambda s: s["weight"]) if s["weight"] < 0],
    }


KIND_LABELS = {ROOM: "Room", STUDIO: "Studio", APARTMENT: "Apartment", HOUSE: "House"}  # the card's `kind` (the app checks these)
# The names shown to the student: the same as the filter and the setup (src/options.ts APARTMENT_TYPES).
KIND_NAMES = {ROOM: "Room", STUDIO: "Studio", APARTMENT: "Flat", HOUSE: "Flat (house)"}
TYPE_NAMES = {"Shared apartment": "Room", "Studio": "Studio", "Proper flat": "Flat", "2-person flat": "Flat for 2", "3-person flat": "Flat for 3"}


def _type_label(listing: dict) -> str:
    return KIND_LABELS[classify(listing)]


def _rooms_label(listing: dict) -> str:
    rooms = listing.get("rooms")
    kind = classify(listing)
    if kind == ROOM:
        return "Room, shared kitchen or flat"
    if kind == STUDIO:
        return "Studio, own kitchen and bathroom"
    return f"{KIND_NAMES[kind]}, {rooms:g} rooms" if rooms else KIND_NAMES[kind]


def _surface_label(listing: dict) -> str:
    # For shared flats Flatfox's m² is sometimes the room and sometimes the whole flat.
    return f"{listing['surface']:.0f} m²" if listing.get("surface") else ""


SORTS = {
    "reply": lambda c: (-c["replyScore"], c["risk"]),
    "price_asc": lambda c: (c["price"], -c["replyScore"]),
    "price_desc": lambda c: (-c["price"], -c["replyScore"]),
    "newest": lambda c: (-(datetime.fromisoformat(c["published"]).timestamp() if c["published"] else 0), -c["replyScore"]),
    "risk": lambda c: (c["risk"], -c["replyScore"]),
    "commute": lambda c: (c["commuteMinutes"] if c["commuteMinutes"] is not None else 999, -c["replyScore"]),
    "size": lambda c: (-(c["surface"] or 0), -c["replyScore"]),
}


def _tidy_address(address: str | None) -> str | None:
    """'Brünnenstrasse, 53, 3018 Bern' -> 'Brünnenstrasse 53, 3018 Bern'."""
    text = " ".join((address or "").split())
    if not text:
        return None
    return re.sub(r"^(.*[^\d\s,])\s*,\s*(\d+\s?[a-zA-Z]?)\s*,\s*(\d{4}\b.*)$", r"\1 \2, \3", text)


def passes(c: dict, filters: dict, ignore_source: bool = False) -> bool:
    """True if the card matches every active filter (all filters are optional)."""
    if not ignore_source and filters.get("sources") and c["source"] not in filters["sources"]:
        return False
    if filters.get("priceMin") and c["price"] < filters["priceMin"]:
        return False
    if filters.get("priceMax") and c["price"] > filters["priceMax"]:
        return False
    if filters.get("roomsMin") and (c["rooms"] or 0) < filters["roomsMin"]:
        return False
    if filters.get("surfaceMin") and (c["surface"] or 0) < filters["surfaceMin"]:
        return False
    if filters.get("types") and not any(TYPE_CHOICES[t](c["kind"], c["rooms"]) for t in filters["types"] if t in TYPE_CHOICES):
        return False
    if filters.get("features") and not set(filters["features"]) <= set(c["features"]):
        return False
    if filters.get("maxRisk") is not None and c["risk"] > filters["maxRisk"]:
        return False
    if filters.get("rental") == "permanent" and c["isTemporary"] or filters.get("rental") == "temporary" and not c["isTemporary"]:
        return False
    if filters.get("withPhotos") and not c["images"]:
        return False
    # Homes that ask for a woman (the AI's wishes or the "Ich suche eine Mitbewohnerin" rule).
    if filters.get("womenOnly") and not (c.get("genderWish") and c["genderWish"]["gender"] == "female"):
        return False
    # The period the student needs the home for: availableBy = from, neededUntil = until.
    needed_from, needed_until = filters.get("availableBy"), filters.get("neededUntil")
    if (needed_from or needed_until) and not fits_period(c["movingDate"], c["availableText"], needed_from, needed_until):
        return False
    if filters.get("areaLat") is not None and filters.get("areaLng") is not None:
        if c["lat"] is None or c["lng"] is None:
            return False  # location unknown, so it can't be shown as inside the area
        if distance_km((c["lat"], c["lng"]), (filters["areaLat"], filters["areaLng"])) > filters.get("radiusKm", 2.0):
            return False
    return True


def search(listings: list[dict], profile: dict, market: dict, filters: dict, sort: str, offset: int, limit: int) -> dict:
    model = QualityModel()
    # Without an explicit maximum price, hide listings far over the student's budget.
    enforce_budget = not filters.get("priceMax")
    cards = [c for c in (card(listing, profile, market, model, enforce_budget) for listing in listings) if c]
    source_counts: dict[str, int] = {}
    for c in cards:
        if passes(c, filters, ignore_source=True):
            source_counts[c["source"]] = source_counts.get(c["source"], 0) + 1
    selected = sorted((c for c in cards if passes(c, filters)), key=SORTS.get(sort, SORTS["reply"]))
    return {"total": len(selected), "listings": selected[offset:offset + limit], "sourceCounts": source_counts}


def rank(listings: list[dict], profile: dict, market: dict) -> list[dict]:
    return search(listings, profile, market, {}, "reply", 0, len(listings))["listings"]
