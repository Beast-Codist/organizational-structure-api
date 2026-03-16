# API организационной структуры

REST API на FastAPI для управления организационной структурой (подразделения и сотрудники) с иерархией подразделений.

## Возможности

- **Управление подразделениями**: Создание, чтение, обновление, удаление подразделений с иерархической структурой
- **Управление сотрудниками**: Добавление сотрудников в подразделения
- **Дерево подразделений**: Получение дерева подразделений с настраиваемой глубиной и возможностью включения сотрудников
- **Валидация**: Уникальные имена в рамках одного родителя, обнаружение циклов
- **База данных**: PostgreSQL с async SQLAlchemy
- **Миграции**: Alembic для управления схемой
- **Логирование**: Логирование запросов/ответов с выводом в файл
- **Тестирование**: Широкое покрытие pytest

## Стек технологий

- **FastAPI** - современный веб-фреймворк на Python
- **SQLAlchemy** - ORM с поддержкой async
- **PostgreSQL** - СУБД
- **Pydantic** - валидация данных
- **Alembic** - миграции базы данных
- **Docker** - контейнеризация
- **pytest** - фреймворк для тестирования

## Быстрый старт

### Через Docker Compose

```bash
docker-compose up --build
```

### Локальная разработка

1. Установить зависимости:
```bash
pip install -r requirements.txt
```

2. Запустить базу данных (PostgreSQL):
```bash
# Используйте docker-compose для запуска БД или настройте локально
docker-compose up db
```

3. Применить миграции:
```bash
alembic upgrade head
```

4. Запустить сервер:
```bash
uvicorn app.main:app --reload
```

## API (справочник)

### Подразделения

#### Создание подразделения
```http
POST /departments/
Content-Type: application/json

{
  "name": "IT Department",
  "parent_id": null
}
```

Ответ (201):
```json
{
  "id": 1,
  "name": "IT Department",
  "parent_id": null,
  "created_at": "2023-01-01T00:00:00Z",
  "employees": [],
  "children": []
}
```

#### Получение дерева подразделений
```http
GET /departments/{id}?depth=2&include_employees=true
```

Ответ (200):
```json
{
  "id": 1,
  "name": "IT Department",
  "parent_id": null,
  "created_at": "2023-01-01T00:00:00Z",
  "employees": [
    {
      "id": 1,
      "department_id": 1,
      "full_name": "John Doe",
      "position": "Developer",
      "hired_at": null,
      "created_at": "2023-01-01T00:00:00Z"
    }
  ],
  "children": [
    {
      "id": 2,
      "name": "Backend Team",
      "parent_id": 1,
      "created_at": "2023-01-01T00:00:00Z",
      "employees": [],
      "children": []
    }
  ]
}
```

#### Обновление подразделения
```http
PATCH /departments/{id}
Content-Type: application/json

{
  "name": "Updated Name",
  "parent_id": 2
}
```

#### Удаление подразделения
```http
DELETE /departments/{id}?mode=cascade
```
- `mode=cascade`: Удалить подразделение со всеми детьми и сотрудниками
- `mode=reassign&reassign_to_department_id=3`: Перенести детей и сотрудников в другое подразделение

### Сотрудники

#### Добавление сотрудника
```http
POST /departments/{id}/employees/
Content-Type: application/json

{
  "full_name": "Jane Smith",
  "position": "Manager",
  "hired_at": null
}
```

Ответ (201):
```json
{
  "id": 2,
  "department_id": 1,
  "full_name": "Jane Smith",
  "position": "Manager",
  "hired_at": null,
  "created_at": "2023-01-01T00:00:00Z"
}
```

## Миграции базы данных

```bash
# Создать новую миграцию
alembic revision --autogenerate -m "Migration message"

# Применить миграции
alembic upgrade head

# Откатить миграцию
alembic downgrade -1
```

## Тестирование

Запустить тесты:
```bash
pytest
```

Покрытие тестами включает:
- CRUD операции для подразделений
- Создание сотрудников
- Получение дерева подразделений
- Валидацию и обработку ошибок
- Бизнес-логику (уникальность, циклы)

## Логирование

Приложение записывает все запросы и ответы в:
- Консоль (stdout)
- Файл: `app.log`

## Структура проекта

```
app/
├── api/          # API маршруты
├── models/       # SQLAlchemy модели
├── schemas/      # Pydantic схемы
├── services/     # Бизнес-логика
├── database.py   # Подключение к БД
├── config.py     # Конфигурация
├── main.py       # FastAPI приложение с логированием
└── utils/        # Утилиты и исключения

alembic/          # Миграции базы данных
tests/            # Юнит-тесты
docker-compose.yml
Dockerfile
requirements.txt
README.md
```

## Правила валидации

- Имена подразделений/сотрудников: 1-200 символов, обрезаются пробелы
- Уникальные имена подразделений в рамках одного родителя
- Нет циклических зависимостей в иерархии
- Нельзя сделать подразделение родителем самого себя

## Коды ошибок

- `400`: Неверный запрос (валидация, self-parent)
- `404`: Ресурс не найден
- `409`: Конфликт (уникальность, цикл)
- `422`: Ошибка валидации (Pydantic)