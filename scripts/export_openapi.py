"""Export the orchestrator contract for generated frontend types."""

import json
from pathlib import Path

from orchestrator.main import app

if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / ".cache" / "openapi.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(app.openapi(), indent=2) + "\n")
