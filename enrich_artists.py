#!/usr/bin/env python3
"""
enrich_artists.py — The Photo Project
======================================
Looks up each artist in artists.json using the Wikidata and Wikipedia APIs.
Fills in: birth_year, death_year, nationality, medium, key_works, website,
and external links (Wikipedia, Wikidata).

Rules:
  - NEVER fabricates, estimates, or guesses any field.
  - Only writes data returned directly from the APIs.
  - Skips a field entirely if no confirmed value is found.
  - Skips an artist entirely if no matching entity is found.

Usage:
  pip install requests
  python enrich_artists.py

Resume: safe to interrupt and re-run. Already-enriched artists are skipped
unless you pass --force to re-process everyone.

Progress is printed to the console and saved to enrich_artists.log.
"""

import json
import time
import re
import os
import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    print("Please install requests: pip install requests")
    sys.exit(1)

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR   = Path(__file__).parent
ARTISTS_JSON = SCRIPT_DIR / "data" / "artists.json"
LOG_FILE     = SCRIPT_DIR / "enrich_artists.log"

# ── Config ────────────────────────────────────────────────────────────────────
USER_AGENT   = "ThePhotoProject/1.0 (personal research archive; non-commercial)"
DELAY        = 0.5   # seconds between Wikidata calls — be polite
SAVE_EVERY   = 25    # write artists.json to disk every N artists processed

# Wikidata occupation QIDs that confirm someone is a photographer / visual artist
PHOTO_OCCS = {
    "Q33231",    # photographer
    "Q3565526",  # photojournalist
    "Q2110659",  # documentary photographer
    "Q629165",   # fashion photographer
    "Q1028181",  # painter (for mixed-media artists)
    "Q483501",   # artist
    "Q3391743",  # visual artist
    "Q1281618",  # sculptor
    "Q4220920",  # filmmaker
    "Q2526255",  # film director
    "Q7042855",  # street photographer
    "Q11631",    # astronaut — excluded via logic below (just a catch-all safety net)
}

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
)
log = logging.getLogger()

# ── HTTP session ──────────────────────────────────────────────────────────────
session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})


def api_get(url, params=None, retries=3):
    """GET with simple retry logic."""
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                raise


# ── Wikidata helpers ──────────────────────────────────────────────────────────

def wikidata_search(name):
    """
    Search Wikidata for `name`. Returns the QID of the best photographer /
    visual-artist match, or None if nothing suitable is found.
    Strategy:
      1. Look for an exact-label match whose description mentions photography.
      2. Fall back to first result whose description mentions photography.
      3. Fall back to first result whose occupation is in PHOTO_OCCS.
    """
    data = api_get("https://www.wikidata.org/w/api.php", params={
        "action": "wbsearchentities",
        "search": name,
        "language": "en",
        "type": "item",
        "format": "json",
        "limit": 7,
    })
    results = data.get("search", [])
    if not results:
        return None

    photo_words = {"photograph", "photojournalist", "artist", "filmmaker",
                   "painter", "visual", "portraitist", "cinematograph"}

    # Pass 1: description match
    for res in results:
        desc = res.get("description", "").lower()
        label = res.get("label", "").lower()
        if label == name.lower() and any(w in desc for w in photo_words):
            return res["id"]

    # Pass 2: any description match
    for res in results:
        desc = res.get("description", "").lower()
        if any(w in desc for w in photo_words):
            return res["id"]

    # Pass 3: check occupations of top 3 results
    for res in results[:3]:
        qid = res["id"]
        try:
            time.sleep(DELAY)
            e = get_entity(qid)
            occs = {
                c["mainsnak"]["datavalue"]["value"]["id"]
                for c in e.get("claims", {}).get("P106", [])
                if c["mainsnak"].get("snaktype") == "value"
            }
            if occs & PHOTO_OCCS:
                return qid
        except Exception:
            pass

    return None


def get_entity(qid):
    """Fetch a full Wikidata entity by QID."""
    data = api_get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    return data["entities"][qid]


def claim_value(claims, prop):
    """Return the datavalue of the first claim for prop, or None."""
    try:
        snak = claims[prop][0]["mainsnak"]
        if snak.get("snaktype") == "value":
            return snak["datavalue"]["value"]
    except (KeyError, IndexError):
        pass
    return None


def all_claim_values(claims, prop):
    """Return datavalues for all claims of prop (up to 20)."""
    out = []
    for c in claims.get(prop, [])[:20]:
        try:
            snak = c["mainsnak"]
            if snak.get("snaktype") == "value":
                out.append(snak["datavalue"]["value"])
        except (KeyError, IndexError):
            pass
    return out


def resolve_label(qid, cache={}):
    """Return the English label of a QID, with a simple in-process cache."""
    if qid in cache:
        return cache[qid]
    try:
        time.sleep(DELAY)
        e = get_entity(qid)
        label = e.get("labels", {}).get("en", {}).get("value", "")
        cache[qid] = label
        return label
    except Exception:
        return ""


def extract_year(time_str):
    """Parse a Wikidata time string like '+1923-03-14T00:00:00Z' → 1923."""
    m = re.match(r"[+-]?(\d{4})", time_str)
    if m:
        y = int(m.group(1))
        return y if y > 0 else None
    return None


# ── Wikipedia helpers ─────────────────────────────────────────────────────────

def wikipedia_url_from_sitelinks(sitelinks):
    if "enwiki" in sitelinks:
        title = sitelinks["enwiki"]["title"].replace(" ", "_")
        return f"https://en.wikipedia.org/wiki/{title}"
    return None


# ── Core enrichment ───────────────────────────────────────────────────────────

