"""Формы приложения ``users``."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import ValidationError

from users.models import User
from users.validators import (
    PHONE_FORMAT_ERROR,
    normalize_phone,
    validate_github_url,
    validate_phone,
)

INPUT_CLASS = "form-input"


class RegisterForm(forms.ModelForm):
    """Форма регистрации: имя, фамилия, email и пароль."""

    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ["name", "surname", "email"]
        labels = {
            "name": "Имя",
            "surname": "Фамилия",
            "email": "Email",
        }

    def clean_email(self):
        """Email должен быть уникальным."""
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Пользователь с таким email уже зарегистрирован.")
        return email

    def save(self, commit=True):
        """Создать пользователя с захешированным паролем."""
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    """Форма входа по email и паролю."""

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": "Неверный email или пароль",
        "inactive": "Неверный email или пароль",
    }

    def __init__(self, request=None, *args, **kwargs):
        """Сохранить запрос — он нужен для ``authenticate``."""
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        """Проверить email и пароль, сохранив пользователя в форме."""
        email = self.cleaned_data.get("email")
        password = self.cleaned_data.get("password")

        if email and password:
            self.user_cache = authenticate(
                self.request,
                username=email,
                password=password,
            )
            if self.user_cache is None:
                raise ValidationError(
                    self.error_messages["invalid_login"],
                    code="invalid_login",
                )
            if not self.user_cache.is_active:
                raise ValidationError(
                    self.error_messages["inactive"],
                    code="inactive",
                )

        return self.cleaned_data

    def get_user(self):
        """Вернуть аутентифицированного пользователя."""
        return self.user_cache


class ProfileEditForm(forms.ModelForm):
    """Форма редактирования профиля."""

    class Meta:
        model = User
        fields = ["name", "surname", "avatar", "about", "phone", "github_url"]
        widgets = {
            "about": forms.Textarea(attrs={"rows": 4}),
            "avatar": forms.ClearableFileInput(attrs={"accept": "image/*"}),
            "phone": forms.TextInput(attrs={"placeholder": "+7XXXXXXXXXX"}),
            "github_url": forms.URLInput(attrs={"placeholder": "https://github.com/username"}),
        }

    def clean_phone(self):
        """Привести телефон к формату +7XXXXXXXXXX и проверить уникальность."""
        raw = self.cleaned_data.get("phone") or ""
        if not raw:
            return None

        phone = normalize_phone(raw)

        try:
            validate_phone(phone)
        except ValidationError:
            raise ValidationError(PHONE_FORMAT_ERROR)

        queryset = User.objects.filter(phone=phone)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise ValidationError("Этот номер телефона уже используется другим пользователем.")

        return phone

    def clean_github_url(self):
        """Проверить, что ссылка ведёт на GitHub."""
        url = (self.cleaned_data.get("github_url") or "").strip()
        if url:
            validate_github_url(url)
        return url


class UserPasswordChangeForm(PasswordChangeForm):
    """Форма смены пароля с полями old_password, new_password1, new_password2."""

    old_password = forms.CharField(
        label="Текущий пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    new_password1 = forms.CharField(
        label="Новый пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="Подтверждение нового пароля",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
