import unittest

import tests.unit.qolsysgw.qolsys.testenv  # noqa: F401

from qolsys.partition import QolsysPartition
from qolsys.sensors import QolsysSensorDoorWindow
from qolsys.sensors import QolsysSensorMotion
from qolsys.sensors import QolsysSensorPanelMotion


class TestUnitQolsysSensors(unittest.TestCase):

    def _make_partition(self):
        return QolsysPartition(
            partition_id=0,
            name='SYSTEM',
            status='DISARM',
            secure_arm=False,
        )

    def _make_sensor(self, cls, status='Closed', zone_id=35, sensor_id='128-5904', name='Garage Motion'):
        return cls(
            sensor_id=sensor_id,
            name=name,
            group='awaydelaymotion',
            status=status,
            state='0',
            zone_id=zone_id,
            zone_type=2,
            zone_physical_type=2,
            zone_alarm_type=10,
            partition_id=0,
            partition=self._make_partition(),
        )

    def test_unit_motion_repeated_open_does_not_tamper_and_single_closed_clears(self):
        sensor = self._make_sensor(QolsysSensorMotion)
        events = []
        sensor.register(
            self,
            callback=lambda obj, change, prev_value=None, new_value=None: events.append(
                (change, prev_value, new_value)
            ),
        )

        sensor.open()
        sensor.open()
        sensor.open()

        self.assertTrue(sensor.is_open)
        self.assertFalse(sensor.tampered)
        self.assertEqual(
            [(QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Closed', 'Open')],
            events,
        )

        sensor.closed()

        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)
        self.assertEqual(
            [
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Closed', 'Open'),
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Open', 'Closed'),
            ],
            events,
        )

    def test_unit_motion_subsequent_open_closed_cycles_and_duplicate_closed(self):
        sensor = self._make_sensor(QolsysSensorMotion)
        events = []
        sensor.register(
            self,
            callback=lambda obj, change, prev_value=None, new_value=None: events.append(
                (change, prev_value, new_value)
            ),
        )

        # First cycle with retriggering while open
        sensor.open()
        sensor.open()
        sensor.closed()
        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)

        # Duplicate closed is an idempotent no-op (no extra status notification)
        sensor.closed()
        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)
        self.assertEqual(
            [
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Closed', 'Open'),
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Open', 'Closed'),
            ],
            events,
        )

        # Second normal cycle must not trap the sensor open
        sensor.open()
        self.assertTrue(sensor.is_open)
        self.assertFalse(sensor.tampered)

        sensor.closed()
        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)
        self.assertEqual(
            [
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Closed', 'Open'),
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Open', 'Closed'),
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Closed', 'Open'),
                (QolsysSensorMotion.NOTIFY_UPDATE_STATUS, 'Open', 'Closed'),
            ],
            events,
        )

    def test_unit_motion_closed_clears_status_even_if_tampered_was_set(self):
        sensor = self._make_sensor(QolsysSensorMotion, status='Open')
        sensor.tampered = True

        sensor.closed()

        self.assertTrue(sensor.is_closed)
        # closed() only updates status and does not fabricate a tamper clear
        self.assertTrue(sensor.tampered)

    def test_unit_panel_motion_inherits_non_tampering_retrigger_behavior(self):
        sensor = self._make_sensor(
            QolsysSensorPanelMotion,
            zone_id=39,
            sensor_id='001-0011',
            name='Panel Motion',
        )

        sensor.open()
        sensor.open()
        self.assertTrue(sensor.is_open)
        self.assertFalse(sensor.tampered)

        sensor.closed()
        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)

    def test_unit_door_window_preserves_tamper_heuristic(self):
        sensor = self._make_sensor(
            QolsysSensorDoorWindow,
            zone_id=12,
            sensor_id='109-4376',
            name='Garage Door',
        )

        sensor.open()
        self.assertTrue(sensor.is_open)
        self.assertFalse(sensor.tampered)

        sensor.open()
        self.assertTrue(sensor.is_open)
        self.assertTrue(sensor.tampered)

        sensor.closed()
        self.assertTrue(sensor.is_open)
        self.assertFalse(sensor.tampered)

        sensor.closed()
        self.assertTrue(sensor.is_closed)
        self.assertFalse(sensor.tampered)
