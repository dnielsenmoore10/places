#!/usr/bin/env python3
"""Extract saved items from the Restaurants collection."""

import json
from pathlib import Path


INPUT_PATH = Path(__file__).with_name("saved_collections.json")
OUTPUT_PATH = Path(__file__).with_name("restaurants_raw.json")


def repair_text(value):
    """Undo UTF-8 bytes that were decoded as Latin-1, leaving other text intact."""
    repaired = []
    run = []

    def flush():
        if not run:
            return
        text = "".join(run)
        try:
            repaired.append(text.encode("latin-1").decode("utf-8"))
        except UnicodeDecodeError:
            repaired.append(text)
        run.clear()

    for character in value:
        if ord(character) <= 255:
            run.append(character)
        else:
            flush()
            repaired.append(character)
    flush()
    return "".join(repaired)


def walk_dicts(value):
    """Yield dictionaries in source order from arbitrarily nested JSON data."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def labeled_fields(value):
    """Return the direct label/value pairs in a dictionary."""
    return {
        entry["label"]: entry["value"]
        for entry in value.get("dict", [])
        if isinstance(entry, dict)
        and isinstance(entry.get("label"), str)
        and "value" in entry
    }


def main():
    with INPUT_PATH.open(encoding="utf-8") as source:
        data = json.load(source)

    items = []
    seen_urls = set()

    for collection in walk_dicts(data):
        labels = collection.get("label_values", [])
        name = next(
            (
                entry.get("value")
                for entry in labels
                if isinstance(entry, dict) and entry.get("label") == "Name"
            ),
            "",
        )
        if not isinstance(name, str) or name.casefold() != "restaurants":
            continue

        for candidate in walk_dicts(collection):
            fields = labeled_fields(candidate)
            url = fields.get("URL")
            if not isinstance(url, str) or not url or url in seen_urls:
                continue
            if "Caption" not in fields and "Title" not in fields:
                continue

            seen_urls.add(url)
            items.append(
                {
                    "url": repair_text(url),
                    "title": repair_text(fields.get("Title", "")),
                    "caption": repair_text(fields.get("Caption", "")),
                }
            )

    with OUTPUT_PATH.open("w", encoding="utf-8") as output:
        json.dump(items, output, ensure_ascii=False, indent=2)
        output.write("\n")

    print(f"Extracted {len(items)} restaurants.")
    for item in items[:3]:
        print(f"- {item['title'] or item['url']}: {item['caption'][:120]}")


if __name__ == "__main__":
    main()
