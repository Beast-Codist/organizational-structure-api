import os

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

# Использование in-memory SQLite для тестов (избегание необходимости запущенного экземпляра Postgres)
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from app.main import app
from app.database import engine
from app.models.department import Base


@pytest_asyncio.fixture(scope="function")
async def client():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_create_department(client):
    response = await client.post("/departments/", json={"name": "IT", "parent_id": None})
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "IT"
    assert data["parent_id"] is None
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_unique_name_constraint(client):
    await client.post("/departments/", json={"name": "HR", "parent_id": None})
    response = await client.post("/departments/", json={"name": "HR", "parent_id": None})
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_get_department_tree(client):
    # Создание корневого департамента
    root_resp = await client.post("/departments/", json={"name": "Root", "parent_id": None})
    root_id = root_resp.json()["id"]

    # Создание дочернего департамента
    child_resp = await client.post("/departments/", json={"name": "Child", "parent_id": root_id})
    child_id = child_resp.json()["id"]

    # Получение дерева
    response = await client.get(f"/departments/{root_id}?depth=2&include_employees=false")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Root"
    assert len(data["children"]) == 1
    assert data["children"][0]["name"] == "Child"


@pytest.mark.asyncio
async def test_get_department_not_found(client):
    response = await client.get("/departments/999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_department(client):
    # Создание департамента
    create_resp = await client.post("/departments/", json={"name": "Old Name", "parent_id": None})
    dept_id = create_resp.json()["id"]

    # Обновление имени
    update_resp = await client.patch(f"/departments/{dept_id}", json={"name": "New Name"})
    assert update_resp.status_code == 200
    data = update_resp.json()
    assert data["name"] == "New Name"


@pytest.mark.asyncio
async def test_update_department_self_parent(client):
    create_resp = await client.post("/departments/", json={"name": "Dept", "parent_id": None})
    dept_id = create_resp.json()["id"]

    response = await client.patch(f"/departments/{dept_id}", json={"parent_id": dept_id})
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_delete_department_cascade(client):
    # Создание корневого департамента
    root_resp = await client.post("/departments/", json={"name": "Root", "parent_id": None})
    root_id = root_resp.json()["id"]

    # Создание дочернего департамента
    await client.post("/departments/", json={"name": "Child", "parent_id": root_id})

    # Удаление каскадом
    response = await client.delete(f"/departments/{root_id}?mode=cascade")
    assert response.status_code == 204

    # Проверка удаления
    get_resp = await client.get(f"/departments/{root_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_create_employee(client):
    # Создание департамента
    dept_resp = await client.post("/departments/", json={"name": "Dept", "parent_id": None})
    dept_id = dept_resp.json()["id"]

    # Добавление сотрудника
    emp_resp = await client.post(f"/departments/{dept_id}/employees/", json={
        "full_name": "John Doe",
        "position": "Developer",
        "hired_at": None
    })
    assert emp_resp.status_code == 201
    data = emp_resp.json()
    assert data["full_name"] == "John Doe"
    assert data["department_id"] == dept_id


@pytest.mark.asyncio
async def test_create_employee_department_not_found(client):
    response = await client.post("/departments/999/employees/", json={
        "full_name": "John Doe",
        "position": "Developer"
    })
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_validation_empty_name(client):
    response = await client.post("/departments/", json={"name": "", "parent_id": None})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_validation_name_too_long(client):
    long_name = "A" * 201
    response = await client.post("/departments/", json={"name": long_name, "parent_id": None})
    assert response.status_code == 422
