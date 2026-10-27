"""Who may use the app: the one access rule for customers (BR-2, as changed for sign-up).

A customer has access when the account is active AND either approved by an admin or still in
its trial. Expiry is computed, never stored: nothing has to flip a flag when the trial ends.

Applied in the request guard's SQL (every request), login, set-password and token refresh.
The WhatsApp bot (B5) must apply the same rule when it resolves a customer by phone.
"""

from datetime import datetime
from typing import Literal

from sqlalchemy import ColumnElement, and_, or_

from app.modules.customers.models import Customer

type AccessStatus = Literal["approved", "trial", "trial_expired", "deactivated"]

ACCESS_STATUSES: tuple[AccessStatus, ...] = ("approved", "trial", "trial_expired", "deactivated")


def access_status(customer: Customer, now: datetime) -> AccessStatus:
    if not customer.is_active:
        return "deactivated"
    if customer.approved_at is not None:
        return "approved"
    if customer.trial_ends_at is not None and customer.trial_ends_at > now:
        return "trial"
    return "trial_expired"


def has_access(customer: Customer, now: datetime) -> bool:
    return access_status(customer, now) in ("approved", "trial")


def has_access_clause(now: datetime) -> ColumnElement[bool]:
    """has_access() as SQL, for queries that must filter in the database."""
    return and_(
        Customer.is_active.is_(True),
        or_(Customer.approved_at.is_not(None), Customer.trial_ends_at > now),
    )


def access_status_clause(status: AccessStatus, now: datetime) -> ColumnElement[bool]:
    """Rows whose access_status() is `status`, for the admin list filter."""
    active = Customer.is_active.is_(True)
    if status == "deactivated":
        return Customer.is_active.is_(False)
    if status == "approved":
        return and_(active, Customer.approved_at.is_not(None))
    in_trial = Customer.trial_ends_at > now
    if status == "trial":
        return and_(active, Customer.approved_at.is_(None), in_trial)
    return and_(
        active,
        Customer.approved_at.is_(None),
        or_(Customer.trial_ends_at.is_(None), Customer.trial_ends_at <= now),
    )
