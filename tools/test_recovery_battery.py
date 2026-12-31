#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the OrangeFox DataManager gauge reader and exercise the three UI keys."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parent / 'patches/orangefox-recovery-battery.patch'


@unittest.skipUnless(os.name == 'posix' and os.environ.get('CETUS_RECOVERY_SOURCE'),
                     'requires the pinned OrangeFox core and a Linux C++ compiler')
class OrangeFoxBattery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ['CETUS_RECOVERY_SOURCE']).resolve(strict=True)
        if not (root / 'orangefox.mk').is_file():
            raise ValueError('Expected the pinned OrangeFox recovery core')
        tmp = tempfile.TemporaryDirectory(prefix='fox gauges ')
        cls.addClassCleanup(tmp.cleanup)
        cls.tree = Path(tmp.name)
        for f in ('Android.mk', 'data.cpp'):
            shutil.copyfile(root / f, cls.tree / f)
        subprocess.run(['git', 'init', '-q'], cwd=cls.tree, check=True)

        def apply(*options, check=True):
            return subprocess.run(['git', 'apply', *options, str(PATCH)], cwd=cls.tree,
                                  capture_output=True, check=check, timeout=30)

        if apply('--check', check=False).returncode == 0:
            apply()
        apply('--check', '--reverse')
        make = (cls.tree / 'Android.mk').read_text()
        if 'ifeq ($(TARGET_DEVICE),cetus)\n\tLOCAL_CFLAGS += -DOF_CETUS_BATTERY_GAUGES\nendif' not in make:
            raise ValueError('Missing device-specific build guard')
        text = (cls.tree / 'data.cpp').read_text()
        start = text.index('#ifdef OF_CETUS_BATTERY_GAUGES')
        end = text.index('// Magic Values', start)
        branch = text.index('#ifdef OF_CETUS_BATTERY_GAUGES', end)
        body = text[branch:text.index('#else', branch)]
        if 'value = cetus_battery_value("/sys/class/power_supply/", varName);' not in body:
            raise ValueError('OrangeFox does not use the gauge reader')
        for name in ('tw_battery', 'tw_battery_charge', 'charging_now'):
            if 'varName == "' + name + '"' not in body:
                raise ValueError('Missing UI binding: ' + name)
        code = r'''
#include <stdio.h>
#include <string>
#include <time.h>
static time_t tick = 0;
static int simulated_clock(clockid_t id, struct timespec* t) {
    if (id != CLOCK_BOOTTIME || tick < 0) return -1;
    t->tv_sec = tick;
    return 0;
}
#define clock_gettime simulated_clock
''' + text[start:end] + r'''
static void display() {
    auto percent = cetus_battery_value("./", "tw_battery");
    auto charge = cetus_battery_value("./", "charging_now");
    auto label = cetus_battery_value("./", "tw_battery_charge");
    printf("%s|%s|%s\n", percent.c_str(), charge.c_str(), label.c_str());
}
int main(int argc, char**) {
    display();
    if (argc > 1) {
        if (remove("battery_gauge/capacity") != 0) return 1;
        display();
        tick = argc == 2 ? 1 : -1;
        display();
    }
}
'''
        cls.exe = cls.tree / 'reader'
        subprocess.run([os.environ.get('CXX', 'c++'), '-x', 'c++', '-std=c++17', '-Wall', '-Wextra',
                        '-Werror', '-DOF_CETUS_BATTERY_GAUGES', '-', '-o', cls.exe], input=code,
                       text=True, timeout=120, check=True)

    def display(self, levels=('24', '23', '23'), main='Full', backup='Charging', online='1', change=0):
        with tempfile.TemporaryDirectory(dir=self.tree) as sample:
            data = dict(zip(('battery/capacity', 'battery_gauge/capacity', 'bk_battery/capacity'), levels))
            data.update({'battery/status': main, 'bk_battery/status': backup, 'usb/online': online})
            for name, value in data.items():
                if value is not None:
                    path = Path(sample) / name
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes((value + '\n').encode())
            return subprocess.check_output([str(self.exe), *(['change'] * change)], cwd=sample,
                                           text=True, timeout=15).splitlines()

    def test_lowest_gauge_even_when_usb_online_and_full(self):
        self.assertEqual(self.display(), ['23|0|23% '])
        for values in [('49', '50', '52'), ('52', '49', '50'), ('52', '50', '49')]:
            self.assertEqual(self.display(values), ['49|0|49% '])
        self.assertEqual(self.display(('0', '1', '5')), ['0|0|0% '])
        self.assertEqual(self.display(('100',) * 3), ['100|0|100% '])

    def test_charging_label_and_icon_agree(self):
        self.assertEqual(self.display(main='Charging'), ['23|1|23%+'])
        for override in ({'backup': 'Discharging'}, {'backup': None}, {'online': '0'},
                         {'online': None}, {'backup': 'ChargingX'}):
            self.assertEqual(self.display(main='Charging', **override), ['23|0|23% '])

    def test_failed_read_is_unknown_and_never_charging(self):
        for value in (None, '', '-1', '101', '99x', '4\x00', '01', '9' * 90, '3\n0'):
            for index in range(3):
                levels = ['75', '74', '72']
                levels[index] = value
                with self.subTest(value=value, index=index):
                    self.assertEqual(self.display(levels, main='Charging'), ['--|0|--%'])

    def test_snapshot_expires_and_clock_failure_cannot_reuse_stale_charge(self):
        for change in (1, 2):
            self.assertEqual(self.display(main='Charging', change=change),
                             ['23|1|23%+', '23|1|23%+', '--|0|--%'])


if __name__ == '__main__':
    unittest.main()
