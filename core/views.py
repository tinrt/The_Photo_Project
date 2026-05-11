import re
import json
import uuid
from pathlib import Path
from django.shortcuts import render
from django.http import JsonResponse, Http404, FileResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

DATA_DIR = settings.DATA_DIR

# ── Data helpers ──────────────────────────────────────────────

def load_module(name):
    """Load items from a JSON data file."""
    path = DATA_DIR / f'{name}.json'
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f).get('items', [])
    except FileNotFoundError:
        return []


def save_module(name, items):
    """Atomically save items list back to a JSON data file."""
    path = DATA_DIR / f'{name}.json'
    tmp = str(path) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'items': items}, f, ensure_ascii=False, indent=2)
    Path(tmp).replace(path)


def by_id(items, id_val):
    return next((x for x in items if x.get('id') == id_val), None)


def fmt_date(iso):
    """Return a readable date string from ISO format."""
    if not iso:
        return ''
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(iso.replace('Z', '+00:00'))
        return dt.strftime('%b %-d, %Y')
    except Exception:
        return iso[:10]


# ── Page views ────────────────────────────────────────────────

def home(request):
    return render(request, 'library.html', {'active_tab': 'library'})


def artists_list(request):
    return render(request, 'artists.html', {'active_tab': 'artists'})


def artist_detail(request, artist_id):
    artists = load_module('artists')
    artist = by_id(artists, artist_id)
    if not artist:
        raise Http404(f'Artist "{artist_id}" not found.')

    literature = load_module('literature')
    galleries_all = load_module('galleries')
    events = load_module('events')
    annotations = load_module('annotations')

    related_lit = [l for l in literature if
                   artist_id in (l.get('subject_artist_ids') or []) or
                   artist_id in (l.get('mentioned_artist_ids') or [])]

    related_gal = [g for g in galleries_all
                   if g['id'] in (artist.get('gallery_ids') or [])]

    related_evt = sorted(
        [e for e in events if artist_id in (e.get('artist_ids') or [])],
        key=lambda e: e.get('date_start', ''),
    )

    related_ann = [a for a in annotations
                   if artist_id in (a.get('related_artist_ids') or [])]

    # Enrich annotations with source title
    lit_map = {l['id']: l for l in literature}
    for ann in related_ann:
        src = lit_map.get(ann.get('literature_id'))
        ann['lit_title'] = src['title'] if src else ann.get('literature_id', '')

    # Format event dates for template
    for e in related_evt:
        e['date_fmt'] = fmt_date(e.get('date_start'))

    import json as _json
    return render(request, 'artist_detail.html', {
        'artist': artist,
        'artist_json': _json.dumps(artist, ensure_ascii=False),
        'related_lit': related_lit,
        'related_gal': related_gal,
        'related_evt': related_evt,
        'related_ann': related_ann,
        'active_tab': 'artists',
    })


def library_view(request):
    return render(request, 'library.html', {'active_tab': 'library'})


def calendar_view(request):
    return render(request, 'calendar.html', {'active_tab': 'calendar'})


def galleries_list(request):
    return render(request, 'galleries.html', {'active_tab': 'galleries'})


def gallery_detail(request, gallery_id):
    galleries_all = load_module('galleries')
    gallery = by_id(galleries_all, gallery_id)
    if not gallery:
        raise Http404(f'Gallery "{gallery_id}" not found.')

    artists = load_module('artists')
    events = load_module('events')

    shown_artists = [a for a in artists
                     if gallery_id in (a.get('gallery_ids') or [])]
    gallery_events = sorted(
        [e for e in events if e.get('gallery_id') == gallery_id],
        key=lambda e: e.get('date_start', ''),
        reverse=True,
    )
    for e in gallery_events:
        e['date_fmt'] = fmt_date(e.get('date_start'))

    return render(request, 'gallery_detail.html', {
        'gallery': gallery,
        'shown_artists': shown_artists,
        'gallery_events': gallery_events,
        'active_tab': 'galleries',
    })


def publications_view(request):
    return render(request, 'publications.html', {'active_tab': 'publications'})


# ── API endpoints ─────────────────────────────────────────────

SLIM_ARTIST_KEYS = {
    'id', 'name', 'birth_year', 'death_year',
    'nationality', 'era', 'medium', 'why_matter', 'tags',
}


def api_artists(request):
    artists = load_module('artists')
    if request.GET.get('slim'):
        artists = [{k: v for k, v in a.items() if k in SLIM_ARTIST_KEYS}
                   for a in artists]
    return JsonResponse({'items': artists})


