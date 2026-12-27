"""Run with python -m unittest discover -s tests."""

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1] / "custom_components" / "oslofjordtunellen"
    ),
)
from traffic import Snapshot, evaluate

NOW = datetime.fromisoformat("2026-12-27T10:00:00+01:00")


def record(action=None, direction="both", road="E134", **kwargs):
    return dict(
        locationReference={
            "roadNumber": road,
            "alertCAffectedDirection": {"value": direction},
            "locationDescription": {
                "values": {"value": [{"value": "i retning mot " + direction}]}
            },
        },
        validity={
            "validityStatus": {"value": "definedByValidityTimeSpec"},
            "validityTimeSpecification": {
                "overallStartTime": "2026-12-01T00:00:00+01:00"
            },
        },
        roadOrCarriagewayOrLaneManagementType={"value": action},
        **kwargs,
    )


def check(*records, now=NOW):
    return evaluate(
        {
            "type": "FeatureCollection",
            "timeStamp": now.isoformat(),
            "numberMatched": 1,
            "features": [
                {
                    "properties": {
                        "pubId": int(now.timestamp()),
                        "data": [{"datex": {"situationRecord": records}}],
                    }
                }
            ],
        },
        now,
    )


class TrafficTests(unittest.TestCase):
    def test_roadworks(self):
        self.assertEqual(
            check(
                record("lanesDeviated", roadMaintenanceType=[{"value": "roadworks"}]),
                record(temporarySpeedLimit=40),
            ),
            Snapshot("open", True, False),
        )

    def test_directions(self):
        a, b = [record("roadClosed", d) for d in ["Drøbak", "Drammen"]]
        self.assertEqual(check(a).status, "closed_towards_drobak")
        self.assertEqual(check(b).status, "closed_towards_drammen")
        self.assertEqual(check(a, b).status, "closed")
        self.assertEqual(check(record("roadClosed")).status, "closed")
        self.assertIsNone(check(record("roadClosed", "aligned")).status)

    def test_incident(self):
        for key in [
            "accidentType",
            "vehicleObstructionType",
            "generalObstructionType",
            "environmentalObstructionType",
        ]:
            self.assertEqual(
                check(record(**{key: {"value": "example"}})),
                Snapshot("open", False, True),
            )

    def test_simultaneous(self):
        self.assertEqual(
            check(
                record("laneClosures", constructionWorkType="works"),
                record(accidentType=["collision"]),
            ),
            Snapshot("restricted", True, True),
        )

    def test_outside(self):
        self.assertEqual(
            check(
                record(
                    "roadClosed",
                    road="F289",
                    environmentalObstructionType="fallenTrees",
                )
            ),
            Snapshot("open", False, False),
        )

    def test_time(self):
        r = record("roadClosed")
        spec = r["validity"]["validityTimeSpecification"]
        spec["overallStartTime"] = (NOW + timedelta(hours=1)).isoformat()
        self.assertEqual(check(r).status, "open")
        spec["overallStartTime"] = NOW.isoformat()
        spec["overallEndTime"] = NOW.isoformat()
        self.assertEqual(check(r).status, "open")

    def test_overnight(self):
        r = record("roadClosed")
        r["validity"]["validityTimeSpecification"]["validPeriod"] = [
            {
                "recurringDayWeekMonthPeriod": [
                    {"applicableDay": [{"value": "sunday"}]}
                ],
                "recurringTimePeriodOfDay": [
                    {
                        "startTimeOfPeriod": "22:00:00+01:00",
                        "endTimeOfPeriod": "05:00:00+01:00",
                    }
                ],
            }
        ]
        for hours, expected in [
            (0, "open"),
            (12, "closed"),
            (16, "closed"),
            (19, "open"),
            (36, "open"),
        ]:
            self.assertEqual(
                check(r, now=NOW + timedelta(hours=hours)).status, expected
            )

    def test_unchanged_publication_is_not_a_stale_response(self):
        old = int((NOW - timedelta(minutes=11)).timestamp())
        data = {
            "features": [
                {
                    "properties": {
                        "pubId": old,
                        "data": [
                            {"datex": {"situationRecord": [record("roadClosed")]}}
                        ],
                    }
                }
            ],
            "type": "FeatureCollection",
            "numberMatched": 1,
            "timeStamp": NOW.isoformat(),
        }
        self.assertEqual(evaluate(data, NOW).status, "closed")
        data["timeStamp"] = (NOW - timedelta(minutes=11)).isoformat()
        data["features"][0]["properties"]["pubId"] = int(NOW.timestamp())
        with self.assertRaisesRegex(ValueError, "WFS response timestamp"):
            evaluate(data, NOW)

    def test_invalid_clock(self):
        for stamp in [NOW.replace(tzinfo=None), NOW + timedelta(minutes=3)]:
            with self.assertRaises(ValueError):
                evaluate(
                    {
                        "features": [],
                        "type": "FeatureCollection",
                        "numberMatched": 0,
                        "timeStamp": stamp.isoformat(),
                    },
                    NOW,
                )

    def test_bad_data(self):
        data = {
            "features": [],
            "type": "FeatureCollection",
            "timeStamp": NOW.isoformat(),
            "numberMatched": 0,
        }
        self.assertEqual(evaluate(data, NOW), Snapshot("open", False, False))
        with self.assertRaises(ValueError):
            evaluate(data, NOW + timedelta(minutes=11))
        with self.assertRaises(ValueError):
            evaluate(dict(data, numberMatched=1), NOW)
