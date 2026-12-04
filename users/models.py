"""Модели приложения ``users``."""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from users.utils import generate_avatar
from users.validators import normalize_phone, validate_github_url, validate_phone


class UserManager(BaseUserManager):
    """Менеджер пользователей, где идентификатор — email."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Email обязателен для создания пользователя")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Создать обычного пользователя."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """Создать администратора."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("У суперпользователя is_staff должен быть True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("У суперпользователя is_superuser должен быть True")

        # Администратор создаётся из консоли, поэтому имя и телефон
        # могут быть не переданы — подставляем значения по умолчанию.
        extra_fields.setdefault("name", "Admin")
        extra_fields.setdefault("surname", "TeamFinder")

        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Пользователь платформы TeamFinder."""

    email = models.EmailField("Email", unique=True)
    name = models.CharField("Имя", max_length=124)
    surname = models.CharField("Фамилия", max_length=124)
    avatar = models.ImageField("Аватар", upload_to="avatars/")
    phone = models.CharField(
        "Телефон",
        max_length=12,
        unique=True,
        null=True,
        blank=True,
        validators=[validate_phone],
        help_text="Формат: 8XXXXXXXXXX или +7XXXXXXXXXX",
    )
    github_url = models.URLField(
        "Ссылка на GitHub",
        blank=True,
        validators=[validate_github_url],
    )
    about = models.TextField("О себе", max_length=256, blank=True)
    is_active = models.BooleanField("Активный", default=True)
    is_staff = models.BooleanField("Администратор", default=False)
    date_joined = models.DateTimeField("Дата регистрации", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "surname"]

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.name} {self.surname}".strip() or self.email

    @property
    def full_name(self) -> str:
        """Имя и фамилия одной строкой."""
        return f"{self.name} {self.surname}".strip()

    def save(self, *args, **kwargs):
        """Нормализовать телефон и сгенерировать аватар при первом сохранении."""
        if self.phone:
            self.phone = normalize_phone(self.phone)

        avatar_is_empty = not self.avatar or not self.avatar.name
        old_avatar_name = None

        if self.pk:
            old_avatar_name = (
                User.objects.filter(pk=self.pk).values_list("avatar", flat=True).first()
            )

        if avatar_is_empty:
            content, filename = generate_avatar(self.name)
            self.avatar.save(filename, content, save=False)

        super().save(*args, **kwargs)

        if old_avatar_name and old_avatar_name != self.avatar.name:
            self.avatar.storage.delete(old_avatar_name)
