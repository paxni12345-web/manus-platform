"""FastAPI router for public marketplace catalog, installs, and reviews.

Callers: apps.api, web marketplace UI, and test_marketplace.
Constraints: Enforce owner-only edits (no IDOR) and verify bundle signature on install.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    ListingVisibility,
    PricingModel,
    Review,
)

router = APIRouter(tags=["marketplace"])
_DEFAULT_SIGNING_SECRET = b"marketplace-bundle-verify-key"


@dataclass
class MarketplaceState:
    """In-memory / app.state store for marketplace listings, signatures, and reviews."""

    listings: dict[str, Listing] = field(default_factory=dict)
    reviews: dict[str, list[Review]] = field(default_factory=dict)
    installs: dict[str, set[str]] = field(default_factory=dict)
    signing_secret: bytes = _DEFAULT_SIGNING_SECRET


class ListingCreateIn(BaseModel):
    """Payload to create a new marketplace listing."""

    listing_type: ListingType
    slug: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=160)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    pricing_model: PricingModel = PricingModel.free
    price_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal(0))
    visibility: ListingVisibility = ListingVisibility.public
    permissions: list[str] = Field(default_factory=list)


class ListingUpdateIn(BaseModel):
    """Payload to update an owned marketplace listing."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    status: ListingStatus | None = None
    visibility: ListingVisibility | None = None
    permissions: list[str] | None = None


class InstallListingIn(BaseModel):
    """Payload to install a marketplace listing with bundle signature verification."""

    bundle_digest: str = Field(min_length=16, max_length=128)
    signature: str = Field(min_length=16, max_length=256)
    permissions_confirmed: bool = False


class ReviewCreateIn(BaseModel):
    """Payload to submit a rating and review for a marketplace listing."""

    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


def _get_state(request: Request) -> MarketplaceState:
    state = _state_attr(request, "marketplace_state")
    if isinstance(state, MarketplaceState):
        return state
    created = MarketplaceState()
    if getattr(request, "app", None) is not None:
        request.app.state.marketplace_state = created
    return created


def compute_bundle_signature(
    listing_id: str,
    version: str,
    bundle_digest: str,
    secret: bytes = _DEFAULT_SIGNING_SECRET,
) -> str:
    """Compute canonical HMAC-SHA256 signature for a marketplace bundle."""
    payload = f"{listing_id}:{version}:{bundle_digest}".encode()
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


@router.get("/v1/marketplace")
def list_marketplace(
    state: Annotated[MarketplaceState, Depends(_get_state)],
    q: Annotated[str | None, Query()] = None,
    listing_type: Annotated[ListingType | None, Query()] = None,
) -> dict[str, Any]:
    """Search and filter marketplace listings."""
    items: list[dict[str, Any]] = []
    needle = q.lower().strip() if q else ""
    for item in state.listings.values():
        if listing_type is not None and item.listing_type != listing_type:
            continue
        if (
            needle
            and needle not in item.title.lower()
            and needle not in item.slug.lower()
        ):
            continue
        items.append(item.model_dump(mode="json"))
    return {"count": len(items), "items": items}


@router.get("/v1/marketplace/{listing_id}")
def get_marketplace_listing(
    listing_id: str,
    state: Annotated[MarketplaceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return full details and reviews for a marketplace listing."""
    listing = state.listings.get(listing_id)
    if listing is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
    reviews = [r.model_dump(mode="json") for r in state.reviews.get(listing_id, [])]
    return {"listing": listing.model_dump(mode="json"), "reviews": reviews}


@router.post("/v1/marketplace/listings")
def create_marketplace_listing(
    body: ListingCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[MarketplaceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a new marketplace listing owned by the authenticated user."""
    listing = Listing(
        id=new_ulid(),
        listing_type=body.listing_type,
        slug=body.slug,
        title=body.title,
        owner_id=user.id,
        version=body.version,
        pricing_model=body.pricing_model,
        price_amount=body.price_amount,
        visibility=body.visibility,
        permissions=tuple(body.permissions),
    )
    state.listings[listing.id] = listing
    return listing.model_dump(mode="json")


@router.patch("/v1/marketplace/{listing_id}")
def update_marketplace_listing(
    listing_id: str,
    body: ListingUpdateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[MarketplaceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Update a marketplace listing; strictly enforces owner-only access (no IDOR)."""
    listing = state.listings.get(listing_id)
    if listing is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
    if listing.owner_id != user.id:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Only the listing owner may modify this listing.",
        )
    updated = listing.model_copy(
        update={
            "title": body.title if body.title is not None else listing.title,
            "status": body.status if body.status is not None else listing.status,
            "visibility": body.visibility
            if body.visibility is not None
            else listing.visibility,
            "permissions": (
                tuple(body.permissions)
                if body.permissions is not None
                else listing.permissions
            ),
        }
    )
    state.listings[listing_id] = updated
    return updated.model_dump(mode="json")


@router.post("/v1/marketplace/{listing_id}/install")
def install_marketplace_listing(
    listing_id: str,
    body: InstallListingIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[MarketplaceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Verify bundle signature and permission confirmation before installing."""
    listing = state.listings.get(listing_id)
    if listing is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
    if not body.permissions_confirmed:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Permissions must be explicitly confirmed before installation.",
        )
    expected = compute_bundle_signature(
        listing.id, listing.version, body.bundle_digest, state.signing_secret
    )
    if not hmac.compare_digest(expected, body.signature):
        raise AppError(
            ErrorCode.SKILL_SIGNATURE_INVALID,
            "Marketplace bundle signature verification failed.",
        )
    installers = state.installs.setdefault(listing_id, set())
    installers.add(user.id)
    updated = listing.model_copy(update={"install_count": len(installers)})
    state.listings[listing_id] = updated
    return {
        "installed": True,
        "listing_id": listing_id,
        "install_count": updated.install_count,
    }


@router.post("/v1/marketplace/{listing_id}/reviews")
def post_marketplace_review(
    listing_id: str,
    body: ReviewCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[MarketplaceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a review for a marketplace listing."""
    if listing_id not in state.listings:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
    verified = user.id in state.installs.get(listing_id, set())
    review = Review(
        listing_id=listing_id,
        author_id=user.id,
        rating=body.rating,
        comment=body.comment,
        verified_install=verified,
    )
    state.reviews.setdefault(listing_id, []).append(review)
    return review.model_dump(mode="json")
