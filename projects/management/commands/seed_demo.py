"""Команда наполнения базы демонстрационными данными.

Запуск::

    python manage.py seed_demo

Команда идемпотентна: пользователи ищутся по email, проекты — по паре
«название + автор», поэтому её можно вызывать повторно.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from projects.models import Project, Skill
from users.models import User

DEMO_PASSWORD = "teamfinder123"

SKILLS = [
    "Python",
    "Django",
    "PostgreSQL",
    "Docker",
    "JavaScript",
    "React",
    "TypeScript",
    "Figma",
    "FastAPI",
    "Kubernetes",
    "UX/UI дизайн",
    "Тестирование",
]

USERS = [
    {
        "email": "anna@teamfinder.ru",
        "name": "Анна",
        "surname": "Смирнова",
        "phone": "+79001112233",
        "github_url": "https://github.com/anna-smirnova",
        "about": "Backend-разработчик на Python. Ищу команду для pet-проекта мечты.",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "email": "dmitry@teamfinder.ru",
        "name": "Дмитрий",
        "surname": "Ковалёв",
        "phone": "+79002223344",
        "github_url": "https://github.com/dmitry-kovalev",
        "about": "Фронтенд-разработчик. React, TypeScript, немного дизайна.",
    },
    {
        "email": "maria@teamfinder.ru",
        "name": "Мария",
        "surname": "Иванова",
        "phone": "+79003334455",
        "github_url": "https://github.com/maria-ivanova",
        "about": "Продакт-менеджер, люблю собирать команды и запускать MVP.",
    },
    {
        "email": "alexey@teamfinder.ru",
        "name": "Алексей",
        "surname": "Петров",
        "phone": "+79004445566",
        "github_url": "https://github.com/alexey-petrov",
        "about": "DevOps-инженер: Docker, Kubernetes, CI/CD.",
    },
    {
        "email": "olga@teamfinder.ru",
        "name": "Ольга",
        "surname": "Соколова",
        "phone": "+79005556677",
        "github_url": "https://github.com/olga-sokolova",
        "about": "UX/UI дизайнер. Делаю интерфейсы понятными и аккуратными.",
    },
    {
        "email": "igor@teamfinder.ru",
        "name": "Игорь",
        "surname": "Волков",
        "phone": "+79006667788",
        "github_url": "https://github.com/igor-volkov",
        "about": "QA-инженер. Автотесты, pytest, немного Python.",
    },
]

PROJECTS = [
    {
        "owner": "anna@teamfinder.ru",
        "name": "Сервис поиска попутчиков",
        "description": (
            "Веб-сервис, который помогает находить попутчиков для поездок между городами. "
            "Пользователи публикуют маршруты, ищут компанию и делят расходы на топливо. "
            "Нужна команда: фронтенд на React и дизайнер интерфейсов."
        ),
        "github_url": "https://github.com/anna-smirnova/carpool-service",
        "status": Project.STATUS_OPEN,
        "skills": ["Python", "Django", "PostgreSQL", "Docker"],
        "participants": ["dmitry@teamfinder.ru", "olga@teamfinder.ru"],
    },
    {
        "owner": "dmitry@teamfinder.ru",
        "name": "Трекер привычек с геймификацией",
        "description": (
            "Мобильное веб-приложение, которое превращает полезные привычки в игру: "
            "уровни, ачивки, командные челленджи. Ищу бэкенд-разработчика и того, "
            "кто разбирается в геймификации."
        ),
        "github_url": "https://github.com/dmitry-kovalev/habit-tracker",
        "status": Project.STATUS_OPEN,
        "skills": ["React", "TypeScript", "JavaScript", "FastAPI"],
        "participants": ["maria@teamfinder.ru", "anna@teamfinder.ru"],
    },
    {
        "owner": "maria@teamfinder.ru",
        "name": "Платформа для волонтёров",
        "description": (
            "Помогаем фондам находить волонтёров, а волонтёрам — интересные задачи. "
            "Планируем MVP через месяц, нужны разработчики и дизайнер."
        ),
        "github_url": "https://github.com/maria-ivanova/volunteer-platform",
        "status": Project.STATUS_OPEN,
        "skills": ["Python", "Django", "UX/UI дизайн", "Тестирование"],
        "participants": ["olga@teamfinder.ru", "igor@teamfinder.ru", "alexey@teamfinder.ru"],
    },
    {
        "owner": "alexey@teamfinder.ru",
        "name": "Мониторинг домашнего сервера",
        "description": (
            "Собираем метрики с домашнего сервера и показываем красивые дашборды. "
            "Нужны люди, которым интересен DevOps и визуализация данных."
        ),
        "github_url": "https://github.com/alexey-petrov/home-lab-monitoring",
        "status": Project.STATUS_OPEN,
        "skills": ["Docker", "Kubernetes", "PostgreSQL"],
        "participants": ["anna@teamfinder.ru"],
    },
    {
        "owner": "olga@teamfinder.ru",
        "name": "Библиотека UI-компонентов",
        "description": (
            "Открытая библиотека доступных React-компонентов с готовой документацией. "
            "Ищу фронтенд-разработчика для реализации компонентов по макетам."
        ),
        "github_url": "https://github.com/olga-sokolova/ui-kit",
        "status": Project.STATUS_OPEN,
        "skills": ["Figma", "React", "TypeScript"],
        "participants": ["dmitry@teamfinder.ru"],
    },
    {
        "owner": "igor@teamfinder.ru",
        "name": "Автотесты для REST API",
        "description": (
            "Пишем открытый фреймворк для автотестов REST API на pytest. "
            "Проект для тех, кто любит качество и порядок в тестах."
        ),
        "github_url": "https://github.com/igor-volkov/api-test-kit",
        "status": Project.STATUS_CLOSED,
        "skills": ["Python", "Тестирование", "FastAPI"],
        "participants": ["anna@teamfinder.ru", "dmitry@teamfinder.ru"],
    },
]


class Command(BaseCommand):
    """Наполнить базу демонстрационными пользователями и проектами."""

    help = "Создаёт тестовых пользователей и проекты для проверки приложения"

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Создаём навыки…")
        skills = {name: Skill.objects.get_or_create(name=name)[0] for name in SKILLS}

        self.stdout.write("Создаём пользователей…")
        users = {}
        for data in USERS:
            email = data["email"]
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User(email=email, name=data["name"], surname=data["surname"])
                user.set_password(DEMO_PASSWORD)
            for field, value in data.items():
                setattr(user, field, value)
            user.save()
            users[email] = user

        self.stdout.write("Создаём проекты…")
        for data in PROJECTS:
            owner = users[data["owner"]]
            project, _ = Project.objects.get_or_create(
                owner=owner,
                name=data["name"],
                defaults={
                    "description": data["description"],
                    "github_url": data["github_url"],
                    "status": data["status"],
                },
            )
            project.description = data["description"]
            project.github_url = data["github_url"]
            project.status = data["status"]
            project.save()

            project.skills.set([skills[name] for name in data["skills"]])
            project.participants.add(owner)
            project.participants.set(
                [owner] + [users[email] for email in data.get("participants", [])]
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Готово: {User.objects.count()} пользователей, "
                f"{Project.objects.count()} проектов, {Skill.objects.count()} навыков. "
                f"Пароль всех демо-пользователей: {DEMO_PASSWORD}"
            )
        )
