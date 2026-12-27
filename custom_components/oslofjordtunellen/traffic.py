"""Evaluate active DATEX II records for the E134 corridor in local road time."""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

OSLO = ZoneInfo("Europe/Oslo")
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
CLOSED = {
    "roadClosed",
    "carriagewayClosures",
    "carriagewayClosed",
    "overnightClosures",
    "roadBlocked",
}
LIMITED = {
    "laneClosures",
    "laneClosed",
    "lanesBlocked",
    "contraflow",
    "trafficBeingManuallyDirected",
    "temporaryTrafficLights",
    "intermittentShortTermClosures",
    "singleAlternateLineTraffic",
    "alternatingOneWayTraffic",
    "roadPartiallyBlocked",
    "narrowLanes",
    "trafficHeld",
    "oneLaneClosed",
}
INCIDENT = {
    "accidentType",
    "vehicleObstructionType",
    "environmentalObstructionType",
    "generalObstructionType",
    "infrastructureDamageType",
    "obstructionType",
    "disturbanceActivityType",
    "animalPresenceType",
    "abnormalTrafficType",
    "publicEventType",
    "accidentCause",
    "vehicleInvolved",
    "obstructionOnTheRoad",
}
BOTH = {"drammen", "drobak"}


@dataclass(frozen=True)
class Snapshot:
    status: str | None
    roadworks: bool
    traffic_incident: bool
    events: tuple | None = ()


def values(obj, key):
    """Find nested DATEX fields without depending on the location method."""
    if isinstance(obj, list):
        for item in obj:
            yield from values(item, key)
    elif isinstance(obj, dict):
        for name, item in obj.items():
            if name == key and item is not None:
                yield item
            elif isinstance(item, (list, dict)):
                yield from values(item, key)


def in_window(now, start, end):
    return (not start or datetime.fromisoformat(start) <= now) and (
        not end or now < datetime.fromisoformat(end)
    )


def period_matches(period, now):
    if not in_window(now, period.get("startOfPeriod"), period.get("endOfPeriod")):
        return False
    rules = period.get("recurringDayWeekMonthPeriod") or []
    if any(any(v for k, v in rule.items() if k != "applicableDay") for rule in rules):
        raise ValueError("Unsupported calendar constraint")
    days = {day["value"] for group in values(rules, "applicableDay") for day in group}
    local = now.astimezone(OSLO)

    def allowed(date):
        return not days or DAYS[date.weekday()] in days

    slots = period.get("recurringTimePeriodOfDay") or []
    if not slots:
        return allowed(local)
    for slot in slots:
        start = time.fromisoformat(slot["startTimeOfPeriod"]).replace(tzinfo=None)
        end = time.fromisoformat(slot["endTimeOfPeriod"]).replace(tzinfo=None)
        clock = local.time()
        if start <= clock and (clock < end or start > end) and allowed(local):
            return True
        if start > end and clock < end and allowed(local - timedelta(days=1)):
            return True
    return False


def active(validity, now):
    state = validity["validityStatus"]["value"]
    if state == "suspended":
        return False
    if state == "active":
        return True
    if state != "definedByValidityTimeSpec":
        raise ValueError("Unknown validity status")
    spec = validity["validityTimeSpecification"]
    if not in_window(now, spec["overallStartTime"], spec.get("overallEndTime")):
        return False
    periods = spec.get("validPeriod") or []
    return (not periods or any(period_matches(p, now) for p in periods)) and not any(
        period_matches(p, now) for p in spec.get("exceptionPeriod") or []
    )


def direction(location):
    codes = {item["value"] for item in values(location, "alertCAffectedDirection")}
    if codes == {"both"}:
        return BOTH
    # Aligned/opposite are relative to the location table, not compass directions.
    text = " ".join(
        v["value"]
        for d in values(location, "locationDescription")
        for v in d["values"]["value"]
    ).casefold()
    if "begge retninger" in text:
        return BOTH
    for name, targets in [
        ("drammen", "drammen|røyken|verpen|gullhaug|lier"),
        ("drobak", "drøbak|måna|vassum|e6|frogn"),
    ]:
        if re.search(rf"\bmot (?:{targets})\b", text):
            return {name}
    return set()


def evaluate(payload, now):
    """Combine restrictions across records while keeping the two flags independent."""
    features = payload["features"]
    if payload["type"] != "FeatureCollection" or int(payload["numberMatched"]) != len(
        features
    ):
        raise ValueError("Incomplete WFS response")

    # pubId identifies the published dataset and can remain unchanged between
    # requests. Only the collection timestamp dates this WFS response.
    stamp = datetime.fromisoformat(payload["timeStamp"])
    if stamp.utcoffset() is None:
        raise ValueError("WFS timestamp has no time zone")
    age = now.timestamp() - stamp.timestamp()
    if not -120 <= age <= 600:
        raise ValueError(
            f"WFS response timestamp {stamp.isoformat()} (age {age:.0f}s) outside accepted range"
        )
    works = incident = limited = unknown = False
    closed = set()
    for feature in features:
        props = feature["properties"]
        if not props["data"]:
            raise ValueError("Missing DATEX data")
        for data in props["data"]:
            records = data["datex"]["situationRecord"]
            if not records:
                raise ValueError("Empty situation")
            for record in records:
                location = record["locationReference"]
                roads = {
                    str(n).replace(" ", "").upper()
                    for n in values(location, "roadNumber")
                }
                if not roads:
                    raise ValueError("Missing road number")
                if "E134" not in roads or not active(record["validity"], now):
                    continue
                works |= bool(
                    record.get("roadMaintenanceType")
                    or record.get("constructionWorkType")
                    or record.get("roadworksIdentifier")
                )
                incident |= any(record.get(k) for k in INCIDENT)
                actions = {
                    (record.get(k) or {}).get("value")
                    for k in (
                        "roadOrCarriagewayOrLaneManagementType",
                        "generalNetworkManagementType",
                    )
                }
                if actions & CLOSED:
                    affected = direction(location)
                    unknown |= not affected
                    closed.update(affected)
                limited |= bool(actions & LIMITED)
    if closed == BOTH:
        status = "closed"
    elif unknown:
        status = None
    elif closed:
        status = "closed_towards_" + next(iter(closed))
    else:
        status = "restricted" if limited else "open"
    return Snapshot(status, works, incident)