def api_artist_detail(request, artist_id):
    artist = by_id(load_module('artists'), artist_id)
    if not artist:
        return JsonResponse({'error': 'Not found'}, status=404)
    return JsonResponse(artist)


def api_literature(request):
    items = load_module('literature')
    items = scan_and_merge_pdfs(items)
    return JsonResponse({'items': items})


def api_events(request):
    return JsonResponse({'items': load_module('events')})


def api_galleries(request):
    return JsonResponse({'items': load_module('galleries')})


def api_publications(request):
    return JsonResponse({'items': load_module('publication_suggestions')})



def api_annotations(request):
    return JsonResponse({'items': load_module('annotations')})


# ── Literature write API ──────────────────────────────────────

_LIT_ALLOWED = {
    'title', 'authors', 'year', 'type', 'description', 'reading_status',
    'publisher', 'isbn', 'subject_artist_ids', 'mentioned_artist_ids',
    'tags', 'notes', 'pdf_path',
}


@csrf_exempt
@require_http_methods(['POST'])
def api_literature_create(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not data.get('title', '').strip():
        return JsonResponse({'error': 'Title is required'}, status=400)

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    items = load_module('literature')
    existing_ids = {x['id'] for x in items}

    # Build a meaningful slug: author-year-title
    slug_parts = []
    authors = data.get('authors') or []
    if authors:
        last = re.sub(r'[^a-z0-9]', '', authors[0].split(',')[0].strip().split()[-1].lower())
        if last:
            slug_parts.append(last)
    if data.get('year'):
        slug_parts.append(str(data['year']))
    title_slug = re.sub(r'[^a-z0-9]+', '-', data['title'].lower())[:40].strip('-')
    slug_parts.append(title_slug)
    base_id = '-'.join(slug_parts)

    item_id = base_id
    counter = 1
    while item_id in existing_ids:
        item_id = f'{base_id}-{counter}'
        counter += 1

    item = {'id': item_id, 'created_at': now, 'updated_at': now}
    for k in _LIT_ALLOWED:
        if k in data:
            item[k] = data[k]

    items.append(item)
    save_module('literature', items)
    return JsonResponse(item, status=201)


@csrf_exempt
@require_http_methods(['PUT', 'PATCH'])
def api_literature_update(request, item_id):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    items = load_module('literature')
    idx = next((i for i, x in enumerate(items) if x.get('id') == item_id), None)
    if idx is None:
        return JsonResponse({'error': 'Item not found'}, status=404)

    for k in _LIT_ALLOWED:
        if k in data:
            items[idx][k] = data[k]
    items[idx]['updated_at'] = now

    save_module('literature', items)
    return JsonResponse(items[idx])


# ── Artist write API ──────────────────────────────────────────

@csrf_exempt
@require_http_methods(['POST'])
def api_artist_create(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not data.get('name', '').strip():
        return JsonResponse({'error': 'Name is required'}, status=400)

    artists = load_module('artists')

    # Generate a slug-based unique ID
    slug = re.sub(r'[^a-z0-9]+', '-', data['name'].lower()).strip('-')[:60]
    existing_ids = {a['id'] for a in artists}
    artist_id = f'artist-{slug}'
    counter = 1
    while artist_id in existing_ids:
        artist_id = f'artist-{slug}-{counter}'
        counter += 1

    # Sanitise: only keep known fields, always set id
    allowed = {
        'name', 'birth_year', 'death_year', 'nationality', 'era',
        'medium', 'why_matter', 'key_works', 'external_links',
        'tags', 'notes', 'literature_ids', 'gallery_ids',
    }
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    artist = {'id': artist_id, 'created_at': now, 'updated_at': now}
    for k in allowed:
        if k in data:
            artist[k] = data[k]

    artists.append(artist)
    save_module('artists', artists)
    return JsonResponse(artist, status=201)


@csrf_exempt
@require_http_methods(['PUT', 'PATCH'])
def api_artist_update(request, artist_id):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    artists = load_module('artists')
    idx = next((i for i, a in enumerate(artists) if a.get('id') == artist_id), None)
    if idx is None:
        return JsonResponse({'error': 'Artist not found'}, status=404)

    allowed = {
        'name', 'birth_year', 'death_year', 'nationality', 'era',
        'medium', 'why_matter', 'key_works', 'external_links',
        'tags', 'notes', 'literature_ids', 'gallery_ids',
    }
    from datetime import datetime, timezone
    for k in allowed:
        if k in data:
            artists[idx][k] = data[k]
    artists[idx]['updated_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    save_module('artists', artists)
    return JsonResponse(artists[idx])


# ── Gallery / Publisher write API ─────────────────────────────

_GAL_ALLOWED = {
    'name', 'type', 'source', 'location', 'focus_areas', 'url',
    'hours', 'tags', 'notes', 'represented_artist_ids',
}

@csrf_exempt
@require_http_methods(['POST'])
def api_gallery_create(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not data.get('name', '').strip():
        return JsonResponse({'error': 'Name is required'}, status=400)

    galleries = load_module('galleries')
    slug = re.sub(r'[^a-z0-9]+', '-', data['name'].lower()).strip('-')[:60]
    existing_ids = {g['id'] for g in galleries}
    gid = slug
    counter = 1
    while gid in existing_ids:
        gid = f'{slug}-{counter}'
        counter += 1

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    gallery = {
        'id': gid, 'created_at': now, 'updated_at': now,
        'current_show_event_id': None, 'visit_log': [],
    }
    for k in _GAL_ALLOWED:
        if k in data:
            gallery[k] = data[k]

    galleries.append(gallery)
    save_module('galleries', galleries)
    return JsonResponse(gallery, status=201)


@csrf_exempt
@require_http_methods(['PUT', 'PATCH'])
def api_gallery_update(request, gallery_id):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    galleries = load_module('galleries')
    idx = next((i for i, g in enumerate(galleries) if g.get('id') == gallery_id), None)
    if idx is None:
        return JsonResponse({'error': 'Gallery not found'}, status=404)

    from datetime import datetime, timezone
    for k in _GAL_ALLOWED:
        if k in data:
            galleries[idx][k] = data[k]
    galleries[idx]['updated_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    save_module('galleries', galleries)
    return JsonResponse(galleries[idx])


# ── Events write API ──────────────────────────────────────────

_EVT_ALLOWED = {
    'title', 'kind', 'date_start', 'date_end', 'gallery_id',
    'artist_ids', 'literature_ids', 'description', 'source_url',
    'status', 'discovered_via', 'tags', 'notes',
}

@csrf_exempt
@require_http_methods(['POST'])
def api_event_create(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not data.get('title', '').strip():
        return JsonResponse({'error': 'Title is required'}, status=400)

    events = load_module('events')
    slug = re.sub(r'[^a-z0-9]+', '-', data['title'].lower()).strip('-')[:50]
    date_part = (data.get('date_start') or '')[:10].replace('-', '') or 'nodате'
    existing_ids = {e['id'] for e in events}
    eid = f'event-{date_part}-{slug}'
    counter = 1
    while eid in existing_ids:
        eid = f'event-{date_part}-{slug}-{counter}'
        counter += 1

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    event = {'id': eid, 'created_at': now, 'updated_at': now}
    for k in _EVT_ALLOWED:
        if k in data:
            event[k] = data[k]

    events.append(event)
    save_module('events', events)
    return JsonResponse(event, status=201)


@csrf_exempt
@require_http_methods(['PUT', 'PATCH'])
def api_event_update(request, event_id):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    events = load_module('events')
    idx = next((i for i, e in enumerate(events) if e.get('id') == event_id), None)
    if idx is None:
        return JsonResponse({'error': 'Event not found'}, status=404)

    from datetime import datetime, timezone
    for k in _EVT_ALLOWED:
        if k in data:
            events[idx][k] = data[k]
    events[idx]['updated_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    save_module('events', events)
    return JsonResponse(events[idx])


# ── PDF serving ───────────────────────────────────────────────

# Subdirectories (relative to BASE_DIR) allowed to serve PDFs from.
_PDF_ROOTS = {'pdfs', 'gathering'}


def serve_pdf(request, rest='', prefix='pdfs'):
    """
    Safely serve a PDF from within the project folder.
    URL patterns supply prefix ('pdfs' or 'gathering') and rest (filename/subpath).
    Combined path must stay inside BASE_DIR and end with .pdf.
    """
    from pathlib import Path
    pdf_path = f'{prefix}/{rest}'
    base = settings.BASE_DIR.resolve()
    target = (base / pdf_path).resolve()

    # Block directory traversal
    try:
        target.relative_to(base)
    except ValueError:
        raise Http404('Invalid path.')

    # Only serve from known roots with .pdf extension
    top_dir = Path(pdf_path).parts[0] if Path(pdf_path).parts else ''
    if top_dir not in _PDF_ROOTS or target.suffix.lower() != '.pdf':
        raise Http404('Not a permitted PDF path.')

    if not target.is_file():
        raise Http404(f'PDF not found: {pdf_path}')

    return FileResponse(
        open(target, 'rb'),
        content_type='application/pdf',
        as_attachment=False,
        filename=target.name,
    )


# ── PDF auto-scan ─────────────────────────────────────────────

def _clean_title(s):
    """Normalise a raw title string: strip, collapse whitespace/hyphens."""
    s = s.strip()
    # Replace underscores with spaces
    s = s.replace('_', ' ')
    # Collapse multiple spaces
    s = re.sub(r' {2,}', ' ', s)
    # Collapse double-hyphens that might remain after year extraction
    s = re.sub(r'-{2,}', '-', s)
    # Strip leading/trailing hyphens
    s = s.strip(' -')
    return s



def parse_pdf_filename(stem):
    """
    Parse a PDF filename stem into (title, authors, year, isbn).
    Handles Anna's Archive format:
        Title -- Author -- Publisher -- isbn13 XXXXXXXXX -- hash -- Source
    and simple formats like:
        Title_Words_Year  /  title-with-hyphens
    """
    YEAR_RE = re.compile(r'(?<![\d])(1[5-9]\d{2}|20[012]\d)(?![\d])')

    # Anna's Archive / structured (has ' -- ' separators)
    if ' -- ' in stem:
        parts = [p.strip() for p in stem.split(' -- ')]
        title = parts[0] if parts else stem

        authors = []
        raw_auth = parts[1] if len(parts) > 1 else ''
        if raw_auth and raw_auth.lower() != 'none' and not re.fullmatch(r'[0-9a-f]{32}', raw_auth):
            raw_auth = re.sub(r',\s*\d{4}-\d{4}\s*$', '', raw_auth)
            for a in re.split(r'[;]', raw_auth):
                a = a.strip().strip(',').strip()
                if a and len(a) > 1 and not a.lower().startswith('none'):
                    authors.append(a)

        isbn = None
        for part in parts:
            m = re.search(r'isbn(?:13)?\s*(\d{10,13})', part, re.I)
            if m:
                isbn = m.group(1)
                break

        year = None
        for part in parts[2:6]:
            m = YEAR_RE.search(part)
            if m:
                year = int(m.group(1))
                break

        return _clean_title(title), authors, year, isbn

    # Simple filenames
    stem_spaced = stem.replace('_', ' ')
    years_found = YEAR_RE.findall(stem_spaced)
    year = int(years_found[-1]) if years_found else None
    stem_no_year = YEAR_RE.sub(' ', stem_spaced)

    title = stem_no_year.replace('-', ' ')
    title = re.sub(r'\s{2,}', ' ', title).strip()

    if title == title.lower() or title == title.upper():
        title = title.title()

    return _clean_title(title), [], year, None


def scan_and_merge_pdfs(catalogued_items):
    """
    Scan the pdfs/ directory for .pdf files.
    Any file not already referenced in literature.json is appended as an
    auto-imported entry and immediately persisted.
    Returns the full up-to-date items list.
    """
    from datetime import datetime, timezone

    pdf_dir = settings.BASE_DIR / 'pdfs'
    if not pdf_dir.is_dir():
        return catalogued_items

    known_paths = {
        item['pdf_path'].lower()
        for item in catalogued_items
        if item.get('pdf_path')
    }
    existing_ids = {item['id'] for item in catalogued_items}

    new_entries = []
    for pdf_file in sorted(pdf_dir.iterdir()):
        if pdf_file.suffix.lower() != '.pdf':
            continue
        rel_path = f'pdfs/{pdf_file.name}'
        if rel_path.lower() in known_paths:
            continue

        stem = pdf_file.stem
        title, authors, year, isbn = parse_pdf_filename(stem)

        slug = re.sub(r'[^a-z0-9]+', '-', (title or stem).lower())[:60].strip('-')
        entry_id = f'auto-{slug}'
        counter = 1
        while entry_id in existing_ids:
            entry_id = f'auto-{slug}-{counter}'
            counter += 1
        existing_ids.add(entry_id)

        now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        entry = {
            'id': entry_id,
            'created_at': now,
            'updated_at': now,
            'title': title or stem,
            'authors': authors,
            'year': year,
            'type': 'pdf',
            'reading_status': 'unread',
            'pdf_path': rel_path,
            'tags': ['uncatalogued'],
            'auto_imported': True,
            'isbn': isbn or '',
        }
        new_entries.append(entry)
        known_paths.add(rel_path.lower())

    if new_entries:
        updated = catalogued_items + new_entries
        save_module('literature', updated)
        return updated

    return catalogued_items
