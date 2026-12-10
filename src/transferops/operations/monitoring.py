"""As-of deadline calculations and conservative operational risk alerts."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
ACTION_TYPES = (
    "DIVIDEND",
    "SPLIT",
    "REVERSE_SPLIT",
    "MERGER",
    "SPIN_OFF",
    "DELISTING",
    "IDENTIFIER_CHANGE",
)
SEVERITY = {"CRITICAL": 0, "HIGH": 1, "REVIEW": 2, "MONITOR": 3}
ACCOUNT_TYPES = {"INVEST", "STOCKS_ISA", "CASH_ISA"}


@dataclass(frozen=True)
class Calendar:
    start: date
    end: date
    holidays: frozenset[date]

    def check(self, day: date) -> None:
        if not self.start <= day <= self.end:
            raise ValueError("Unsupported calendar date")

    def add(self, start: date, days: int, business: bool) -> date:
        self.check(start)
        if days <= 0:
            raise ValueError("Positive deadline required")
        day = start
        for _ in range(days):
            day += timedelta(days=1)
            self.check(day)
            while business and (day.weekday() >= 5 or day in self.holidays):
                day += timedelta(days=1)
                self.check(day)
        return day


def local_day(value: datetime) -> date:
    if value.utcoffset() is None:
        raise ValueError("Timezone-aware evidence required")
    return value.astimezone(LONDON).date()


@dataclass(frozen=True)
class Policy:
    policy_id: str
    days: int
    business: bool
    classification: str
    clock: str


POLICIES = {
    "DLP-001": Policy("DLP-001", 21, False, "BROKER_SERVICE_TARGET", "VALIDATED_REQUEST"),
    "DLP-002": Policy("DLP-002", 30, False, "GUIDANCE_BASED_TARGET", "VALIDATED_REQUEST"),
    "DLP-003": Policy("DLP-003", 15, True, "GUIDANCE_TIMETABLE", "RECEIVING_INSTRUCTION"),
    "DLP-004": Policy("DLP-004", 30, False, "GUIDANCE_TIMETABLE", "TRANSFER_EFFECTIVE"),
    "DLP-005": Policy("DLP-005", 7, False, "BROKER_STATUS_REFERENCE", "AWAITING_CASH"),
}


def route_policy(source: str, destination: str) -> Policy:
    if source not in ACCOUNT_TYPES or destination not in ACCOUNT_TYPES:
        raise ValueError("Unsupported account route")
    if source == destination == "INVEST":
        return POLICIES["DLP-001"]
    if "INVEST" in (source, destination):
        raise ValueError("Incompatible account route")
    if source == destination == "CASH_ISA":
        return POLICIES["DLP-003"]
    return POLICIES["DLP-002"]


@dataclass(frozen=True)
class ClockEvidence:
    kind: str
    effective: datetime
    recorded: datetime


@dataclass(frozen=True)
class Deadline:
    due: date | None
    status: str


def evaluate_deadline(
    policy: Policy,
    calendar: Calendar,
    as_of: datetime,
    evidence: ClockEvidence | None,
    *,
    completed: datetime | None = None,
) -> Deadline:
    observation = local_day(as_of)
    if evidence is None:
        return Deadline(None, "MISSING_CLOCK_EVIDENCE")
    local_day(evidence.effective)
    local_day(evidence.recorded)
    if (
        evidence.kind != policy.clock
        or evidence.recorded < evidence.effective
        or evidence.recorded > as_of
        or evidence.effective > as_of
    ):
        return Deadline(None, "INVALID_OR_NOT_VISIBLE_CLOCK")
    try:
        due = calendar.add(local_day(evidence.effective), policy.days, policy.business)
        calendar.check(observation)
    except ValueError:
        return Deadline(None, "CALENDAR_REVIEW")
    if completed is not None:
        end = local_day(completed)
        if completed < evidence.effective or completed > as_of:
            return Deadline(due, "INVALID_COMPLETION_EVIDENCE")
        return Deadline(due, "COMPLETED_LATE" if end > due else "COMPLETED_ON_TIME")
    if observation > due:
        return Deadline(due, "OVERDUE")
    if observation == due:
        return Deadline(due, "DUE_TODAY")
    return Deadline(due, "DUE_SOON" if (due - observation).days <= 3 else "OPEN")


@dataclass(frozen=True)
class TransferWindow:
    transfer_id: str
    requested: datetime
    observed: datetime
    source_type: str
    destination_type: str

    @property
    def age(self) -> int:
        request_day = local_day(self.requested)
        observation_day = local_day(self.observed)
        if self.observed < self.requested:
            raise ValueError("Invalid transfer observation window")
        return (observation_day - request_day).days


@dataclass(frozen=True)
class Action:
    action_id: str
    instrument_id: str
    kind: str
    announced: datetime
    effective: datetime
    received: datetime

    def validate(self) -> None:
        for value in (self.announced, self.effective, self.received):
            local_day(value)
        if (
            not self.action_id
            or not self.instrument_id
            or self.kind not in ACTION_TYPES
            or self.announced > self.effective
            or self.received < self.announced
        ):
            raise ValueError("Invalid corporate action evidence")


@dataclass(frozen=True)
class Leg:
    instruction_id: str
    transfer_id: str
    instrument_id: str | None
    outcome: str


@dataclass(frozen=True)
class Alert:
    action_id: str
    instruction_id: str
    transfer_id: str
    instrument_id: str
    kind: str
    timing: str
    financial_outcome: str


def action_alerts(
    transfers: list[TransferWindow],
    legs: list[Leg],
    actions: list[Action],
) -> list[Alert]:
    windows = {row.transfer_id: row for row in transfers}
    if len(windows) != len(transfers):
        raise ValueError("Duplicate transfer")
    if len({row.instruction_id for row in legs}) != len(legs):
        raise ValueError("Duplicate instruction")
    if len({row.action_id for row in actions}) != len(actions):
        raise ValueError("Duplicate corporate action")
    index: dict[str, list[Action]] = defaultdict(list)
    for action in actions:
        action.validate()
        index[action.instrument_id].append(action)
    result: list[Alert] = []
    for leg in legs:
        if leg.transfer_id not in windows:
            raise ValueError("Orphan instruction")
        window = windows[leg.transfer_id]
        _ = window.age
        if leg.instrument_id is None:
            continue
        for action in index.get(leg.instrument_id, []):
            if action.received > window.observed or action.announced > window.observed:
                continue
            if action.effective < window.requested:
                continue
            if action.effective > window.observed + timedelta(days=7):
                continue
            timing = "IN_WINDOW" if action.effective <= window.observed else "UPCOMING_7D"
            result.append(
                Alert(
                    action.action_id,
                    leg.instruction_id,
                    leg.transfer_id,
                    leg.instrument_id,
                    action.kind,
                    timing,
                    leg.outcome,
                )
            )
    return sorted(result, key=lambda row: (row.transfer_id, row.instruction_id, row.action_id))


@dataclass(frozen=True)
class Item:
    item_id: str
    transfer_id: str
    instruction_id: str | None
    reason: str
    severity: str


@dataclass(frozen=True)
class RankedItem:
    rank: int
    item: Item
    age_days: int
    linked_action_count: int
    rationale: str


def rank_items(
    items: list[Item],
    windows: list[TransferWindow],
    alerts: list[Alert],
) -> list[RankedItem]:
    ages = {row.transfer_id: row.age for row in windows}
    if len(ages) != len(windows) or len({row.item_id for row in items}) != len(items):
        raise ValueError("Duplicate monitoring identity")
    counts: dict[str, set[str]] = defaultdict(set)
    for alert in alerts:
        if alert.transfer_id not in ages:
            raise ValueError("Orphan alert")
        counts[alert.transfer_id].add(alert.action_id)
    for item in items:
        if item.transfer_id not in ages or item.severity not in SEVERITY:
            raise ValueError("Invalid investigation item")
    ordered = sorted(
        items,
        key=lambda item: (
            SEVERITY[item.severity],
            -len(counts[item.transfer_id]),
            -ages[item.transfer_id],
            item.item_id,
        ),
    )
    return [
        RankedItem(
            i,
            item,
            ages[item.transfer_id],
            len(counts[item.transfer_id]),
            "SEVERITY_THEN_ACTION_COUNT_THEN_REQUEST_AGE_THEN_ID",
        )
        for i, item in enumerate(ordered, 1)
    ]
