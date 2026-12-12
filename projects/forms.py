"""Формы приложения ``projects``."""

from django import forms
from django.core.exceptions import ValidationError

from projects.models import Project
from users.validators import validate_github_url

DESCRIPTION_TEXTAREA_ROWS = 6

STATUS_LABELS = [
    (Project.STATUS_OPEN, "Открыт"),
    (Project.STATUS_CLOSED, "Закрыт"),
]


class ProjectForm(forms.ModelForm):
    """Форма создания и редактирования проекта."""

    status = forms.ChoiceField(label="Статус", choices=STATUS_LABELS)

    class Meta:
        model = Project
        fields = ["name", "description", "github_url", "status"]
        labels = {
            "name": "Название проекта",
            "description": "Описание проекта",
            "github_url": "Ссылка на GitHub",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": DESCRIPTION_TEXTAREA_ROWS}),
            "github_url": forms.URLInput(attrs={"placeholder": "https://github.com/username/repo"}),
        }

    def clean_github_url(self):
        """Проверить, что ссылка валидна и ведёт на GitHub."""
        url = (self.cleaned_data.get("github_url") or "").strip()
        if url:
            try:
                validate_github_url(url)
            except ValidationError as error:
                raise ValidationError(error.messages)
        return url
