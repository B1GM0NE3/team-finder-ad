"""Приложение ``projects``: проекты и необходимые для них навыки."""

from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    """Конфигурация приложения с проектами."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "projects"
    verbose_name = "Проекты"
