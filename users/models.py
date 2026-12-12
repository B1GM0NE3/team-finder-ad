"""Модели приложения ``users``."""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from users.managers import UserManager
from users.utils import generate_avatar
from users.validators import normalize_phone, validate_github_url, validate_phone

USER_NAME_MAX_LENGTH = 124

USER_SURNAME_MAX_LENGTH = 124

USER_PHONE_MAX_LENGTH = 12

USER_ABOUT_MAX_LENGTH = 256


class User(AbstractBaseUser, PermissionsMixin):
    """Пользователь платформы TeamFinder."""

    email = models.EmailField("Email", unique=True)
    name = models.CharField("Имя", max_length=USER_NAME_MAX_LENGTH)
    surname = models.CharField("Фамилия", max_length=USER_SURNAME_MAX_LENGTH)
    avatar = models.ImageField("Аватар", upload_to="avatars/")
    phone = models.CharField(
        "Телефон",
        max_length=USER_PHONE_MAX_LENGTH,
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
    about = models.TextField("О себе", max_length=USER_ABOUT_MAX_LENGTH, blank=True)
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
