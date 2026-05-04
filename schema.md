# The Photo Project — Data Schema

Version 1.0.1 · Last updated 2026-05-03

This document defines the data model behind the six-module photography research platform. Six core entities live in `data/`, one JSON file each. All cross-module relationships are id-based references; backrefs are computed at read time so there is one source of truth per fact.

## File layout

```
the_photo_project/
  schema.md                              this file
  index.html                             the web interface
  data/
    schema.json                          JSON Schema (Draft 2020-12)
    literature.json                      module 1
    artists.json                         module 2
    galleries.json                       module 6
    events.json                          module 4
    publication_suggestions.json         module 5
    annotations.json                     module 3 (passage-level notes)
  pdfs/
    *.pdf                                literature PDFs (linked via pdf_path)
```

## Conventions

### Identifiers

All entities use human-readable slug ids (kebab-case, lowercase, ASCII):

- Artists: slug of name — `diane-arbus`, `daido-moriyama`, `wolfgang-tillmans`
- Galleries: slug of name — `pace-gallery`, `aperture-foundation`, `icp-museum`
- Literature: `<author-lastname>-<year>-<short-title>` — `sontag-1977-on-photography`, `arbus-2003-revelations`
- Events: `event-<YYYY-MM-DD>-<gallery-slug>-<short>` — `event-2026-05-12-pace-tillmans-opening`
- Publication suggestions: `pub-<YYYY-MM-DD>-<short-slug>`
- Annotations: `note-<literature-id>-<short-slug>` — `note-sontag-1977-image-world-001`

Collisions resolved by appending `-2`, `-3`, etc.

### Shared fields

Every entity carries:

- `id` (string, required) — slug
- `created_at`, `updated_at` (ISO 8601 datetime, required)
- `tags` (array of strings, default `[]`) — free-form taxonomy shared across modules
- `notes` (string, default `""`) — markdown allowed; the curatorial voice

### File envelope

Each `data/*.json` file has the same envelope:

```json
{
  "schema_version": "1.0.1",
  "module": "literature",
  "updated_at": "2026-05-03T00:00:00Z",
  "items": [ ... ]
}
```

### References

- Single-target: `<entity>_id` — string slug or `null`
- Multi-target: `<entity>_ids` — array of slugs (default `[]`)
- All references point to entities in other files by id only. No denormalization.

## Entities

### `literature` — books, papers, journals, essays

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | |
| `authors` | string[] | yes | full names |
| `year` | int or null | no | publication year |
| `type` | enum | yes | `book` \| `paper` \| `journal` \| `essay` |
| `description` | string | no | 1–3 sentence summary |
| `reading_status` | enum | yes | `unread` \| `reading` \| `read` \| `reference` \| `abandoned` |
| `publisher` | string | no | |
| `isbn` | string | no | |
| `url` | string | no | external link to publisher / library record |
| `pages` | int | no | |
| `pdf_path` | string | no | local path (e.g., `pdfs/sontag-1977-on-photography.pdf`) or external URL — opens in the in-page PDF viewer |
| `full_text_path` | string | no | path to extracted text for module 3 search |
| `subject_artist_ids` | slug[] | no | artists this work is *about* |
| `mentioned_artist_ids` | slug[] | no | artists significantly mentioned |

Example:

```json
{
  "id": "sontag-1977-on-photography",
  "created_at": "2026-05-03T12:00:00Z",
  "updated_at": "2026-05-03T12:00:00Z",
  "title": "On Photography",
  "authors": ["Susan Sontag"],
  "year": 1977,
  "type": "book",
  "description": "Six essays on photography's cultural and ethical implications.",
  "reading_status": "read",
  "publisher": "Farrar, Straus and Giroux",
  "isbn": "9780374226268",
  "pdf_path": "pdfs/sontag-1977-on-photography.pdf",
  "subject_artist_ids": [],
  "mentioned_artist_ids": ["diane-arbus", "walker-evans"],
  "tags": ["theory", "essay-collection", "canonical"],
  "notes": "The Arbus essay still sets the terms for how I think about portraiture."
}
```

### `artists` — photographers and visual artists

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | |
| `birth_year` | int or null | no | |
| `death_year` | int or null | no | null if living |
| `nationality` | string | no | |
| `era` | string | no | free-form: "postwar", "contemporary", "Pictorialist" |
| `medium` | string[] | no | e.g., `["documentary photography", "portraiture", "video"]` |
| `why_matter` | string | no | your 2–3 sentence statement of significance |
| `key_works` | object[] | no | each: `{ title, year, url?, notes? }` |
| `literature_ids` | slug[] | no | writings about or by them |
| `gallery_ids` | slug[] | no | galleries that represent or have shown them |
| `external_links` | object[] | no | each: `{ label, url }` |

Example:

