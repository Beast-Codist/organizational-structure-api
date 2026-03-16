from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.department import DepartmentService
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    EmployeeCreate,
    EmployeeResponse
)
from app.models.department import Department
from app.models.employee import Employee
from sqlalchemy import select

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.post("/", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
        dept_data: DepartmentCreate,
        db: AsyncSession = Depends(get_db)
):
    service = DepartmentService(db)

    # Проверка уникальности имени
    if await service.check_unique_name(dept_data.name, dept_data.parent_id):
        raise HTTPException(
            status_code=409,
            detail="Department name already exists within this parent"
        )

    # Проверка существования родителя
    if dept_data.parent_id:
        parent = await db.get(Department, dept_data.parent_id)
        if not parent:
            raise HTTPException(
                status_code=404,
                detail="Parent department not found"
            )

    new_dept = Department(**dept_data.model_dump())
    db.add(new_dept)
    await db.commit()
    await db.refresh(new_dept)

    return DepartmentResponse(
        id=new_dept.id,
        name=new_dept.name,
        parent_id=new_dept.parent_id,
        created_at=new_dept.created_at,
        employees=[],
        children=[]
    )


@router.get("/{dept_id}", response_model=DepartmentResponse)
async def get_department(
        dept_id: int,
        depth: int = Query(default=1, ge=1, le=5),
        include_employees: bool = Query(default=True),
        db: AsyncSession = Depends(get_db)
):
    service = DepartmentService(db)
    dept = await service.get_department_tree(dept_id, depth, include_employees)

    if not dept:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    tree_data = await service._build_tree(
        dept,
        current_depth=1,
        max_depth=depth,
        include_employees=include_employees
    )
    return tree_data


@router.patch("/{dept_id}", response_model=DepartmentResponse)
async def update_department(
        dept_id: int,
        dept_data: DepartmentUpdate,
        db: AsyncSession = Depends(get_db)
):
    service = DepartmentService(db)
    dept = await db.get(Department, dept_id)

    if not dept:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    update_data = dept_data.model_dump(exclude_unset=True)

    # Обработка изменения parent_id
    if "parent_id" in update_data:
        new_parent_id = update_data["parent_id"]

        # Нельзя сделать подразделение родителем самого себя
        if new_parent_id == dept_id:
            raise HTTPException(
                status_code=400,
                detail="Cannot be parent of itself"
            )

        # Проверка на цикл
        if new_parent_id and await service.check_cycle(dept_id, new_parent_id):
            raise HTTPException(
                status_code=409,
                detail="Cycle detected: cannot move department into its own subtree"
            )

        # Проверка существования нового родителя
        if new_parent_id:
            parent = await db.get(Department, new_parent_id)
            if not parent:
                raise HTTPException(
                    status_code=404,
                    detail="New parent department not found"
                )

    # Обработка изменения имени
    if "name" in update_data:
        if await service.check_unique_name(
                update_data["name"],
                dept.parent_id,
                exclude_id=dept_id
        ):
            raise HTTPException(
                status_code=409,
                detail="Department name already exists within this parent"
            )

    # Применение обновлений
    for key, value in update_data.items():
        setattr(dept, key, value)

    await db.commit()
    await db.refresh(dept)

    return DepartmentResponse(
        id=dept.id,
        name=dept.name,
        parent_id=dept.parent_id,
        created_at=dept.created_at,
        employees=[],
        children=[]
    )


@router.delete("/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(
        dept_id: int,
        mode: str = Query(..., pattern="^(cascade|reassign)$"),
        reassign_to_department_id: int | None = Query(None),
        db: AsyncSession = Depends(get_db)
):
    service = DepartmentService(db)

    # Валидация параметра reassign_to_department_id
    if mode == "reassign" and not reassign_to_department_id:
        raise HTTPException(
            status_code=400,
            detail="reassign_to_department_id is required for reassign mode"
        )

    await service.delete_department(dept_id, mode, reassign_to_department_id)


@router.post(
    "/{dept_id}/employees/",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_employee(
        dept_id: int,
        emp_data: EmployeeCreate,
        db: AsyncSession = Depends(get_db)
):
    # Проверка существования подразделения
    dept = await db.get(Department, dept_id)
    if not dept:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    new_emp = Employee(**emp_data.model_dump(), department_id=dept_id)
    db.add(new_emp)
    await db.commit()
    await db.refresh(new_emp)
    return new_emp
