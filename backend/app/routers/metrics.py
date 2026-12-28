from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_repo
from app.repositories.base import ShopRepository
from app.schemas import MetricsSummary

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("", response_model=MetricsSummary)
def get_metrics(repo: ShopRepository = Depends(get_repo)) -> MetricsSummary:
    return repo.get_metrics()
