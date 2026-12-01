"""Lets the tests import dashboard/bridge.py as a module."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
