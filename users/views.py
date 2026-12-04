"""Представления приложения ``users``."""

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import DetailView, ListView
from django.views.generic.edit import FormView

from users.forms import LoginForm, ProfileEditForm, RegisterForm, UserPasswordChangeForm
from users.models import User

PAGINATE_BY = 12


class RegisterView(FormView):
    """Регистрация нового пользователя."""

    template_name = "users/register.html"
    form_class = RegisterForm
    success_url = reverse_lazy("users:login")

    def dispatch(self, request, *args, **kwargs):
        """Уже авторизованным пользователям регистрация не нужна."""
        if request.user.is_authenticated:
            return redirect("projects:list")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        """Создать пользователя и переадресовать на страницу входа."""
        user = form.save()
        messages.success(
            self.request,
            f"Аккаунт {user.email} создан. Войдите, чтобы продолжить.",
        )
        return super().form_valid(form)


class UserLoginView(LoginView):
    """Вход по email и паролю."""

    template_name = "users/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        """Авторизовать пользователя и переадресовать на главную страницу."""
        auth_login(self.request, form.get_user())
        return redirect(self.get_success_url())

    def get_success_url(self):
        """Вернуть адрес главной страницы или ``next`` из параметров запроса."""
        return self.get_redirect_url() or reverse("projects:list")


class LogoutView(LoginRequiredMixin, View):
    """Выход из аккаунта по GET-запросу."""

    http_method_names = ["get", "post", "head", "options"]

    def get(self, request, *args, **kwargs):
        """Разлогинить пользователя и вернуть его на главную страницу."""
        auth_logout(request)
        return redirect("projects:list")

    post = get


class UserListView(ListView):
    """Список всех зарегистрированных пользователей."""

    model = User
    template_name = "users/participants.html"
    context_object_name = "participants"
    paginate_by = PAGINATE_BY

    def get_queryset(self):
        """Пользователи, отсортированные от новых к старым."""
        return User.objects.filter(is_active=True).order_by("-date_joined", "-id")


class UserDetailView(DetailView):
    """Публичный профиль пользователя."""

    model = User
    template_name = "users/user-details.html"
    context_object_name = "user"
    queryset = User.objects.prefetch_related("owned_projects__participants")

    def get_context_data(self, **kwargs):
        """Передать владельца профиля для проверок в шаблоне."""
        context = super().get_context_data(**kwargs)
        context["profile_user"] = self.object
        return context


class ProfileEditView(LoginRequiredMixin, FormView):
    """Редактирование собственного профиля."""

    template_name = "users/edit_profile.html"
    form_class = ProfileEditForm

    def get_form_kwargs(self):
        """Заполнить форму текущими данными пользователя."""
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        """Передать пользователя в контекст шаблона."""
        context = super().get_context_data(**kwargs)
        context["user"] = self.request.user
        return context

    def form_valid(self, form):
        """Сохранить изменения и вернуть пользователя в его профиль."""
        form.save()
        messages.success(self.request, "Профиль обновлён.")
        return redirect("users:detail", pk=self.request.user.pk)

    def form_invalid(self, form):
        """Вернуть форму с ошибками."""
        messages.error(self.request, "Проверьте правильность заполнения полей.")
        return super().form_invalid(form)


class UserPasswordChangeView(LoginRequiredMixin, FormView):
    """Смена пароля авторизованным пользователем."""

    template_name = "users/change_password.html"
    form_class = UserPasswordChangeForm

    def get_form_kwargs(self):
        """Форма смены пароля требует объект пользователя."""
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        """Сохранить новый пароль и не разлогинивать пользователя."""
        user = form.save()
        update_session_auth_hash(self.request, user)
        messages.success(self.request, "Пароль изменён.")
        return redirect("users:detail", pk=user.pk)

    def form_invalid(self, form):
        """Вернуть форму с ошибками."""
        return super().form_invalid(form)
