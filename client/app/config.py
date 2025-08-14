import json
from pathlib import Path
from typing import Dict, Any
from pydantic import BaseModel

def load_config() -> Dict[str, Any]:
    config_path = Path(__file__).parent / "config.json"
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise RuntimeError(f"Конфигурационный файл не найден: {config_path}")
    except json.JSONDecodeError:
        raise RuntimeError(f"Ошибка чтения конфигурации: {config_path}")

class ClientConfig(BaseModel):
    SERVER_URL: str

app_config = ClientConfig(**load_config())