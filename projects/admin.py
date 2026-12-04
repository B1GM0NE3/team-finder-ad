"""Настройки админ-панели для проектов и навыков."""

from django.contrib import admin

from projects.models import Project, Skill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    """Управление навыками."""

    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    """Управление проектами."""

    list_display = ["name", "owner", "status", "created_at", "participants_count"]
    list_filter = ["status", "created_at", "skills"]
    search_fields = ["name", "description", "owner__email", "owner__name"]
    autocomplete_fields = ["owner", "participants", "skills"]
    filter_horizontal = []
    readonly_fields = ["created_at"]
    date_hierarchy = "created_at"

    def get_queryset(self, request):
        """Подгрузить авторов, чтобы не было лишних запросов."""
        return super().get_queryset(request).select_related("owner")

    @admin.display(description="Участников")
    def participants_count(self, obj):
        """Количество участников проекта."""
        return obj.participants.count()
