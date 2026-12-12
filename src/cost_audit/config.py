"""Audit settings. Every threshold that drives a dollar estimate lives here, so a reviewer can see
exactly what assumption produced a number and change it."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TAG = re.compile(r"^[A-Za-z0-9_.:/=+\-@ ]+$")


@dataclass
class AuditConfig:
    # Where the system tables live. "system" on Databricks; tests point this at a local catalog.
    catalog: str = "system"

    # Audit window: [end_date - lookback_days, end_date). end_date defaults to today (exclusive).
    lookback_days: int = 30
    end_date: dt.date | None = None

    # Pricing. System tables carry list prices; pass your negotiated discount to get closer to invoice.
    currency_code: str = "USD"
    discount_rate: float = 0.0

    # Tags
    tag_key: str = "team"                       # breakdown key for the spend-by-tag table
    required_tags: list[str] = field(default_factory=lambda: ["team"])

    # Utilization thresholds (percent)
    idle_cpu_pct: float = 5.0                   # cluster-average CPU below this = idle minute
    low_cpu_pct: float = 30.0                   # busy minute counted as "low" in cluster stats

    # Assumptions behind dollar estimates
    target_autoterm_minutes: int = 20           # recommended all-purpose auto-termination
    max_autoterm_minutes: int = 60              # config finding above this
    default_jobs_price_ratio: float = 0.30      # jobs/all-purpose DBU price when list_prices can't match SKUs
    target_auto_stop_minutes: int = 10          # SQL warehouse auto-stop
    assumed_idle_hours_if_off: float = 4.0

    # Report
    top_n: int = 10

    def __post_init__(self) -> None:
        if not _IDENT.match(self.catalog):
            raise ValueError(f"catalog must be a plain identifier, got {self.catalog!r}")
        if not 1 <= int(self.lookback_days) <= 365:
            raise ValueError("lookback_days must be between 1 and 365")
        if not 0 <= float(self.discount_rate) < 1:
            raise ValueError("discount_rate must be in [0, 1)")
        if isinstance(self.required_tags, str):
            self.required_tags = [t.strip() for t in self.required_tags.split(",") if t.strip()]
        for t in [self.tag_key, *self.required_tags]:
            if not _TAG.match(t) or "," in t:
                raise ValueError(f"invalid tag key {t!r}")
        if isinstance(self.end_date, str):
            self.end_date = dt.date.fromisoformat(self.end_date)

    @property
    def window_end(self) -> dt.date:
        return self.end_date or dt.date.today()

    @property
    def window_start(self) -> dt.date:
        return self.window_end - dt.timedelta(days=int(self.lookback_days))

    def sql_params(self) -> dict:
        """Values bound as named parameter markers (:name) in the SQL files."""
        p = {k: v for k, v in asdict(self).items()
             if k not in ("catalog", "end_date", "required_tags", "lookback_days", "top_n")}
        p["start_date"] = self.window_start.isoformat()
        p["end_date"] = self.window_end.isoformat()
        p["required_tags"] = ",".join(self.required_tags)
        return p
