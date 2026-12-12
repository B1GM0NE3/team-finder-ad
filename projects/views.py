"""Представления приложения ``projects``."""

import json
from functools import wraps
from http import HTTPStatus

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import QuerySet
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import DetailView, ListView
from django.views.generic.edit import CreateView, UpdateView

from projects.forms import ProjectForm
from projects.models import Project, Skill

PAGINATE_BY = 12
SKILLS_SUGGESTIONS_LIMIT = 10


def login_required_json(view):
    """Требовать авторизацию, отвечая JSON-ошибкой вместо редиректа."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _json_error("Требуется авторизация.", status=HTTPStatus.UNAUTHORIZED)
        return view(request, *args, **kwargs)

    return wrapper


def _json_error(message: str, status: int = HTTPStatus.BAD_REQUEST) -> JsonResponse:
    """Вернуть JSON-ответ с ошибкой."""
    return JsonResponse({"status": "error", "message": message}, status=status)


def _get_request_data(request) -> dict:
    """Разобрать тело запроса: JSON или обычная форма."""
    content_type = request.content_type or ""
    if "application/json" in content_type:
        try:
            data = json.loads(request.body or b"{}")
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    return request.POST.dict()


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ProjectListView(ListView):
    """Главная страница — список проектов с фильтром по навыкам."""

    model = Project
    template_name = "projects/project_list.html"
    context_object_name = "projects"
    paginate_by = PAGINATE_BY

    def get_queryset(self) -> QuerySet:
        """Проекты от новых к старым, при необходимости — по навыку."""
        queryset = Project.objects.select_related("owner").prefetch_related("participants")
        skill_name = self.request.GET.get("skill", "").strip()

        if skill_name:
            queryset = queryset.filter(skills__name__iexact=skill_name)

        return queryset.order_by("-created_at", "-id")

    def get_context_data(self, **kwargs):
        """Передать навыки для панели фильтра и текущий фильтр."""
        context = super().get_context_data(**kwargs)
        skill_name = self.request.GET.get("skill", "").strip()

        context["all_skills"] = Skill.objects.all()
        context["active_skill"] = None
        if skill_name:
            context["active_skill"] = Skill.objects.filter(name__iexact=skill_name).first()
            if context["active_skill"] is None:
                # Навык мог быть передан строкой, которой ещё нет в базе.
                context["active_skill"] = skill_name
            context["query_prefix"] = f"skill={skill_name}&"

        return context


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ProjectDetailView(DetailView):
    """Страница проекта."""

    model = Project
    template_name = "projects/project-details.html"
    context_object_name = "project"

    def get_queryset(self) -> QuerySet:
        """Подгрузить связанные объекты одним набором запросов."""
        return Project.objects.select_related("owner").prefetch_related("participants", "skills")


class ProjectCreateView(LoginRequiredMixin, CreateView):
    """Создание проекта."""

    model = Project
    form_class = ProjectForm
    template_name = "projects/create-project.html"

    def get_context_data(self, **kwargs):
        """Сообщить шаблону, что это создание, а не редактирование."""
        context = super().get_context_data(**kwargs)
        context["is_edit"] = False
        return context

    def form_valid(self, form):
        """Назначить автора и добавить его в участники проекта."""
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        self.object.participants.add(self.request.user)
        return response

    def get_success_url(self):
        """Переадресовать на страницу созданного проекта."""
        return reverse("projects:detail", kwargs={"pk": self.object.pk})


class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    """Редактирование проекта (только автором)."""

    model = Project
    form_class = ProjectForm
    template_name = "projects/create-project.html"

    def get_queryset(self) -> QuerySet:
        """Пользователь может редактировать только свои проекты."""
        return Project.objects.filter(owner=self.request.user)

    def get_context_data(self, **kwargs):
        """Сообщить шаблону, что это редактирование."""
        context = super().get_context_data(**kwargs)
        context["is_edit"] = True
        context["is_edit_mode"] = True
        return context

    def get_success_url(self):
        """Переадресовать на страницу проекта."""
        return reverse("projects:detail", kwargs={"pk": self.object.pk})


@login_required_json
@require_POST
def complete_project(request, pk: int) -> JsonResponse:
    """Закрыть проект по запросу его автора."""
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return _json_error("Проект не найден.", status=HTTPStatus.NOT_FOUND)

    if project.owner_id != request.user.id:
        return _json_error("Завершить проект может только его автор.", status=HTTPStatus.FORBIDDEN)

    if not project.is_open:
        return _json_error("Проект уже завершён.", status=HTTPStatus.BAD_REQUEST)

    project.complete()
    return JsonResponse({"status": "ok", "project_status": project.status})


@login_required_json
@require_POST
def toggle_participate(request, pk: int) -> JsonResponse:
    """Добавить пользователя в участники проекта или убрать его оттуда."""
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return _json_error("Проект не найден.", status=HTTPStatus.NOT_FOUND)

    if project.owner_id == request.user.id:
        return _json_error(
            "Автор проекта уже является его участником.", status=HTTPStatus.FORBIDDEN
        )

    is_participant = project.participants.filter(pk=request.user.pk).exists()

    if is_participant:
        project.participants.remove(request.user)
    else:
        project.participants.add(request.user)

    return JsonResponse(
        {
            "status": "ok",
            "participant": not is_participant,
            "participants_count": project.participants.count(),
        }
    )


@require_GET
def skills_autocomplete(request):
    """Подсказки навыков по началу названия (до 10 штук, по алфавиту)."""
    query = request.GET.get("q", "").strip()

    skills = Skill.objects.all()
    if query:
        skills = skills.filter(name__istartswith=query)

    data = list(skills.order_by("name").values("id", "name")[:SKILLS_SUGGESTIONS_LIMIT])
    return JsonResponse(data, safe=False)


@login_required_json
@require_POST
def add_project_skill(request, pk: int) -> JsonResponse:
    """Добавить проекту навык — существующий или новый."""
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return _json_error("Проект не найден.", status=HTTPStatus.NOT_FOUND)

    if project.owner_id != request.user.id:
        return _json_error(
            "Управлять навыками может только автор проекта.", status=HTTPStatus.FORBIDDEN
        )

    data = _get_request_data(request)
    skill_id = data.get("skill_id")
    name = (data.get("name") or "").strip()

    created = False

    if skill_id:
        skill = Skill.objects.filter(pk=skill_id).first()
        if skill is None:
            return _json_error("Навык не найден.", status=HTTPStatus.NOT_FOUND)
    elif name:
        skill = Skill.objects.filter(name__iexact=name).first()
        if skill is None:
            skill = Skill.objects.create(name=name)
            created = True
    else:
        return _json_error("Не передан skill_id или name.")

    added = False
    if not project.skills.filter(pk=skill.pk).exists():
        project.skills.add(skill)
        added = True

    return JsonResponse(
        {
            "status": "ok",
            "skill_id": skill.pk,
            "id": skill.pk,
            "name": skill.name,
            "created": created,
            "added": added,
        }
    )


@login_required_json
@require_POST
def remove_project_skill(request, pk: int, skill_id: int) -> JsonResponse:
    """Убрать навык из необходимых навыков проекта."""
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return _json_error("Проект не найден.", status=HTTPStatus.NOT_FOUND)

    if project.owner_id != request.user.id:
        return _json_error(
            "Управлять навыками может только автор проекта.", status=HTTPStatus.FORBIDDEN
        )

    skill = project.skills.filter(pk=skill_id).first()
    if skill is None:
        return _json_error("Этот навык не добавлен в проект.", status=HTTPStatus.NOT_FOUND)

    project.skills.remove(skill)
    return JsonResponse({"status": "ok", "removed": True, "skill_id": skill_id})


def project_list_redirect(request):
    """Корень сайта и старые адреса ведут на главную страницу."""
    return redirect("projects:list")
