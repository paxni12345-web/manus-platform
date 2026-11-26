"""Extended soft-dunning notifications (Thai/English) and data retention guard.

Callers: Billing dunning scheduler and customer notification dispatcher.
Constraints: Never deletes customer data during overdue grace/retention period.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from packages.billing.dunning import DunningStage, DunningState
from packages.contracts.common import utc_now


class NotificationLocale(StrEnum):
    """Supported notification locales for dunning messages."""

    th = "th"
    en = "en"


@dataclass(frozen=True, slots=True)
class DunningNotice:
    """Bilingual soft-dunning notice and service restriction recommendation."""

    owner: str
    stage: DunningStage
    locale: NotificationLocale
    subject: str
    body: str
    allow_read_only_access: bool
    can_delete_customer_data: bool


_MESSAGES: dict[tuple[DunningStage, NotificationLocale], tuple[str, str]] = {
    (DunningStage.warned, NotificationLocale.en): (
        "Payment reminder: action needed",
        "Your recent payment failed. Workspace remains active during grace period.",
    ),
    (DunningStage.warned, NotificationLocale.th): (
        "แจ้งเตือนการชำระเงิน: กรุณาตรวจสอบวิธีการชำระเงิน",
        "การชำระเงินล่าสุดไม่สำเร็จ ระบบยังเปิดให้ใช้งานตามปกติในช่วงผ่อนผัน",
    ),
    (DunningStage.downgraded, NotificationLocale.en): (
        "Account downgraded to limited tier due to overdue invoice",
        "New paid runs are paused, while your existing data remains safe.",
    ),
    (DunningStage.downgraded, NotificationLocale.th): (
        "บัญชีถูกปรับลดสิทธิ์ชั่วคราวเนื่องจากมียอดค้างชำระ",
        "การสร้างงานใหม่ถูกพักชั่วคราว แต่ข้อมูลเดิมของคุณยังปลอดภัยและเข้าดูได้",
    ),
    (DunningStage.suspended, NotificationLocale.en): (
        "Workspace paused pending payment — your data is preserved",
        "Execution is paused due to overdue balance. Your data is retained safely.",
    ),
    (DunningStage.suspended, NotificationLocale.th): (
        "พื้นที่ทำงานถูกพักการใช้งานชั่วคราว — ข้อมูลของคุณยังคงอยู่ครบถ้วน",
        "ระบบพักการประมวลผลชั่วคราวเนื่องจากค้างชำระ โดยไม่มีการลบข้อมูลลูกค้า",
    ),
}


def build_dunning_notice(
    state: DunningState,
    *,
    locale: NotificationLocale = NotificationLocale.en,
    data_retention_days: int = 90,
    now: datetime | None = None,
) -> DunningNotice:
    """Build a soft-dunning notice; never deletes data within retention window."""
    if state.stage == DunningStage.ok:
        return DunningNotice(
            owner=state.owner,
            stage=state.stage,
            locale=locale,
            subject="",
            body="",
            allow_read_only_access=True,
            can_delete_customer_data=False,
        )

    subject, body = _MESSAGES[(state.stage, locale)]
    ts = now or utc_now()
    within_retention = True
    if state.first_failed_at is not None:
        within_retention = (ts - state.first_failed_at) < timedelta(
            days=data_retention_days
        )

    return DunningNotice(
        owner=state.owner,
        stage=state.stage,
        locale=locale,
        subject=subject,
        body=body,
        allow_read_only_access=True,
        can_delete_customer_data=not within_retention,
    )


__all__ = ["DunningNotice", "NotificationLocale", "build_dunning_notice"]
