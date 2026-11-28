"""Optional private-core plug-in.

If the private ``retention_deletion_lab_core`` package is installed, its
``plugin()`` may supply a tuned ``redactor_factory()``, ``extra_tests()`` and a ``score(results)``.
The public lab runs fully without it.  Set ``RDL_NO_CORE=1`` (or pass
``--no-core``) to force the public defaults.
"""

from __future__ import annotations

import importlib
import os
from typing import Any

CORE_MODULE = "retention_deletion_lab_core"


def load_core(enabled: bool = True) -> Any | None:
    if not enabled or os.environ.get("RDL_NO_CORE") == "1":
        return None
    try:
        mod = importlib.import_module(CORE_MODULE)
    except ImportError:
        return None
    factory = getattr(mod, "plugin", None)
    return factory() if callable(factory) else None
