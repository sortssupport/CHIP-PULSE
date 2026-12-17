"""Continuous learning loop for Ethernet agent (SQLite-backed)."""
import os, sys
_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)
from shared.learning_engine import RealLearningLoop


class LearningLoop(RealLearningLoop):
    def __init__(self, db, llm=None):
        super().__init__(db, llm, ip_name="ETHERNET")
