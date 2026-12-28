from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies import get_repo, require_csrf
from app.repositories.base import (
    DuplicateOrderError,
    InsufficientStockError,
    InvalidPackingError,
    InvalidStatusTransitionError,
    NotFoundError,
    OrderCancellationError,
    ShopRepository,
)
from app.schemas import (
    OrderCancelRequest,
    OrderCreateRequest,
    OrderRecord,
    OrderStatus,
    OrderStatusUpdateRequest,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get("", response_model=list[OrderRecord])
def list_orders(
    status: Optional[OrderStatus] = Query(default=None),
    repo: ShopRepository = Depends(get_repo),
) -> list[OrderRecord]:
    return repo.list_orders(status=status)


@router.post("/confirm", response_model=OrderRecord, status_code=201, dependencies=[Depends(require_csrf)])
@router.post("", response_model=OrderRecord, status_code=201, dependencies=[Depends(require_csrf)])
def confirm_order(
    payload: OrderCreateRequest,
    repo: ShopRepository = Depends(get_repo),
) -> OrderRecord:
    try:
        return repo.create_order(payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidPackingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (InsufficientStockError, DuplicateOrderError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{order_id}/status", response_model=OrderRecord, dependencies=[Depends(require_csrf)])
def update_order_status(
    order_id: str,
    payload: OrderStatusUpdateRequest,
    repo: ShopRepository = Depends(get_repo),
) -> OrderRecord:
    try:
        return repo.update_order_status(order_id, payload.status)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (OrderCancellationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{order_id}/cancel", response_model=OrderRecord, dependencies=[Depends(require_csrf)])
def cancel_order(
    order_id: str,
    payload: Optional[OrderCancelRequest] = None,
    repo: ShopRepository = Depends(get_repo),
) -> OrderRecord:
    try:
        return repo.cancel_order(order_id, reason=payload.reason if payload else None)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (OrderCancellationError, InvalidStatusTransitionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
