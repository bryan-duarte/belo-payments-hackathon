from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from api.deps import ClientsDep, CurrentUserDep
from contracts.agent import RunView
from contracts.calendar import CalendarItem, CalendarItemUpdate, CalendarWindow

MAX_WINDOW_DAYS = 400

calendar_router = APIRouter(prefix="/calendar", tags=["calendar"])


@calendar_router.get("")
async def get_calendar(
    start: date, end: date, user: CurrentUserDep, clients: ClientsDep
) -> CalendarWindow:
    if end < start or (end - start).days > MAX_WINDOW_DAYS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "rango de fechas del calendario inválido"
        )
    return await clients.calendar.window(user.user_id, start, end)


@calendar_router.post("/plan")
async def plan_calendar(user: CurrentUserDep, clients: ClientsDep) -> list[CalendarItem]:
    return await clients.calendar.plan(user.user_id)


@calendar_router.get("/ready-orders")
async def list_ready_orders(user: CurrentUserDep, clients: ClientsDep) -> list[CalendarItem]:
    """Bills and card statements whose Belo order waits for the person to pay it."""
    return await clients.calendar.ready_orders(user.user_id)


@calendar_router.get("/items/{item_id}")
async def get_calendar_item(
    item_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> CalendarItem:
    return await clients.calendar.item(user.user_id, item_id)


@calendar_router.get("/items/{item_id}/runs")
async def list_calendar_item_runs(
    item_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> list[RunView]:
    return await clients.calendar.runs(user.user_id, item_id)


@calendar_router.patch("/items/{item_id}")
async def update_calendar_item(
    item_id: UUID, body: CalendarItemUpdate, user: CurrentUserDep, clients: ClientsDep
) -> CalendarItem:
    return await clients.calendar.update(user.user_id, item_id, body)


@calendar_router.post("/items/{item_id}/paid")
async def mark_calendar_item_paid(
    item_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> CalendarItem:
    return await clients.calendar.mark_paid(user.user_id, item_id)


@calendar_router.post("/items/{item_id}/run", status_code=status.HTTP_202_ACCEPTED)
async def run_calendar_item(
    item_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> dict[str, UUID]:
    return {"run_id": await clients.calendar.run_now(user.user_id, item_id)}
