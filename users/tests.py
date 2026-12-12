"""Тесты приложения ``users``."""

import io
import shutil
import tempfile
from http import HTTPStatus

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from django.test import TestCase, override_settings
from django.urls import reverse

from users.forms import ProfileEditForm
from users.models import User

MEDIA_ROOT = tempfile.mkdtemp()


class TempMediaMixin:
    """Не оставлять файлы аватаров после тестов."""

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


class UserModelTests(TempMediaMixin, TestCase):
    """Проверки модели пользователя."""

    def test_identifier_is_email(self):
        """Идентификатором пользователя выступает email."""
        self.assertEqual(User.USERNAME_FIELD, "email")

    def test_create_user_generates_avatar(self):
        """При создании пользователя аватар генерируется автоматически."""
        user = User.objects.create_user(
            email="ivan@example.com",
            password="strong-password",
            name="Иван",
            surname="Петров",
        )
        self.assertTrue(user.avatar)
        self.assertTrue(user.avatar.name.startswith("avatars/"))
        self.assertTrue(user.avatar.name.endswith(".png"))
        self.assertTrue(user.check_password("strong-password"))

    def test_phone_is_normalized(self):
        """Номер вида 8XXXXXXXXXX приводится к +7XXXXXXXXXX."""
        user = User.objects.create_user(
            email="phone@example.com",
            password="strong-password",
            name="Ольга",
            surname="Соколова",
            phone="89161234567",
        )
        self.assertEqual(user.phone, "+79161234567")

    def test_full_name(self):
        """Свойство full_name склеивает имя и фамилию."""
        user = User.objects.create_user(
            email="name@example.com",
            password="strong-password",
            name="Мария",
            surname="Иванова",
        )
        self.assertEqual(user.full_name, "Мария Иванова")


