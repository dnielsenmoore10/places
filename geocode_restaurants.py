#!/usr/bin/env python3
"""Extract and geocode restaurant mentions from restaurants_raw.json."""

import json
import re
import time
from pathlib import Path


INPUT_PATH = Path(__file__).with_name("restaurants_raw.json")
OUTPUT_PATH = Path(__file__).with_name("restaurants.json")
REVIEW_PATH = Path(__file__).with_name("needs_review.json")

STREET_ADDRESS = re.compile(
    r"\b\d{1,5}(?:-\d{1,5}|\s+\d+/\d+)?\s+(?:[\w.'’-]+\s+){0,5}"
    r"(?:street|st|avenue|ave|road|rd|drive|dr|boulevard|blvd|"
    r"place|pl|lane|ln|court|ct|parkway|pkwy|broadway)\b",
    re.IGNORECASE,
)
NEIGHBORHOODS = {
    "prospect lefferts gardens": "Prospect Lefferts Gardens, Brooklyn",
    "prospect heights": "Prospect Heights, Brooklyn",
    "upper west side": "Upper West Side, Manhattan",
    "upper east side": "Upper East Side, Manhattan",
    "columbus circle": "Columbus Circle, Manhattan",
    "east village": "East Village, Manhattan",
    "west village": "West Village, Manhattan",
    "greenwich village": "Greenwich Village, Manhattan",
    "lower east side": "Lower East Side, Manhattan",
    "long island city": "Long Island City, Queens",
    "carroll gardens": "Carroll Gardens, Brooklyn",
    "jackson heights": "Jackson Heights, Queens",
    "washington square park": "Washington Square Park, Manhattan",
    "fort greene": "Fort Greene, Brooklyn",
    "park slope": "Park Slope, Brooklyn",
    "red hook": "Red Hook, Brooklyn",
    "sheepshead bay": "Sheepshead Bay, Brooklyn",
    "williamsburg": "Williamsburg, Brooklyn",
    "bushwick": "Bushwick, Brooklyn",
    "gowanus": "Gowanus, Brooklyn",
    "union square": "Union Square, Manhattan",
    "astoria": "Astoria, Queens",
    "flushing": "Flushing, Queens",
    "ridgewood": "Ridgewood, Queens",
    "chinatown": "Chinatown, Manhattan",
    "nolita": "Nolita, Manhattan",
    "tribeca": "Tribeca, Manhattan",
    "brooklyn": "Brooklyn",
    "manhattan": "Manhattan",
    "queens": "Queens",
    "bronx": "Bronx",
}
GENERIC_NAME_WORDS = {
    "bar",
    "cafe",
    "coffee",
    "diner",
    "food",
    "house",
    "nyc",
    "restaurant",
    "the",
}


def clean_caption(caption: str) -> str:
    """Normalize damaged punctuation and whitespace without discarding content."""
    caption = caption.replace("\ufffd", " ")
    for damaged, corrected in (
        ("\u00e2\u0080\u0099", "'"),
        ("\u00e2\u0080\u0098", "'"),
        ("\u00e2\u0080\u009c", '"'),
        ("\u00e2\u0080\u009d", '"'),
        ("\u00e2\u0080\u0094", "-"),
        ("\u00e2\u0080\u0093", "-"),
        ("’", "'"),
        ("‘", "'"),
        ("“", '"'),
        ("”", '"'),
        ("–", "-"),
        ("—", "-"),
    ):
        caption = caption.replace(damaged, corrected)
    caption = re.sub(r"\bNew\s*\n\s*York\b", "New York", caption, flags=re.IGNORECASE)
    caption = re.sub(r"\b(\d{1,3})\s*\n\s*(\d{1,2})(?=\s+[A-Z])", r"\1\2", caption)
    caption = re.sub(r"[\t\f\v ]+", " ", caption)
    caption = re.sub(r" *\n *", "\n", caption)
    caption = re.sub(r"\n{3,}", "\n\n", caption)
    return caption.strip()


