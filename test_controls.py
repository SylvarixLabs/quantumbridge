import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

spec=importlib.util.spec_from_file_location('qb',Path(__file__).with_name('quantumbridge.py'))
qb=importlib.util.module_from_spec(spec); spec.loader.exec_module(qb)


def report(action,value=0):
    return qb.DISC_HEADER+bytes([action,value])+bytes(47)


class Controls(unittest.TestCase):
    def setUp(self):
        self.audio=Mock(master=34,balance=0)
        self.osd=Mock()
        self.controller=qb.Controller(self.audio,self.osd)

    def test_press_release_and_rotation(self):
        self.controller.handle_report(report(1))
        self.audio.rotate_balance.assert_not_called()
        self.osd.show.assert_not_called()
        self.controller.handle_report(report(3,1))
        self.audio.rotate_balance.assert_called_once_with(1)
        self.osd.show.assert_called_once_with(0,34)
        self.audio.rotate_master.assert_not_called()
        self.controller.handle_report(report(2))
        self.controller.handle_report(report(3,255))
        self.audio.rotate_master.assert_called_once_with(-1)
        self.assertEqual(self.osd.show.call_count,1)

    def test_invalid_reports_ignored(self):
        for data in (b'',bytes(64),report(3,2),report(3,1)+b'!'):
            self.controller.handle_report(data)
        self.audio.rotate_master.assert_not_called()
        self.osd.show.assert_not_called()

    def test_gain_curve(self):
        self.assertEqual(qb.balance_gains(0),(1,1))
        self.assertEqual(qb.balance_gains(-100),(1,0))
        self.assertEqual(qb.balance_gains(100),(0,1))
        self.assertEqual(qb.balance_gains(50),(.125,1))
        self.assertEqual(qb.balance_gains(-50),(1,.125))


if __name__=='__main__': unittest.main()
