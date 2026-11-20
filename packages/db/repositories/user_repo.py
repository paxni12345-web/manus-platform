"""Async repository for platform user accounts and OAuth PKCE identity upserts.

Callers: Auth service, OAuth callback endpoint, quota loader, and UnitOfWork.
Constraints: Normalizes emails to lowercase; OAuth upsert is idempotent under races.
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models import UserModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class UserRepository(BaseRepo[UserModel]):
    """Repository managing UserModel persistence and OAuth account linking."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, UserModel)

    async def get_by_email(self, email: str) -> UserModel | None:
        """Look up a user by case-insensitive normalized email address."""
        normalized = email.strip().lower()
        if not normalized:
            return None
        stmt = select(UserModel).where(UserModel.email == normalized)
        return await self.session.scalar(stmt)

    async def get_by_oauth(self, provider: str, subject: str) -> UserModel | None:
        """Look up a user by canonical OAuth provider and subject pair."""
        stmt = select(UserModel).where(
            UserModel.oauth_provider == provider.strip().lower(),
            UserModel.oauth_subject == subject.strip(),
        )
        return await self.session.scalar(stmt)

    async def upsert_from_oauth(
        self,
        *,
        provider: str,
        subject: str,
        email: str,
        name: str,
        locale: str = "th",
        plan_id: str = "free",
    ) -> UserModel:
        """Create or update a user from OAuth claims without duplicating accounts."""
        provider_norm = provider.strip().lower()
        subject_norm = subject.strip()
        email_norm = email.strip().lower()
        name_clean = name.strip() or email_norm
        if not provider_norm or not subject_norm or not email_norm:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "OAuth provider, subject, and email must be non-empty",
            )

        existing = await self.get_by_oauth(provider_norm, subject_norm)
        if existing is not None:
            existing.email = email_norm
            existing.name = name_clean
            existing.updated_at = utc_now()
            await self.session.flush()
            return existing

        by_email = await self.get_by_email(email_norm)
        if by_email is not None:
            if (
                by_email.oauth_provider is not None
                and by_email.oauth_provider != provider_norm
            ) or (
                by_email.oauth_subject is not None
                and by_email.oauth_subject != subject_norm
            ):
                raise AppError(
                    ErrorCode.AUTH_FORBIDDEN,
                    "Email is already bound to a different OAuth identity",
                )
            by_email.oauth_provider = provider_norm
            by_email.oauth_subject = subject_norm
            by_email.name = name_clean
            by_email.updated_at = utc_now()
            await self.session.flush()
            return by_email

        user = UserModel(
            id=new_ulid(),
            email=email_norm,
            name=name_clean,
            plan_id=plan_id,
            locale=locale,
            oauth_provider=provider_norm,
            oauth_subject=subject_norm,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(user)
                await self.session.flush()
            return user
        except IntegrityError as exc:
            raced = await self.get_by_oauth(provider_norm, subject_norm)
            if raced is None:
                raced = await self.get_by_email(email_norm)
            if raced is None:
                raise AppError(
                    ErrorCode.INTERNAL_ERROR, "Failed to upsert OAuth user"
                ) from exc
            if (
                raced.oauth_provider is not None
                and raced.oauth_provider != provider_norm
            ):
                raise AppError(
                    ErrorCode.AUTH_FORBIDDEN,
                    "Email is already bound to a different OAuth identity",
                ) from exc
            raced.oauth_provider = provider_norm
            raced.oauth_subject = subject_norm
            raced.name = name_clean
            raced.updated_at = utc_now()
            await self.session.flush()
            return raced

    async def update_locale(self, user_id: str, locale: str) -> UserModel | None:
        """Update preferred UI locale ('th' or 'en') for an existing user."""
        if locale not in {"th", "en"}:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported locale {locale!r}; expected 'th' or 'en'",
            )
        stmt = (
            update(UserModel)
            .where(UserModel.id == user_id)
            .values(locale=locale, updated_at=utc_now())
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            return None
        return await self.session.scalar(
            select(UserModel)
            .where(UserModel.id == user_id)
            .execution_options(populate_existing=True)
        )


__all__ = ["UserRepository"]