def _trim_name(value: str) -> str:
    value = re.sub(r"^(?:address|location)\s*:\s*", "", value.strip(), flags=re.I)
    value = re.sub(r"^[\W_]+|[\W_]+$", "", value)
    return value.strip()


def _location_from_text(text: str) -> str:
    address = STREET_ADDRESS.search(text)
    if address:
        line_end = text.find("\n", address.start())
        location = text[address.start() : line_end if line_end >= 0 else len(text)]
        location = re.split(r"(?<=[.!?])\s+", location, maxsplit=1)[0]
        location = re.split(r"\s+-\s+", location, maxsplit=1)[0]
        location = re.split(r"\)\s+(?:is|was|features|celebrates)\b", location, maxsplit=1)[0]
        location = re.split(r"\s+\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", location)[0]
        return re.sub(r"\s+", " ", location).strip(" ,;.!?")

    lowered = text.casefold()
    for neighborhood in sorted(NEIGHBORHOODS, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(neighborhood)}(?!\w)", lowered):
            return NEIGHBORHOODS[neighborhood]
    return ""


def _name_from_caption(caption: str) -> str:
    name_word = r"[A-Z][\w'’&-]*"
    phrase = rf"{name_word}(?:\s+(?:{name_word}|&|and|of|the)){{0,9}}"
    excluded = {
        "bar",
        "billy",
        "brooklyn",
        "editor",
        "follow",
        "manhattan",
        "new york",
        "new york city",
        "nyc",
        "queens",
        "signage",
        "this",
        "wishing",
    }
    patterns = (
        rf"\b({phrase})\s*\(?@[A-Za-z0-9_.]+\)?",
        rf"\b({phrase})\s*\(📍",
        rf"\b({phrase})\s*📍",
        rf"\b({phrase})\s+(?:is|was|serves|stands|opens|combines|"
        rf"offers|makes|will open|will join|will take over)\b",
        rf"\b({phrase}),\s+(?:a|an)\s+(?:bar|restaurant|cafe|diner|pizzeria)\b",
        rf"\b(?:stopped by|visited|visit|try|check out|go to|been to|"
        rf"outside of|behind|running)\s+(?:the\s+)?({phrase})",
        rf"\b(?:food|meal|dinner|lunch|order|get some)\s+from\s+({phrase})",
        rf"\b({phrase})\s+in\s+(?:Union Square|Park Slope|Brooklyn|Queens|Manhattan)\b",
        rf"\bAddress:\s*[^.\n]+\.\s*({phrase})!",
        rf"\bAT\s+([A-Z][A-Z0-9'’&-]*(?:\s+[A-Z][A-Z0-9'’&-]*){{0,3}})\b",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, caption):
            candidate = _trim_name(match.group(1))
            if candidate.casefold() not in excluded:
                return candidate

    def handle_name(handle: str) -> str:
        handle = handle.casefold().replace("_", "").replace(".", "")
        handle = re.sub(r"(?:nyc|brooklyn|bk|bklyn|ny)$", "", handle)
        if handle == "kingscoimperial":
            return "Kings Co Imperial"
        for suffix in (
            "restaurant", "bakeshop", "patisserie", "pizzeria", "taqueria",
            "steakhouse", "tavern", "bakery", "noodles", "coffee", "pizza",
            "burger", "diner", "grill", "pub", "cafe", "bar", "deli", "bbq",
            "jerk", "inn",
        ):
            if handle.endswith(suffix) and len(handle) > len(suffix):
                prefix = handle[: -len(suffix)]
                if prefix.startswith("redhook"):
                    prefix = "Red Hook " + prefix[len("redhook") :]
                elif prefix.startswith("kingsco"):
                    prefix = "Kings Co " + prefix[len("kingsco") :]
                else:
                    prefix = prefix.title() + " "
                return (prefix + suffix.title()).strip()
        return ""

    handle = re.search(
        r"\b(?:place|spot|restaurant|bar|cafe|visit|try|at|location of)\s+"
        r"@([A-Za-z0-9_.]+)",
        caption,
        re.IGNORECASE,
    )
    if not handle:
        handle = re.search(
            r"\brestaurant\b.{0,70}@([A-Za-z0-9_.]+)", caption, re.IGNORECASE
        )
    if handle:
        return handle_name(handle.group(1)) or handle.group(1).replace(
            "_", " "
        ).replace(".", " ").title()

    mentioned_handle = re.search(r"@([A-Za-z0-9_.]+)", caption)
    if mentioned_handle:
        return handle_name(mentioned_handle.group(1))
    return ""


