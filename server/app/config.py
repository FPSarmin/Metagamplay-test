import json
from pathlib import Path
from typing import Dict, Any

def load_config() -> Dict[str, Any]:
    config_path = Path(__file__).parent / "config.json"
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)

config = load_config()

MONGO_URL = config["MONGO_URL"]
CREDITS_RANGE = tuple(config["CREDITS_RANGE"])
ITEMS = config["ITEMS"]