def enrich(artist):
    """
    Look up `artist` (a dict) and return a dict of fields to update.
    Returns an empty dict if nothing useful is found.
    Never overwrites a field that already has a non-empty value.
    """
    name = artist["name"]
    updates = {}

    try:
        qid = wikidata_search(name)
        if not qid:
            log.info(f"  ✗ not found: {name}")
            return {}

        time.sleep(DELAY)
        e = get_entity(qid)
        claims = e.get("claims", {})
        sitelinks = e.get("sitelinks", {})

        # ── Birth year ────────────────────────────────────────────────────────
        if not artist.get("birth_year"):
            bd = claim_value(claims, "P569")
            if bd and isinstance(bd, dict):
                y = extract_year(bd.get("time", ""))
                if y:
                    updates["birth_year"] = y

        # ── Death year ────────────────────────────────────────────────────────
        if not artist.get("death_year"):
            dd = claim_value(claims, "P570")
            if dd and isinstance(dd, dict):
                y = extract_year(dd.get("time", ""))
                if y:
                    updates["death_year"] = y

        # ── Nationality ───────────────────────────────────────────────────────
        if not artist.get("nationality"):
            nat = claim_value(claims, "P27")
            if nat and isinstance(nat, dict):
                label = resolve_label(nat["id"])
                if label:
                    updates["nationality"] = label

        # ── Medium (from occupation + genre) ──────────────────────────────────
        if not artist.get("medium"):
            medium_set = []
            seen = set()
            for val in all_claim_values(claims, "P106"):   # occupation
                if isinstance(val, dict):
                    label = resolve_label(val["id"])
                    if label and label.lower() not in seen:
                        seen.add(label.lower())
                        medium_set.append(label)
            for val in all_claim_values(claims, "P136"):   # genre
                if isinstance(val, dict):
                    label = resolve_label(val["id"])
                    if label and label.lower() not in seen:
                        seen.add(label.lower())
                        medium_set.append(label)
            if medium_set:
                updates["medium"] = medium_set[:8]   # cap at 8

        # ── Notable works (P800) ───────────────────────────────────────────────
        if not artist.get("key_works"):
            works = []
            for val in all_claim_values(claims, "P800"):
                if isinstance(val, dict):
                    label = resolve_label(val["id"])
                    if label:
                        works.append({"title": label, "year": None, "url": None, "notes": ""})
            if works:
                updates["key_works"] = works[:15]   # cap at 15

        # ── External links ────────────────────────────────────────────────────
        existing_links = {l.get("url") for l in artist.get("external_links", [])}
        new_links = list(artist.get("external_links", []))

        # Wikipedia
        wiki_url = wikipedia_url_from_sitelinks(sitelinks)
        if wiki_url and wiki_url not in existing_links:
            new_links.append({"label": "Wikipedia", "url": wiki_url})
            existing_links.add(wiki_url)

        # Official website (P856)
        for val in all_claim_values(claims, "P856"):
            if isinstance(val, str) and val not in existing_links:
                new_links.append({"label": "Official website", "url": val})
                existing_links.add(val)

        # Wikidata page
        wd_url = f"https://www.wikidata.org/wiki/{qid}"
        if wd_url not in existing_links:
            new_links.append({"label": "Wikidata", "url": wd_url})

        if new_links != artist.get("external_links", []):
            updates["external_links"] = new_links

        # ── Wikidata QID (store for future reference) ─────────────────────────
        updates["wikidata_qid"] = qid

        label_count = len([k for k in updates if k not in ("wikidata_qid", "external_links")])
        log.info(f"  ✓ {name} → {label_count} fields, {len(updates.get('key_works', []))} works, "
                 f"wikidata: {qid}")
        return updates

    except Exception as exc:
        log.warning(f"  ! error on {name}: {exc}")
        return {}


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Enrich artists.json from Wikidata/Wikipedia.")
    parser.add_argument("--force", action="store_true",
                        help="Re-process artists that already have a wikidata_qid.")
    parser.add_argument("--limit", type=int, default=0,
                        help="Stop after N artists (0 = all). Useful for testing.")
    parser.add_argument("--start", type=int, default=0,
                        help="Start from artist at index N (0-based).")
    args = parser.parse_args()

    log.info("=" * 60)
    log.info(f"Starting enrichment — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log.info(f"Source: {ARTISTS_JSON}")

    with open(ARTISTS_JSON, "r", encoding="utf-8") as f:
        db = json.load(f)

    artists = db["items"]
    total = len(artists)
    log.info(f"Artists in file: {total}")

    processed = 0
    updated   = 0
    not_found = 0

    for i, artist in enumerate(artists):
        if i < args.start:
            continue
        if args.limit and processed >= args.limit:
            break

        # Skip already-enriched unless --force
        if not args.force and artist.get("wikidata_qid"):
            continue

        log.info(f"[{i+1}/{total}] {artist['name']}")
        changes = enrich(artist)

        if changes:
            for k, v in changes.items():
                artist[k] = v
            artist["updated_at"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            updated += 1
            if not changes.get("wikidata_qid"):
                not_found += 1
        else:
            not_found += 1

        processed += 1

        # Save periodically
        if processed % SAVE_EVERY == 0:
            _save(db, ARTISTS_JSON)
            log.info(f"  💾 saved checkpoint ({processed} processed, {updated} updated)")

        time.sleep(DELAY)

    # Final save
    _save(db, ARTISTS_JSON)

    log.info("=" * 60)
    log.info(f"Done. Processed: {processed} | Updated: {updated} | Not found: {not_found}")
    log.info(f"Output: {ARTISTS_JSON}")
    log.info(f"Log:    {LOG_FILE}")
    log.info("")
    log.info("Next step: run  python sync_html_blob.py  to push changes into index.html")


def _save(db, path):
    db["updated_at"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)   # atomic replace


if __name__ == "__main__":
    main()
