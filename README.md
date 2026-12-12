# places
A map of places I've saved on IG

## Smart geocoding

Install the Python dependencies and set a Gemini API key:

```sh
python3 -m pip install -r requirements.txt
export GEMINI_API_KEY="your-api-key"
python3 smart_geocode.py
```

The script extracts place details from `restaurants_raw.json` in Gemini batches
of 35, geocodes single spots with Nominatim, and writes matched places to
`restaurants.json`. Multi-restaurant roundups and unsuccessful lookups are
written to `needs_review.json`.

To re-check review items, run:

```sh
python3 rescue_failed.py
```

This uses Gemini with a fallback model, appends newly geocoded single spots to
`restaurants.json` without duplicating Instagram URLs, and writes remaining
listicles or unsuccessful lookups to `still_unmatched.json`.
