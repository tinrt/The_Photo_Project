# Running The Photo Project

## First-time setup
```bash
pip install django
```

## Start the server
```bash
cd the_photo_project
python manage.py runserver
```

Then open: http://127.0.0.1:8000

---

## URL structure

| URL | Page |
|-----|------|
| `/` | Library (home) |
| `/library/` | Literature collection |
| `/artists/` | Artists grid with search |
| `/artists/<id>/` | Artist detail — server-rendered |
| `/calendar/` | Events calendar |
| `/galleries/` | Gallery directory |
| `/galleries/<id>/` | Gallery detail |
| `/publications/` | New publications finder |

## JSON API endpoints

| Endpoint | Returns |
|----------|---------|
| `/api/artists/?slim=1` | All artists (condensed, for the grid) |
| `/api/artists/<id>/` | Single artist (full) |
| `/api/literature/` | All literature |
| `/api/events/` | All events |
| `/api/galleries/` | All galleries |
| `/api/publications/` | Publication suggestions |
| `/api/annotations/` | Annotations |
