from django.urls import path
from . import views

urlpatterns = [
    # Pages
    path("", views.home, name="home"),
    path("library/", views.library_view, name="library"),
    path("artists/", views.artists_list, name="artists"),
    path("artists/<str:artist_id>/", views.artist_detail, name="artist_detail"),
    path("calendar/", views.calendar_view, name="calendar"),
    path("galleries/", views.galleries_list, name="galleries"),
    path("galleries/<str:gallery_id>/", views.gallery_detail, name="gallery_detail"),
    path("publications/", views.publications_view, name="publications"),

    # PDF serving
    path("pdfs/<path:rest>", views.serve_pdf, {"prefix": "pdfs"}, name="serve_pdf"),
    path("gathering/<path:rest>", views.serve_pdf, {"prefix": "gathering"}, name="serve_gathering"),

    # API – write endpoints before dynamic read routes
    path("api/artists/", views.api_artists, name="api_artists"),
    path("api/artists/create/", views.api_artist_create, name="api_artist_create"),
    path("api/artists/<str:artist_id>/update/", views.api_artist_update, name="api_artist_update"),
    path("api/artists/<str:artist_id>/", views.api_artist_detail, name="api_artist_detail"),

    path("api/literature/", views.api_literature, name="api_literature"),
    path("api/literature/create/", views.api_literature_create, name="api_literature_create"),
    path("api/literature/<str:item_id>/update/", views.api_literature_update, name="api_literature_update"),

    path("api/events/", views.api_events, name="api_events"),
    path("api/events/create/", views.api_event_create, name="api_event_create"),
    path("api/events/<str:event_id>/update/", views.api_event_update, name="api_event_update"),

    path("api/galleries/", views.api_galleries, name="api_galleries"),
    path("api/galleries/create/", views.api_gallery_create, name="api_gallery_create"),
    path("api/galleries/<str:gallery_id>/update/", views.api_gallery_update, name="api_gallery_update"),

    path("api/publications/", views.api_publications, name="api_publications"),
    path("api/annotations/", views.api_annotations, name="api_annotations"),
]