def extract_place_info(caption: str) -> dict:
    """Return a best-effort venue name and location hint from a caption."""
    caption = clean_caption(caption or "")
    name = ""
    location_hint = ""

    pin = re.search(r"📍", caption)
    has_multiple_handles = len(re.findall(r"@\w[\w.]*", caption)) > 3
    has_place_handle_context = re.search(
        r"\b(?:at|place|spot|restaurant|visit|try)\s+@\w[\w.]*",
        caption,
        re.IGNORECASE,
    )
    if len(re.findall(r"📍", caption)) > 1 or (
        has_multiple_handles and not has_place_handle_context
    ):
        return {"name": "", "location_hint": ""}
    if pin and len(re.findall(r"📍", caption)) == 1:
        block = re.split(r"\n\s*\n", caption[pin.end() :], maxsplit=1)[0]
        block = re.split(r"\n\s*#", block, maxsplit=1)[0].strip()
        address = STREET_ADDRESS.search(block)
        if address:
            name = re.sub(r"\s*\(@[\w.]+\)\s*$", "", block[: address.start()])
            name = _trim_name(name)
            location_hint = _location_from_text(block)
        else:
            first_line = block.splitlines()[0].strip() if block else ""
            parenthetical = re.match(r"(.+?)\s*\(([^()]*)\)\s*$", first_line)
            if parenthetical:
                name = _trim_name(parenthetical.group(1))
                location_hint = _location_from_text(parenthetical.group(2))
            elif "," in first_line:
                possible_name, possible_location = first_line.split(",", 1)
                possible_name = _trim_name(possible_name)
                if not _location_from_text(possible_name):
                    name = possible_name
                    possible_location = possible_location.strip()
                    if not possible_location.startswith("@"):
                        location_hint = (
                            _location_from_text(possible_location) or possible_location
                        )
            elif first_line and not _location_from_text(first_line):
                name = _trim_name(first_line)
            location_hint = location_hint or _location_from_text(block)

    if not name:
        name = _name_from_caption(caption)
    if not location_hint:
        location_hint = _location_from_text(caption)

    return {"name": name, "location_hint": location_hint}


