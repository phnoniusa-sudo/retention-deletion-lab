"""retention-deletion-lab: retention schedules, legal holds and deletion propagation.

Educational lab based on 'AI Governance, Privacy, and U.S. Data Protection' (G. Phnoni),
Ch. 36, 38.7 and Appendix G.  Synthetic data only.  Not legal advice.
"""

from .common import DISCLAIMER, LabError, load_scenario
from .engine import run_scenario

__all__ = ["DISCLAIMER", "LabError", "load_scenario", "run_scenario"]
__version__ = "0.1.0"
