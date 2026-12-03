from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import FileResponse
from django.urls import path, re_path, include
from django.views.static import serve

WELL_KNOWN_DIR = settings.BASE_DIR / "well_known"


def well_known_file(request, filename):
    file_path = WELL_KNOWN_DIR / filename
    if not file_path.is_file():
        from django.http import Http404
        raise Http404
    return FileResponse(open(file_path, "rb"), content_type="application/json")

admin.site.site_header = 'Dommaster Admin'
admin.site.site_title = 'Dommaster Admin'
admin.site.index_title = 'Welcome to Dommaster dashboard'

urlpatterns = [
    path(".well-known/<path:filename>", well_known_file),
    path("admin/", admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    path('ckeditor/', include('ckeditor_uploader.urls')),
    path("api/v1/admin/", include("config.urls.dashboard")),
    path("", include("config.urls.client")),

    re_path(r'static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
    re_path(r'media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

if settings.SHOW_SWAGGER:
    urlpatterns += [path("", include("config.urls.swagger"))]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