def _is_confident_result(result, name: str, location_hint: str) -> bool:
    address = result.raw.get("address", {})
    if not isinstance(address, dict):
        return False

    state = str(address.get("state", "")).casefold()
    city = str(address.get("city", address.get("town", ""))).casefold()
    boroughs = {
        str(address.get(key, "")).casefold()
        for key in ("borough", "city_district", "county", "suburb")
    }
    boroughs.add(city)
    nyc_boroughs = {
        "brooklyn",
        "manhattan",
        "queens",
        "bronx",
        "staten island",
        "kings county",
        "new york county",
        "queens county",
        "bronx county",
        "richmond county",
    }
    nyc_location = (
        state in {"new york", "ny"}
        and (city == "new york" or bool(boroughs.intersection(nyc_boroughs)))
    )
    if not nyc_location:
        return False

    display = str(result.address).casefold()
    ignored_types = {
        "administrative",
        "borough",
        "city",
        "county",
        "neighbourhood",
        "postcode",
        "state",
        "suburb",
    }
    if str(result.raw.get("type", "")).casefold() in ignored_types:
        return False

    address_match = STREET_ADDRESS.search(location_hint)
    name_tokens = [
        token.casefold()
        for token in re.findall(r"[A-Za-z0-9]+", name)
        if len(token) > 2 and token.casefold() not in GENERIC_NAME_WORDS
    ]
    name_match = bool(
        name_tokens
        and any(re.search(rf"\b{re.escape(token)}\b", display) for token in name_tokens)
    )
    if address_match:
        number = re.match(r"\d+", address_match.group())
        street_words = [
            word.casefold()
            for word in re.findall(r"[A-Za-z]+", address_match.group())
            if word.casefold() not in {"st", "street", "ave", "avenue", "road", "rd"}
        ]
        return bool(
            name_match
            and number
            and number.group() in display
            and any(word in display for word in street_words)
        )
    venue_types = {
        "bar",
        "bakery",
        "biergarten",
        "cafe",
        "deli",
        "fast_food",
        "food_court",
        "ice_cream",
        "nightclub",
        "pub",
        "restaurant",
    }
    if not name_match or str(result.raw.get("type", "")).casefold() not in venue_types:
        return False

    hint = location_hint.casefold()
    for neighborhood in sorted(NEIGHBORHOODS, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(neighborhood)}(?!\w)", hint):
            return neighborhood in display
    return True


def main():
    try:
        from geopy.exc import GeopyError
        from geopy.geocoders import Nominatim
    except ImportError as error:
        raise SystemExit(
            "geopy is required; install it with: python3 -m pip install geopy"
        ) from error

    with INPUT_PATH.open(encoding="utf-8") as source:
        records = json.load(source)

    geolocator = Nominatim(user_agent="saved-restaurant-geocoder", timeout=10)
    cache = {}
    has_requested = False

    def lookup(query):
        nonlocal has_requested
        if query in cache:
            return cache[query]
        if has_requested:
            time.sleep(1.1)
        has_requested = True
        result = geolocator.geocode(query, exactly_one=True, addressdetails=True)
        cache[query] = result
        return result

    restaurants = []
    needs_review = []
    for record in records:
        original_caption = record.get("caption", "")
        caption = clean_caption(original_caption)
        place = extract_place_info(caption)
        name = place["name"]
        location_hint = place["location_hint"]

        if not name:
            needs_review.append(
                {
                    "url": record.get("url", ""),
                    "caption": original_caption,
                    "reason": "Could not confidently extract a place name.",
                }
            )
            continue

        queries = [f"{name}, {location_hint}, New York, NY"] if location_hint else []
        queries.append(f"{name}, New York, NY")
        result = None
        reason = "No confident New York City geocoding result."
        for query in dict.fromkeys(queries):
            try:
                candidate = lookup(query)
            except GeopyError as error:
                reason = f"Geocoding failed: {error}"
                continue
            if candidate and _is_confident_result(candidate, name, location_hint):
                result = candidate
                break

        if result is None:
            needs_review.append(
                {"url": record.get("url", ""), "caption": original_caption, "reason": reason}
            )
            continue

        restaurants.append(
            {
                "name": name,
                "location": result.address,
                "lat": float(result.latitude),
                "lng": float(result.longitude),
                "ig_url": record.get("url", ""),
                "notes": caption,
            }
        )

    with OUTPUT_PATH.open("w", encoding="utf-8") as output:
        json.dump(restaurants, output, ensure_ascii=False, indent=2)
        output.write("\n")
    with REVIEW_PATH.open("w", encoding="utf-8") as output:
        json.dump(needs_review, output, ensure_ascii=False, indent=2)
        output.write("\n")

    print(f"Geocoded: {len(restaurants)}; needs review: {len(needs_review)}.")


if __name__ == "__main__":
    main()
