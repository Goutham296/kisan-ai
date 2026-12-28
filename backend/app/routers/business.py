from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_repo, require_csrf
from app.repositories.base import ShopRepository
from app.schemas import BusinessProfile

router = APIRouter(prefix="/api/business-profile", tags=["business-profile"])


@router.get("", response_model=BusinessProfile)
def get_business_profile(repo: ShopRepository = Depends(get_repo)) -> BusinessProfile:
    return repo.get_business_profile()


@router.put("", response_model=BusinessProfile, dependencies=[Depends(require_csrf)])
def update_business_profile(
    payload: BusinessProfile,
    repo: ShopRepository = Depends(get_repo),
) -> BusinessProfile:
    return repo.update_business_profile(payload)
