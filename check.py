#!/usr/bin/env python3
"""Run offline regressions without controlling the installed service or audio."""
from pathlib import Path
import os
import unittest
root=Path(__file__).resolve().parent
os.chdir(root)
(root/'work').mkdir(exist_ok=True)
suite=unittest.TestSuite()
loader=unittest.TestLoader()
for name in ('test_controls.py','test_integration.py','test_install.py'):
 suite.addTests(loader.discover(str(root),pattern=name))
raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
