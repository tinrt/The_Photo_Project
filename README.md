# The Photo Project

A personal research archive for photography scholarship — literature, artists, galleries, events, and publications in one place.

## Quick start

```bash
pip install django
cd the_photo_project
python manage.py runserver
```

Open **http://127.0.0.1:8000** in your browser.

---

## Modules

| Page | URL | Description |
|------|-----|-------------|
| Library | `/library/` | Books, papers, journals, essays — search full-text, filter by type & reading status |
| Artists | `/artists/` | Photographer grid — search, filter reviewed/unreviewed, add and edit entries |
| Calendar | `/calendar/` | NYC photography events — openings, talks, workshops |
| Galleries | `/galleries/` | Gallery directory with focus areas, location, current shows |
| Publications | `/publications/` | New photography books and essays flagged for review |

## JSON API

All data is stored as JSON files in `data/` and served via these endpoints:

| Endpoint | Description |
|----------|-------------|
| `GET /api/artists/?slim=1` | All artists (condensed, for grid) |
| `GET /api/artists/<id>/` | Single artist (full detail) |
| `POST /api/artists/create/` | Create a new artist |
| `PUT /api/artists/<id>/update/` | Update an existing artist |
| `GET /api/literature/` | All literature + auto-scanned PDFs |
| `GET /api/events/` | All calendar events |
| `GET /api/galleries/` | All galleries |
| `GET /api/publications/` | Publication suggestions |
| `GET /api/annotations/` | Annotations / passages |

## PDF library

Drop `.pdf` files into the `pdfs/` folder — they appear automatically in the Library as uncatalogued entries and can be opened inline without leaving the app.

The `gathering/` folder also serves PDFs and is accessible at `/gathering/<filename>`.

## Data files

All content lives in `data/` as plain JSON:

```
data/
  artists.json            photographers and visual artists
  literature.json         books, essays, journals
  events.json             calendar events
  galleries.json          gallery directory
  annotations.json        passages and quotes
  publication_suggestions.json  flagged new publications
  schema.json             field definitions
```

## Project structure

```
core/
  views.py          page views + JSON API
  urls.py           URL routing
  templates/        Django HTML templates
    base.html
    library.html
    artists.html
    artist_detail.html
    artist_form_modal.html
    calendar.html
    galleries.html
    gallery_detail.html
    publications.html
photo_project/
  settings.py
  urls.py
data/               JSON data files
pdfs/               PDF library
gathering/          additional PDFs
non claude/         original source notes (reference only)
```
