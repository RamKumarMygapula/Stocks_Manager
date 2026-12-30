
from fastapi import APIRouter, HTTPException, Query, Body

import requests

from app.config import IPO_FILE
from app.ipo.repository import get_upcoming_ipos
from app.ipo.schemas import IPOListResponse
from app.ipo.service import refresh_upcoming_ipos

from app.ipo.repository import (
    get_applied_ipos,
    create_applied_ipo,
    update_applied_ipo,
    delete_applied_ipo,
)
from app.ipo.schemas import (
    IPOApplication,
    IPOApplicationCreate,
    IPOApplicationUpdate,
    IPOApplicationListResponse,
)


router = APIRouter(
    prefix="/api/ipos",
    tags=["IPOs"],
)


@router.get("/upcoming", response_model=IPOListResponse)
def list_upcoming_ipos(
    refresh: bool = Query(default=False),
):
    try:
        return get_upcoming_ipos(refresh=refresh)
    except (requests.RequestException, ValueError, OSError) as exc:
        # If refresh fails, return the last good cache when available.
        if IPO_FILE.exists():
            try:
                return get_upcoming_ipos(refresh=False)
            except (ValueError, OSError):
                pass

        raise HTTPException(
            status_code=502,
            detail=f"Unable to load IPO data from the provider: {exc}",
        )


@router.post("/refresh", response_model=IPOListResponse)
def refresh_ipos():
    try:
        refresh_upcoming_ipos()
        return get_upcoming_ipos()
    except (requests.RequestException, ValueError, OSError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"IPO refresh failed: {exc}",
        )



@router.get("/applied", response_model=IPOApplicationListResponse)
def list_applied_ipos():
    applications = get_applied_ipos()
    return IPOApplicationListResponse(
        count=len(applications),
        applications=applications,
    )


@router.post(
    "/applied",
    response_model=IPOApplication,
    status_code=201,
)
def add_applied_ipo(application: IPOApplicationCreate):
    return create_applied_ipo(application)


@router.put("/applied/{application_id}", response_model=IPOApplication)
def edit_applied_ipo(
    application_id: str,
    application: IPOApplicationUpdate,
):
    updated = update_applied_ipo(application_id, application)

    if updated is None:
        raise HTTPException(
            status_code=404,
            detail="IPO application not found.",
        )

    return updated


@router.delete("/applied/{application_id}")
def remove_applied_ipo(application_id: str):
    deleted = delete_applied_ipo(application_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="IPO application not found.",
        )

    return {"message": "IPO application deleted successfully."}
