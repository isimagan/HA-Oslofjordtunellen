"""Calendar expansion tests, independent of Home Assistant."""

import sys
import unittest
from datetime import timedelta
from pathlib import Path
from types import ModuleType

from test_traffic import NOW, record

package = ModuleType("test_component")
package.__path__ = [
    str(Path(__file__).resolve().parents[1] / "custom_components" / "oslofjordtunellen")
]
sys.modules["test_component"] = package
from test_component.schedule import planned_events


def events(*records, now=NOW):
    return planned_events(
        {
            "features": [
                {
                    "properties": {
                        "data": [{"datex": {"id": "one", "situationRecord": records}}]
                    }
                }
            ]
        },
        now,
    )


def plan(action="roadClosed", **kwargs):
    r = record(action, **kwargs)
    r["situationRecordCreationTime"] = (NOW - timedelta(days=1)).isoformat()
    r["validity"]["validityTimeSpecification"] = {
        "overallStartTime": NOW.isoformat(),
        "overallEndTime": (NOW + timedelta(days=3)).isoformat(),
    }
    return r


class ScheduleTests(unittest.TestCase):
    def test_coincident_parts(self):
        items = events(plan(None, roadMaintenanceType=["roadworks"]), plan())
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0].kind, items[0].towards), ("closure", "both"))

    def test_omissions(self):
        r = plan()
        r["validity"]["validityStatus"]["value"] = "suspended"
        self.assertFalse(events(r, plan(road="F289"), record("roadClosed")))
        self.assertFalse(events(plan(), now=NOW + timedelta(days=3)))

    def test_nights(self):
        r = plan()
        spec = r["validity"]["validityTimeSpecification"]
        spec["validPeriod"] = [
            {
                "recurringDayWeekMonthPeriod": [
                    {"applicableDay": [{"value": "sunday"}, {"value": "monday"}]}
                ],
                "recurringTimePeriodOfDay": [
                    {
                        "startTimeOfPeriod": "22:00:00+01:00",
                        "endTimeOfPeriod": "05:30:00+01:00",
                    }
                ],
            }
        ]
        items = events(r)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].start, NOW + timedelta(hours=12))
        self.assertEqual(items[0].end, NOW + timedelta(hours=19, minutes=30))
        self.assertEqual(items, events(r, now=NOW + timedelta(hours=15)))
        self.assertEqual(events(r, now=items[0].end), items[1:])

    def test_exception(self):
        r = plan()
        spec = r["validity"]["validityTimeSpecification"]
        spec["exceptionPeriod"] = [
            {
                "startOfPeriod": (NOW + timedelta(hours=6)).isoformat(),
                "endOfPeriod": (NOW + timedelta(hours=7)).isoformat(),
            }
        ]
        first, second = events(r)
        self.assertEqual(second.start - first.end, timedelta(hours=1))

    def test_daylight_saving(self):
        r = plan()
        r["validity"]["validityTimeSpecification"] = {
            "overallStartTime": "2027-03-27T19:00:00+01:00",
            "overallEndTime": "2027-03-28T08:00:00+02:00",
            "validPeriod": [
                {
                    "recurringTimePeriodOfDay": [
                        {"startTimeOfPeriod": "22:00:00", "endTimeOfPeriod": "05:00:00"}
                    ]
                }
            ],
        }
        (item,) = events(r)
        self.assertEqual(item.end - item.start, timedelta(hours=6))
