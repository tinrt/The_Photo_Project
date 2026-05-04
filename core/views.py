import json
from django.shortcuts import render
from django.http import JsonResponse, Http404
from django.conf import settings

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

    return render(request, 'artist_detail.html', {
        'artist': artist,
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
    return JsonResponse({'items': load_module('literature')})


def api_events(request):
    return JsonResponse({'items': load_module('events')})


def api_galleries(request):
    return JsonResponse({'items': load_module('galleries')})


def api_publications(request):
    return JsonResponse({'items': load_module('publication_suggestions')})


def api_annotations(request):
    return JsonResponse({'items': load_module('annotations')})
