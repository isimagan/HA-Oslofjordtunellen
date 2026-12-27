"""Expand dated work windows using the same validity rules as live traffic."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta

from .traffic import CLOSED, OSLO, active, direction, values


@dataclass(frozen=True)
class PlannedEvent:
    uid: str
    start: datetime
    end: datetime
    location: str
    description: str
    kind: str
    towards: str


def _windows(validity, now):
    """Find uninterrupted intervals. Evaluate changes at boundaries, not by polling."""
    spec = validity.get("validityTimeSpecification") or {}
    if validity["validityStatus"]["value"] == "suspended" or not spec.get(
        "overallStartTime"
    ):
        return
    start = datetime.fromisoformat(spec["overallStartTime"]).astimezone(UTC)
    periods = (spec.get("validPeriod") or []) + (spec.get("exceptionPeriod") or [])
    end = spec.get("overallEndTime")
    if not end and not spec.get("validPeriod"):
        return  # No known end: don't invent a reopening.
    end = datetime.fromisoformat(end).astimezone(UTC) if end else None
    if end and end <= now:
        return
    if not periods:
        if end and start < end:
            yield start, end
        return

    horizon = now + timedelta(days=366)
    bounds = {start}
    if end:
        bounds.add(end)
    for period in periods:
        for key in ("startOfPeriod", "endOfPeriod"):
            if period.get(key):
                bounds.add(datetime.fromisoformat(period[key]).astimezone(UTC))
        slots = period.get("recurringTimePeriodOfDay") or []
        if not slots and not period.get("recurringDayWeekMonthPeriod"):
            continue
        clocks = {time.min}
        for slot in slots:
            for key in ("startTimeOfPeriod", "endTimeOfPeriod"):
                clocks.add(time.fromisoformat(slot[key]).replace(tzinfo=None))
        day = max(start, now - timedelta(days=8)).astimezone(OSLO).date()
        last = min(end or horizon, horizon).astimezone(OSLO).date() + timedelta(days=1)
        while day <= last:
            for clock in clocks:
                bounds.add(datetime.combine(day, clock, OSLO).astimezone(UTC))
            day += timedelta(days=1)
    opened = None
    for point in sorted(bounds):
        if point < start or point > horizon + timedelta(days=2):
            continue
        if active(validity, point):
            if opened is None:
                opened = point
        elif opened is not None:
            if point > now and opened < horizon:
                yield opened, point
            opened = None


def _text(obj):
    items = (obj or {}).get("values", {}).get("value", [])
    return next(
        (v["value"] for v in items if v.get("lang") in ("no", "nb")),
        items[0]["value"] if items else "",
    )


def planned_events(payload, now):
    """Group matching work, speed and closure records into one calendar item."""
    groups = {}
    for feature in payload["features"]:
        props = feature["properties"]
        for data in props["data"]:
            situation = data["datex"]
            identity = situation.get("id") or props.get("recordId")
            for record in situation["situationRecord"]:
                location = record["locationReference"]
                if not any(
                    str(n).replace(" ", "").upper() == "E134"
                    for n in values(location, "roadNumber")
                ):
                    continue
                validity = record["validity"]
                created = record.get("situationRecordCreationTime")
                for start, end in _windows(validity, now):
                    # Keep a planned event visible during its active window.
                    if start <= now and (
                        not created or datetime.fromisoformat(created) >= start
                    ):
                        continue
                    groups.setdefault((identity, start, end), []).append(record)
    events = []
    for (identity, start, end), records in groups.items():
        closures = [
            r
            for r in records
            if (r.get("roadOrCarriagewayOrLaneManagementType") or {}).get("value")
            in CLOSED
        ]
        works = any(
            r.get("roadMaintenanceType")
            or r.get("constructionWorkType")
            or r.get("roadworksIdentifier")
            for r in records
        )
        kind = "closure" if closures else "work" if works else "event"
        relevant = closures or records
        directions = set().union(*(direction(r["locationReference"]) for r in relevant))
        towards = "both" if len(directions) == 2 else next(iter(directions), "")
        location = next(
            (
                _text(d)
                for r in relevant
                for d in values(r["locationReference"], "locationDescription")
                if _text(d)
            ),
            "E134",
        )
        messages = dict.fromkeys(
            _text(c.get("comment")).replace("|", "\n")
            for r in records
            for c in r.get("generalPublicComment") or []
        )
        events.append(
            PlannedEvent(
                f"{identity}-{int(start.timestamp())}-{int(end.timestamp())}",
                start,
                end,
                location,
                "\n".join(filter(None, messages)),
                kind,
                towards,
            )
        )
    return tuple(sorted(events, key=lambda e: (e.start, e.end, e.uid)))
