"""
Automated test runner for the Vedic Hora & Sukshma Hora Calculator.
Runs all unit tests in the tests/ directory.
Usage:
    python run_tests.py
"""

import unittest
import sys
import os

if __name__ == "__main__":
    # Ensure current directory is in sys.path
    workspace_dir = os.path.abspath(os.path.dirname(__file__))
    if workspace_dir not in sys.path:
        sys.path.insert(0, workspace_dir)

    print("=" * 80)
    print("RUNNING AUTOMATED TEST SUITE FOR VEDIC HORA & SUKSHMA HORA CALCULATOR")
    print("=" * 80)

    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=os.path.join(workspace_dir, "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    if not result.wasSuccessful():
        print("\n[FAILED] Some tests did not pass.")
        sys.exit(1)
    else:
        print("\n[SUCCESS] All automated tests passed successfully!")
        sys.exit(0)
