"""Admin overview response (added 2026-11-26)."""

from pydantic import BaseModel

from app.modules.customers.schemas import CustomerAdminOut
from app.modules.overview.service import Overview
from app.modules.quotes.schemas import QuoteAdminOut


class OverviewAdminOut(BaseModel):
    new_requests: int  # quotes with status requested
    trial: int  # customers in their trial, waiting for approval
    trial_expired: int  # trial over, blocked until approved
    approved_customers: int
    active_bearings: int
    recent_quotes: list[QuoteAdminOut]  # newest first
    awaiting_approval: list[CustomerAdminOut]  # trial_expired first, then trial

    @classmethod
    def from_overview(cls, overview: Overview) -> "OverviewAdminOut":
        counts = overview.counts
        return cls(
            new_requests=counts.new_requests,
            trial=counts.trial,
            trial_expired=counts.trial_expired,
            approved_customers=counts.approved,
            active_bearings=counts.active_bearings,
            recent_quotes=[QuoteAdminOut.from_row(r) for r in overview.recent_quotes],
            awaiting_approval=[
                CustomerAdminOut.from_model(c, status) for c, status in overview.awaiting_approval
            ],
        )
