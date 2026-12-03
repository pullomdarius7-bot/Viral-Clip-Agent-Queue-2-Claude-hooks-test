import os
import sys

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TERMUX not in sys.path:
    sys.path.insert(0, TERMUX)
