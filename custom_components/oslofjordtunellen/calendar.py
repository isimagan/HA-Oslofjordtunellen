"""Read-only E134 closures, works and other scheduled traffic measures."""

from datetime import UTC, datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent

from .entity import TrafficEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PlannedCalendar(entry.runtime_data, "planned_events")])


class PlannedCalendar(TrafficEntity, CalendarEntity):
    _attr_icon = "mdi:calendar-clock"

    @property
    def available(self):
        return super().available and self.coordinator.data.events is not None

    def _convert(self, item):
        norwegian = self.hass.config.language in ("nb", "no", "nn")
        labels = {
            "closure": ("Road closed", "Stengt"),
            "work": ("Roadworks", "Veiarbeid"),
            "event": ("Traffic regulation", "Trafikkregulering"),
        }
        suffix = {
            "both": ("both directions", "begge retninger"),
            "drammen": ("towards Drammen", "mot Drammen"),
            "drobak": ("towards Drøbak", "mot Drøbak"),
        }
        title = labels[item.kind][norwegian]
        if item.towards:
            title += " – " + suffix[item.towards][norwegian]
        if "Gullhaug" in item.location and "Verpenbrua" in item.location:
            title += " (Gullhaug–Verpenbrua)"
        elif "Månakrysset" in item.location and "Oslofjordtunnelen" in item.location:
            title += " (Måna)"
        return CalendarEvent(
            start=item.start,
            end=item.end,
            summary=title,
            location=item.location,
            description=item.description,
            uid=item.uid,
        )

    @property
    def event(self):
        if not self.available:
            return None
        now = datetime.now(UTC)
        return next(
            (self._convert(e) for e in self.coordinator.data.events if e.end > now),
            None,
        )

    async def async_get_events(self, hass, start_date, end_date):
        if not self.available:
            return []
        return [
            self._convert(e)
            for e in self.coordinator.data.events
            if e.start < end_date and e.end > start_date
        ]
