"""OctoPrint preview assets shared by the listener and matrix controller."""

from __future__ import annotations

from pathlib import Path

ACTIVE_POLL = 3
DIRECTORY = Path("/run/mtrxpi-print-preview")
STATE_TOPIC = "/mtrxpi/current-print/state"
IMAGE_TOPIC = "/mtrxpi/current-print/image"
