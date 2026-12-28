from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies import get_repo, require_csrf
from app.repositories.base import (
    DuplicateRestockError,
    InsufficientStockError,
    NotFoundError,
    ProductConflictError,
    ShopRepository,
)
from app.schemas import InventoryItem, ProductCreateRequest, ProductUpdateRequest, RestockRequest

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("", response_model=list[InventoryItem])
def list_inventory(
    include_inactive: bool = Query(default=False),
    repo: ShopRepository = Depends(get_repo),
) -> list[InventoryItem]:
    return repo.list_inventory(include_inactive=include_inactive)


@router.post("", response_model=InventoryItem, status_code=201, dependencies=[Depends(require_csrf)])
def create_product(
    payload: ProductCreateRequest,
    repo: ShopRepository = Depends(get_repo),
) -> InventoryItem:
    try:
        return repo.create_product(payload)
    except ProductConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{sku}", response_model=InventoryItem, dependencies=[Depends(require_csrf)])
def update_product(
    sku: str,
    payload: ProductUpdateRequest,
    repo: ShopRepository = Depends(get_repo),
) -> InventoryItem:
    try:
        return repo.update_product(sku, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/restock", response_model=InventoryItem, dependencies=[Depends(require_csrf)])
def restock_inventory(
    payload: RestockRequest,
    repo: ShopRepository = Depends(get_repo),
) -> InventoryItem:
    try:
        return repo.adjust_stock(
            payload.sku,
            payload.delta_qty,
            client_request_id=payload.client_request_id,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (InsufficientStockError, DuplicateRestockError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