```json
{
  "id": "diane-arbus",
  "created_at": "2026-05-03T12:00:00Z",
  "updated_at": "2026-05-03T12:00:00Z",
  "name": "Diane Arbus",
  "birth_year": 1923,
  "death_year": 1971,
  "nationality": "American",
  "era": "postwar",
  "medium": ["documentary photography", "portraiture"],
  "why_matter": "Reframed portraiture around the ethics of looking at outsiders. Her square-format flash work redefined what a magazine assignment could be.",
  "key_works": [
    { "title": "Identical Twins, Roselle, New Jersey", "year": 1967 },
    { "title": "Child with Toy Hand Grenade in Central Park", "year": 1962 }
  ],
  "literature_ids": ["arbus-2003-revelations"],
  "gallery_ids": ["icp-museum"],
  "external_links": [
    { "label": "MoMA collection", "url": "https://www.moma.org/artists/235" }
  ],
  "tags": ["documentary", "portraiture", "canonical"],
  "notes": ""
}
```

### `galleries` — galleries, museums, institutions

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | |
| `location` | object | yes | `{ address?, neighborhood?, city, country }` |
| `focus_areas` | string[] | no | |
| `url` | string | no | |
| `hours` | string | no | free text |
| `current_show_event_id` | slug or null | no | links to `events.json` (shows are events) |
| `represented_artist_ids` | slug[] | no | |
| `visit_log` | object[] | no | each: `{ date, notes }` |

### `events` — openings, talks, workshops, fairs, screenings, exhibitions

Per the design decision: shows are events. A gallery's current_show is an event with `kind: "exhibition"`.

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | |
| `kind` | enum | yes | `opening` \| `talk` \| `workshop` \| `fair` \| `screening` \| `exhibition` \| `other` |
| `date_start` | ISO datetime | yes | |
| `date_end` | ISO datetime | no | for multi-day exhibitions |
| `gallery_id` | slug or null | no | null if non-gallery venue |
| `venue_name` | string | no | used when no `gallery_id` |
| `artist_ids` | slug[] | no | |
| `literature_ids` | slug[] | no | for book launches, etc. |
| `description` | string | no | |
| `source_url` | string | no | |
| `status` | enum | yes | `suggested` \| `confirmed` \| `attended` \| `skipped` \| `past` |
| `gcal_event_id` | string | no | set after Google Calendar sync |
| `discovered_via` | enum | no | `web_search` \| `manual` \| `newsletter` \| `gallery_site` |

### `publication_suggestions` — module 5 working drawer

The output of module 5's web-search runs. Promotes into `literature` once you accept.

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | |
| `author` | string | no | |
| `year` | int or null | no | |
| `type` | enum | no | same enum as `literature.type` |
| `description` | string | no | |
| `source_url` | string | yes | where you found it |
| `found_at` | ISO datetime | yes | |
| `relevance_note` | string | no | why this might matter to your archive |
| `status` | enum | yes | `suggested` \| `added` \| `dismissed` |
| `promoted_to_literature_id` | slug or null | no | set when `status: "added"` |

### `annotations` — passages from literature (module 3 substrate)

Each annotation is a saved passage with personal commentary. Module 3's full-text search runs over `quote` and `commentary` fields, plus the underlying `full_text_path` files when present.

| Field | Type | Required | Notes |
|---|---|---|---|
| `literature_id` | slug | yes | |
| `locator` | string | yes | e.g., "p. 14", "ch. 3", "essay: 'In Plato's Cave'" |
| `quote` | string | yes | the passage itself |
| `commentary` | string | no | your gloss |
| `related_artist_ids` | slug[] | no | |
| `related_gallery_ids` | slug[] | no | |

## Cross-module joins (computed at read time)

Module artifacts will compute these on the fly:

- **Artist → all literature**: scan `literature[*].subject_artist_ids` and `mentioned_artist_ids`
- **Artist → all events**: scan `events[*].artist_ids`
- **Artist → all annotations**: scan `annotations[*].related_artist_ids`
- **Gallery → all events at that gallery**: scan `events[*].gallery_id`
- **Gallery → all artists shown there**: union of `events[*].artist_ids` (where `gallery_id` matches) and `represented_artist_ids`
- **Literature → all annotations**: scan `annotations[*].literature_id`
- **Tag → everything**: scan all six files' `tags[]`

Any module artifact should `await` all six data files in parallel, build these indexes once on load, and reuse.

## Versioning

Bump `schema_version` (semver) on shape changes. Migrations live in `migrations/` if/when needed.

### Changelog

- **1.0.1** (2026-05-03) — added `pdf_path` to literature; removed `rating` from all entities (was on shared_fields and gallery visit_log).
- **1.0.0** (2026-05-03) — initial schema.

## Open questions parked for later

- Whether to add a `collections` entity (curated reading lists, exhibition follow-ups) that groups items across modules.
- Whether `annotations` should also support image clippings (page scans), not just text.
- Whether `events` should support a recurrence rule for weekly talks/workshops.
