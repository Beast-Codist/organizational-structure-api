from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.department import Department
from app.models.employee import Employee
from app.utils.exceptions import ConflictException, NotFoundException


class DepartmentService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_department_tree(self, dept_id: int, depth: int, include_employees: bool) -> Department | None:
        # Базовый запрос с подгрузкой сотрудников
        options = []
        if include_employees:
            options.append(selectinload(Department.employees))


        stmt = select(Department).where(Department.id == dept_id)
        if include_employees:
            stmt = stmt.options(selectinload(Department.employees))

        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def _build_tree(self, dept: Department, current_depth: int, max_depth: int, include_employees: bool) -> dict:
        """Рекурсивная сборка дерева"""
        data = {
            "id": dept.id,
            "name": dept.name,
            "parent_id": dept.parent_id,
            "created_at": dept.created_at,
            "employees": [],
            "children": []
        }

        if include_employees:
            # Сортировка по full_name
            sorted_employees = sorted(dept.employees, key=lambda x: x.full_name)
            data["employees"] = [
                {
                    "id": e.id, "department_id": e.department_id,
                    "full_name": e.full_name, "position": e.position,
                    "hired_at": e.hired_at, "created_at": e.created_at
                } for e in sorted_employees
            ]

        if current_depth < max_depth:
            # Загружаем детей
            stmt = select(Department).where(Department.parent_id == dept.id)
            if include_employees:
                stmt = stmt.options(selectinload(Department.employees))
            result = await self.session.execute(stmt)
            children = result.scalars().all()

            for child in children:
                child_data = await self._build_tree(child, current_depth + 1, max_depth, include_employees)
                data["children"].append(child_data)

        return data

    async def check_cycle(self, dept_id: int, new_parent_id: int | None) -> bool:
        """Проверка на цикл: новый родитель не должен быть потомком текущего департамента"""
        if not new_parent_id:
            return False
        if new_parent_id == dept_id:
            return True

        # Получаем всех потомков текущего департамента
        descendants = await self._get_all_descendant_ids(dept_id)
        return new_parent_id in descendants

    async def _get_all_descendant_ids(self, parent_id: int) -> set[int]:
        ids = set()
        stmt = select(Department.id).where(Department.parent_id == parent_id)
        result = await self.session.execute(stmt)
        children_ids = result.scalars().all()

        for cid in children_ids:
            ids.add(cid)
            ids.update(await self._get_all_descendant_ids(cid))
        return ids

    async def check_unique_name(self, name: str, parent_id: int | None, exclude_id: int | None = None) -> bool:
        stmt = select(Department.id).where(Department.name == name, Department.parent_id == parent_id)
        if exclude_id:
            stmt = stmt.where(Department.id != exclude_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def delete_department(self, dept_id: int, mode: str, reassign_to_id: int | None = None):
        dept = await self.session.get(Department, dept_id)
        if not dept:
            raise NotFoundException("Department not found")

        if mode == "cascade":
            # SQLAlchemy cascade="all, delete-orphan" сделает работу за нас при удалении родителя
            await self.session.delete(dept)
        elif mode == "reassign":
            if not reassign_to_id:
                raise ConflictException("reassign_to_department_id is required for reassign mode")

            # Проверка существования целевого департамента
            target = await self.session.get(Department, reassign_to_id)
            if not target:
                raise NotFoundException("Reassign target department not found")

            # 1. Перевод сотрудников
            await self.session.execute(
                update(Employee).where(Employee.department_id == dept_id).values(department_id=reassign_to_id)
            )

            # 2. Перевод дочерних подразделений (чтобы не нарушить FK parent_id)
            # Находим всех прямых детей
            await self.session.execute(
                update(Department).where(Department.parent_id == dept_id).values(parent_id=reassign_to_id)
            )

            # 3. Удаляем само подразделение
            await self.session.delete(dept)

        await self.session.commit()
