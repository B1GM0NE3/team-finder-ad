"""Корневые маршруты проекта TeamFinder."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from projects.views import project_list_redirect

urlpatterns = [
    path("", project_list_redirect, name="home"),
    path("admin/", admin.site.urls),
    path("projects/", include("projects.urls")),
    path("users/", include("users.urls")),
]

# Загруженные пользователями файлы (аватары) раздаёт Django: в учебном проекте
# это удобно и при локальном запуске, и в контейнере. staticfiles в контейнере
# раздаёт whitenoise, а при DEBUG=True — сам runserver.
urlpatterns += [
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
