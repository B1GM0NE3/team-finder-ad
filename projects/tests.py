"""Тесты приложения ``projects``, включая навыки проекта (вариант 3)."""

import json
import shutil
import tempfile
from http import HTTPStatus

from django.test import TestCase, override_settings
from django.urls import reverse

from projects.models import Project, Skill
from users.models import User

MEDIA_ROOT = tempfile.mkdtemp()

PROJECTS_PAGE_SIZE = 12

PROJECTS_PAGINATION_COUNT = 14

PROJECTS_SECOND_PAGE_COUNT = 3

SKILLS_AUTOCOMPLETE_LIMIT = 10

SKILLS_AUTOCOMPLETE_COUNT = 15


class BaseProjectTestCase(TestCase):
    """Общая подготовка: два пользователя и проект."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._override = override_settings(MEDIA_ROOT=MEDIA_ROOT)
        cls._override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="strong-password",
            name="Анна",
            surname="Смирнова",
        )
        self.other = User.objects.create_user(
            email="other@example.com",
            password="strong-password",
            name="Дмитрий",
            surname="Ковалёв",
        )
        self.project = Project.objects.create(
            name="Тестовый проект",
            description="Описание тестового проекта",
            owner=self.owner,
        )
        self.project.participants.add(self.owner)

    def post_json(self, url, payload=None):
        """Отправить POST с JSON-телом."""
        return self.client.post(
            url,
            data=json.dumps(payload or {}),
            content_type="application/json",
        )


class ProjectModelTests(BaseProjectTestCase):
    """Модель проекта."""

    def test_relations_names(self):
        """Связи доступны по именам из задания."""
        self.assertIn(self.project, self.owner.owned_projects.all())
        self.assertIn(self.project, self.owner.participated_projects.all())

    def test_default_status_is_open(self):
        """По умолчанию проект открыт."""
        self.assertEqual(self.project.status, Project.STATUS_OPEN)

    def test_skill_related_name(self):
        """У навыка есть список проектов, которым он необходим."""
        skill = Skill.objects.create(name="Python")
        self.project.skills.add(skill)
        self.assertIn(self.project, skill.projects.all())


class ProjectListTests(BaseProjectTestCase):
    """Главная страница со списком проектов."""

    def test_root_redirects_to_list(self):
        """Корень сайта ведёт на список проектов."""
        response = self.client.get("/")
        self.assertRedirects(response, reverse("projects:list"))

    def test_sorted_newest_first(self):
        """Проекты отсортированы от новых к старым."""
        older = Project.objects.create(name="Старый", owner=self.owner)
        Project.objects.filter(pk=older.pk).update(created_at="2020-01-01T00:00:00Z")
        response = self.client.get(reverse("projects:list"))
        projects = list(response.context["page_obj"].object_list)
        self.assertEqual(projects[0], self.project)

    def test_pagination_twelve(self):
        """На странице 12 проектов."""
        for index in range(14):
            Project.objects.create(name=f"Проект {index}", owner=self.owner)
        response = self.client.get(reverse("projects:list"))
        self.assertEqual(len(response.context["page_obj"].object_list), PROJECTS_PAGE_SIZE)
        self.assertTrue(response.context["page_obj"].has_next())

        second = self.client.get(reverse("projects:list"), {"page": 2})
        self.assertEqual(len(second.context["page_obj"].object_list), PROJECTS_SECOND_PAGE_COUNT)

    def test_card_contains_owner_and_date(self):
        """Карточка проекта содержит автора, название и дату."""
        response = self.client.get(reverse("projects:list"))
        self.assertContains(response, self.project.name)
        self.assertContains(response, "Смирнова")

    def test_skill_filter(self):
        """Фильтр ?skill= оставляет только проекты с этим навыком."""
        django = Skill.objects.create(name="Django")
        react = Skill.objects.create(name="React")
        self.project.skills.add(django)

        another = Project.objects.create(name="Фронтенд", owner=self.other)
        another.skills.add(react)

        response = self.client.get(reverse("projects:list"), {"skill": "Django"})
        projects = list(response.context["page_obj"].object_list)
        self.assertEqual(projects, [self.project])
        self.assertEqual(response.context["active_skill"], django)
        self.assertIn(django, response.context["all_skills"])
        self.assertContains(response, "Сбросить")

    def test_skill_filter_unknown(self):
        """Фильтр по несуществующему навыку даёт пустой список."""
        response = self.client.get(reverse("projects:list"), {"skill": "Cobol"})
        self.assertEqual(list(response.context["page_obj"].object_list), [])

    def test_skill_filter_keeps_query_in_pagination(self):
        """При фильтре пагинация сохраняет параметр skill."""
        skill = Skill.objects.create(name="Python")
        for index in range(PROJECTS_PAGINATION_COUNT):
            project = Project.objects.create(name=f"Проект {index}", owner=self.owner)
            project.skills.add(skill)

        response = self.client.get(reverse("projects:list"), {"skill": "Python"})
        self.assertEqual(response.context["query_prefix"], "skill=Python&")


class ProjectDetailTests(BaseProjectTestCase):
    """Страница проекта."""

    def test_detail_page(self):
        """Страница проекта отдаёт данные проекта."""
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, self.project.name)
        self.assertContains(response, "Участники проекта")

    def test_owner_sees_controls(self):
        """Автор видит кнопки редактирования и завершения проекта."""
        self.client.force_login(self.owner)
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertContains(response, "Завершить проект")
        self.assertContains(response, "Редактировать")

    def test_guest_sees_no_controls(self):
        """Гость не видит кнопок управления."""
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertNotContains(response, "Завершить проект")


class ProjectCreateEditTests(BaseProjectTestCase):
    """Создание и редактирование проекта."""

    def test_create_requires_login(self):
        """Создавать проекты может только авторизованный пользователь."""
        response = self.client.get(reverse("projects:create"))
        self.assertEqual(response.status_code, HTTPStatus.FOUND)

    def test_create_project(self):
        """Автор и участники проставляются автоматически."""
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("projects:create"),
            {
                "name": "Новый проект",
                "description": "Описание",
                "github_url": "https://github.com/other/new",
                "status": Project.STATUS_OPEN,
            },
        )
        project = Project.objects.get(name="Новый проект")
        self.assertRedirects(response, reverse("projects:detail", args=[project.pk]))
        self.assertEqual(project.owner, self.other)
        self.assertIn(self.other, project.participants.all())

    def test_create_invalid_github(self):
        """Ссылка не на GitHub отклоняется."""
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("projects:create"),
            {
                "name": "Проект",
                "description": "Описание",
                "github_url": "https://example.com/repo",
                "status": Project.STATUS_OPEN,
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(Project.objects.filter(name="Проект").exists())

    def test_create_requires_name(self):
        """Название обязательно."""
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("projects:create"),
            {"name": "", "description": "Без названия", "status": Project.STATUS_OPEN},
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(Project.objects.filter(description="Без названия").exists())

    def test_edit_page_prefilled(self):
        """При редактировании поля заполнены текущими значениями."""
        self.client.force_login(self.owner)
        response = self.client.get(reverse("projects:edit", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, self.project.name)

    def test_edit_updates_project(self):
        """Автор может изменить проект."""
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("projects:edit", args=[self.project.pk]),
            {
                "name": "Обновлённый проект",
                "description": "Новое описание",
                "github_url": "",
                "status": Project.STATUS_CLOSED,
            },
        )
        self.assertRedirects(response, reverse("projects:detail", args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Обновлённый проект")
        self.assertEqual(self.project.status, Project.STATUS_CLOSED)

    def test_other_user_cannot_edit(self):
        """Чужой проект редактировать нельзя."""
        self.client.force_login(self.other)
        response = self.client.get(reverse("projects:edit", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)


class ProjectActionsTests(BaseProjectTestCase):
    """Завершение проекта и участие в нём."""

    def test_complete_project(self):
        """Автор закрывает проект."""
        self.client.force_login(self.owner)
        response = self.post_json(reverse("projects:complete", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.json(), {"status": "ok", "project_status": "closed"})
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.STATUS_CLOSED)

    def test_complete_only_owner(self):
        """Чужой пользователь не может завершить проект."""
        self.client.force_login(self.other)
        response = self.post_json(reverse("projects:complete", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.STATUS_OPEN)

    def test_complete_requires_auth(self):
        """Гость получает 401."""
        response = self.post_json(reverse("projects:complete", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.UNAUTHORIZED)

    def test_complete_get_not_allowed(self):
        """Завершение доступно только по POST."""
        self.client.force_login(self.owner)
        response = self.client.get(reverse("projects:complete", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.METHOD_NOT_ALLOWED)

    def test_toggle_participate(self):
        """Участие включается и выключается."""
        self.client.force_login(self.other)
        url = reverse("projects:toggle_participate", args=[self.project.pk])

        first = self.post_json(url)
        self.assertEqual(first.json()["participant"], True)
        self.assertIn(self.other, self.project.participants.all())

        second = self.post_json(url)
        self.assertEqual(second.json()["participant"], False)
        self.assertNotIn(self.other, self.project.participants.all())

    def test_toggle_participate_requires_auth(self):
        """Гость не может откликаться на проект."""
        response = self.post_json(reverse("projects:toggle_participate", args=[self.project.pk]))
        self.assertEqual(response.status_code, HTTPStatus.UNAUTHORIZED)


class SkillsAutocompleteTests(BaseProjectTestCase):
    """Автодополнение навыков."""

    def setUp(self):
        super().setUp()
        Skill.objects.bulk_create(
            [
                Skill(name=f"Skill {chr(ord('a') + index)}")
                for index in range(SKILLS_AUTOCOMPLETE_COUNT)
            ]
        )

    def test_returns_at_most_ten(self):
        """Возвращается не более 10 навыков."""
        response = self.client.get(reverse("projects:skills_autocomplete"), {"q": "Skill"})
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertEqual(len(data), SKILLS_AUTOCOMPLETE_LIMIT)

    def test_sorted_alphabetically(self):
        """Подсказки отсортированы по алфавиту."""
        response = self.client.get(reverse("projects:skills_autocomplete"), {"q": "Skill"})
        names = [item["name"] for item in response.json()]
        self.assertEqual(names, sorted(names))

    def test_starts_with_query(self):
        """Отбираются навыки, начинающиеся с введённой строки."""
        Skill.objects.create(name="Python")
        Skill.objects.create(name="Django")
        Skill.objects.create(name="MicroPython")

        response = self.client.get(reverse("projects:skills_autocomplete"), {"q": "Py"})
        python = Skill.objects.get(name="Python")
        self.assertEqual(response.json(), [{"id": python.pk, "name": "Python"}])

    def test_empty_query_returns_ten(self):
        """Пустой запрос тоже отдаёт первые 10 навыков."""
        response = self.client.get(reverse("projects:skills_autocomplete"))
        self.assertEqual(len(response.json()), SKILLS_AUTOCOMPLETE_LIMIT)


class ProjectSkillsAddRemoveTests(BaseProjectTestCase):
    """Добавление и удаление навыков проекта (вариант 3)."""

    def setUp(self):
        super().setUp()
        self.python = Skill.objects.create(name="Python")
        self.add_url = reverse("projects:add_skill", args=[self.project.pk])

    def test_add_existing_skill_by_id(self):
        """Навык из базы добавляется по id."""
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {"skill_id": self.python.pk})
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertEqual(data["skill_id"], self.python.pk)
        self.assertFalse(data["created"])
        self.assertTrue(data["added"])
        self.assertIn(self.python, self.project.skills.all())

    def test_add_new_skill_by_name(self):
        """Новый навык создаётся и связывается с проектом."""
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {"name": "FastAPI"})
        data = response.json()
        self.assertTrue(data["created"])
        self.assertTrue(data["added"])
        self.assertTrue(Skill.objects.filter(name="FastAPI").exists())
        self.assertEqual(
            self.project.skills.filter(name="FastAPI").count(),
            1,
        )

    def test_add_existing_skill_by_name_is_not_duplicated(self):
        """Навык, который уже есть в базе, не создаётся повторно."""
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {"name": "python"})
        data = response.json()
        self.assertFalse(data["created"])
        self.assertEqual(data["skill_id"], self.python.pk)
        self.assertEqual(Skill.objects.filter(name__iexact="python").count(), 1)

    def test_add_duplicate_skill_to_project(self):
        """Повторное добавление уже имеющегося навыка не создаёт связь."""
        self.project.skills.add(self.python)
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {"skill_id": self.python.pk})
        data = response.json()
        self.assertFalse(data["added"])
        self.assertEqual(self.project.skills.filter(pk=self.python.pk).count(), 1)

    def test_add_skill_unknown_id(self):
        """Несуществующий skill_id даёт 404."""
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {"skill_id": 999999})
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)

    def test_add_skill_empty_payload(self):
        """Без skill_id и name вернуть ошибку."""
        self.client.force_login(self.owner)
        response = self.post_json(self.add_url, {})
        self.assertEqual(response.status_code, HTTPStatus.BAD_REQUEST)

    def test_only_owner_can_add_skill(self):
        """Навыки добавляет только автор проекта."""
        self.client.force_login(self.other)
        response = self.post_json(self.add_url, {"skill_id": self.python.pk})
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertNotIn(self.python, self.project.skills.all())

    def test_guest_cannot_add_skill(self):
        """Гость получает 401."""
        response = self.post_json(self.add_url, {"skill_id": self.python.pk})
        self.assertEqual(response.status_code, HTTPStatus.UNAUTHORIZED)

    def test_remove_skill(self):
        """Навык убирается из проекта, но остаётся в базе."""
        self.project.skills.add(self.python)
        self.client.force_login(self.owner)
        response = self.post_json(
            reverse("projects:remove_skill", args=[self.project.pk, self.python.pk])
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertNotIn(self.python, self.project.skills.all())
        self.assertTrue(Skill.objects.filter(pk=self.python.pk).exists())

    def test_remove_skill_not_in_project(self):
        """Удаление навыка, которого нет в проекте, даёт 404."""
        self.client.force_login(self.owner)
        response = self.post_json(
            reverse("projects:remove_skill", args=[self.project.pk, self.python.pk])
        )
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)

    def test_only_owner_can_remove_skill(self):
        """Удалять навыки может только автор проекта."""
        self.project.skills.add(self.python)
        self.client.force_login(self.other)
        response = self.post_json(
            reverse("projects:remove_skill", args=[self.project.pk, self.python.pk])
        )
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertIn(self.python, self.project.skills.all())

    def test_skills_block_visible_on_detail_page(self):
        """Блок «Необходимые навыки» отображается на странице проекта."""
        self.project.skills.add(self.python)
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertContains(response, "Необходимые навыки")
        self.assertContains(response, "Python")

    def test_owner_sees_add_skill_button(self):
        """Кнопка добавления навыка видна только автору."""
        self.client.force_login(self.owner)
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertContains(response, "Добавить навык")

        self.client.force_login(self.other)
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertNotContains(response, "Добавить навык")