class RegistrationTests(TempMediaMixin, TestCase):
    """Регистрация пользователя."""

    def setUp(self):
        self.url = reverse("users:register")

    def test_register_page(self):
        """GET отдаёт форму регистрации."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Регистрация")

    def test_register_success(self):
        """Успешная регистрация создаёт пользователя и ведёт на страницу входа."""
        response = self.client.post(
            self.url,
            {
                "name": "Анна",
                "surname": "Смирнова",
                "email": "anna@example.com",
                "password": "strong-password",
            },
        )
        self.assertRedirects(response, reverse("users:login"))
        user = User.objects.get(email="anna@example.com")
        self.assertEqual(user.name, "Анна")
        self.assertTrue(user.check_password("strong-password"))

    def test_register_duplicate_email(self):
        """Повторная регистрация с тем же email отклоняется."""
        User.objects.create_user(
            email="dup@example.com",
            password="strong-password",
            name="Дмитрий",
            surname="Ковалёв",
        )
        response = self.client.post(
            self.url,
            {
                "name": "Дмитрий",
                "surname": "Ковалёв",
                "email": "dup@example.com",
                "password": "strong-password",
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(User.objects.filter(email="dup@example.com").count(), 1)

    def test_register_invalid_email(self):
        """Некорректный email не проходит валидацию."""
        response = self.client.post(
            self.url,
            {
                "name": "Игорь",
                "surname": "Волков",
                "email": "not-an-email",
                "password": "strong-password",
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(User.objects.filter(name="Игорь").exists())


class LoginLogoutTests(TempMediaMixin, TestCase):
    """Вход и выход."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="login@example.com",
            password="strong-password",
            name="Алексей",
            surname="Петров",
        )

    def test_login_success(self):
        """Вход по email и паролю перенаправляет на главную страницу."""
        response = self.client.post(
            reverse("users:login"),
            {"email": "login@example.com", "password": "strong-password"},
        )
        self.assertRedirects(response, reverse("projects:list"))
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_login_wrong_password(self):
        """Неверный пароль даёт ошибку формы."""
        response = self.client.post(
            reverse("users:login"),
            {"email": "login@example.com", "password": "wrong"},
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Неверный email или пароль")
        self.assertFalse(self.client.session.get("_auth_user_id"))

    def test_logout(self):
        """Выход разлогинивает пользователя и ведёт на главную."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("users:logout"))
        self.assertRedirects(response, reverse("projects:list"))
        self.assertFalse(self.client.session.get("_auth_user_id"))


class ProfileEditTests(TempMediaMixin, TestCase):
    """Редактирование профиля."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="profile@example.com",
            password="strong-password",
            name="Ольга",
            surname="Соколова",
            phone="+79161112233",
        )
        self.other = User.objects.create_user(
            email="other@example.com",
            password="strong-password",
            name="Пётр",
            surname="Сидоров",
            phone="+79162223344",
        )
        self.client.force_login(self.user)

    def test_edit_page_requires_login(self):
        """Анонимного пользователя перенаправляет на вход."""
        self.client.logout()
        response = self.client.get(reverse("users:edit_profile"))
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertIn(reverse("users:login"), response["Location"])

    def test_edit_page_prefilled(self):
        """Форма предзаполнена текущими данными."""
        response = self.client.get(reverse("users:edit_profile"))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Соколова")

    def test_edit_saves_changes(self):
        """Изменения сохраняются и пользователь попадает в свой профиль."""
        response = self.client.post(
            reverse("users:edit_profile"),
            {
                "name": "Ольга",
                "surname": "Соколова-Новак",
                "about": "Дизайнер интерфейсов",
                "phone": "89163334455",
                "github_url": "https://github.com/olga",
            },
        )
        self.assertRedirects(response, reverse("users:detail", args=[self.user.pk]))
        self.user.refresh_from_db()
        self.assertEqual(self.user.surname, "Соколова-Новак")
        self.assertEqual(self.user.phone, "+79163334455")
        self.assertEqual(self.user.about, "Дизайнер интерфейсов")

    def test_phone_duplicate(self):
        """Телефон другого пользователя (даже в другом формате) не принимается."""
        form = ProfileEditForm(
            data={
                "name": "Ольга",
                "surname": "Соколова",
                "phone": "89162223344",
                "github_url": "",
                "about": "",
            },
            instance=self.user,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)

    def test_phone_invalid_format(self):
        """Некорректный формат телефона отклоняется."""
        for phone in ["12345", "+7916", "7916123456", "+7 916 123-45-67-8"]:
            form = ProfileEditForm(
                data={
                    "name": "Ольга",
                    "surname": "Соколова",
                    "phone": phone,
                    "github_url": "",
                    "about": "",
                },
                instance=self.user,
            )
            self.assertFalse(form.is_valid(), msg=f"Телефон {phone} не должен проходить")

    def test_github_url_must_be_github(self):
        """Ссылка должна вести именно на GitHub."""
        form = ProfileEditForm(
            data={
                "name": "Ольга",
                "surname": "Соколова",
                "phone": "+79161112233",
                "github_url": "https://gitlab.com/olga",
                "about": "",
            },
            instance=self.user,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("github_url", form.errors)

    def test_github_url_invalid_url(self):
        """Невалидная ссылка отклоняется."""
        form = ProfileEditForm(
            data={
                "name": "Ольга",
                "surname": "Соколова",
                "phone": "+79161112233",
                "github_url": "not a url",
                "about": "",
            },
            instance=self.user,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("github_url", form.errors)

    def test_avatar_can_be_replaced(self):
        """Новый аватар сохраняется в профиле."""
        buffer = io.BytesIO()
        Image.new("RGB", (16, 16), (10, 20, 30)).save(buffer, format="PNG")
        image = SimpleUploadedFile(
            "avatar.png",
            buffer.getvalue(),
            content_type="image/png",
        )
        old_name = self.user.avatar.name
        response = self.client.post(
            reverse("users:edit_profile"),
            {
                "name": "Ольга",
                "surname": "Соколова",
                "phone": "+79161112233",
                "github_url": "",
                "about": "",
                "avatar": image,
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.avatar.name, old_name)


class PasswordChangeTests(TempMediaMixin, TestCase):
    """Смена пароля."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="pass@example.com",
            password="old-password-123",
            name="Игорь",
            surname="Волков",
        )

    def test_requires_login(self):
        """Страница доступна только авторизованным."""
        response = self.client.get(reverse("users:change_password"))
        self.assertEqual(response.status_code, HTTPStatus.FOUND)

    def test_change_password_success(self):
        """Пароль меняется, сессия сохраняется."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("users:change_password"),
            {
                "old_password": "old-password-123",
                "new_password1": "brand-new-password-456",
                "new_password2": "brand-new-password-456",
            },
        )
        self.assertRedirects(response, reverse("users:detail", args=[self.user.pk]))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("brand-new-password-456"))

    def test_change_password_wrong_old(self):
        """Неверный текущий пароль отклоняется."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("users:change_password"),
            {
                "old_password": "wrong",
                "new_password1": "brand-new-password-456",
                "new_password2": "brand-new-password-456",
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-password-123"))


class UserListAndDetailTests(TempMediaMixin, TestCase):
    """Список пользователей и страница профиля."""

    def setUp(self):
        self.users = [
            User.objects.create_user(
                email=f"user{index}@example.com",
                password="strong-password",
                name=f"Имя{index}",
                surname=f"Фамилия{index}",
            )
            for index in range(15)
        ]

    def test_list_page(self):
        """Открывается список участников."""
        response = self.client.get(reverse("users:list"))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Участники платформы")

    def test_list_pagination(self):
        """На странице 12 пользователей."""
        response = self.client.get(reverse("users:list"))
        self.assertEqual(len(response.context["page_obj"].object_list), 12)
        self.assertTrue(response.context["page_obj"].has_next())

        second = self.client.get(reverse("users:list"), {"page": 2})
        self.assertEqual(len(second.context["page_obj"].object_list), 3)

    def test_detail_page_shows_profile(self):
        """Страница профиля отдаёт данные пользователя."""
        user = self.users[0]
        response = self.client.get(reverse("users:detail", args=[user.pk]))
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, user.email)
        self.assertContains(response, user.surname)


class AdminTests(TempMediaMixin, TestCase):
    """Админ-панель: управление пользователями и проектами."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            password="strong-password",
        )
        self.client.force_login(self.admin)

    def test_admin_pages_available(self):
        """Основные страницы админки открываются."""
        urls = [
            "/admin/",
            "/admin/users/user/",
            "/admin/users/user/add/",
            "/admin/projects/project/",
            "/admin/projects/project/add/",
            "/admin/projects/skill/",
            "/admin/projects/skill/add/",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, HTTPStatus.OK)

    def test_admin_creates_user(self):
        """Администратор создаёт пользователя через админку."""
        response = self.client.post(
            "/admin/users/user/add/",
            {
                "email": "created-by-admin@example.com",
                "name": "Новый",
                "surname": "Пользователь",
                "password1": "strong-password",
                "password2": "strong-password",
                "is_active": "on",
                "_save": "Сохранить",
            },
        )
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        user = User.objects.get(email="created-by-admin@example.com")
        self.assertTrue(user.check_password("strong-password"))
        self.assertTrue(user.avatar)
