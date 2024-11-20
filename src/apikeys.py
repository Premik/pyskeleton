from typing import Dict
from pathlib import Path
from dataclasses import dataclass, field
from urllib.parse import urlparse
from functools import cached_property
import json5  # Use json5 instead of json


@dataclass
class APIConfig:
    config_path: Path = field(default_factory=lambda: Path.home() / '.continue' / 'config.json')

    @cached_property
    def config(self) -> Dict:
        """Loads the configuration file."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found at {self.config_path}")

        with open(self.config_path, 'r') as f:
            config = json5.load(f)  # Use json5.load to read the file

        if not isinstance(config, dict):
            raise ValueError("Config root must be a dictionary")

        if 'models' not in config:
            raise KeyError("Config must contain 'models' key")

        if not isinstance(config['models'], list):
            raise ValueError("'models' must be a list")

        return config

    @cached_property
    def models(self) -> Dict:
        """Returns the model configuration."""
        return self.config

    @cached_property
    def domain_keys(self) -> Dict[str, str]:
        """Maps domains to their associated API keys."""
        domain_keys: Dict[str, str] = {}

        for model in self.models['models']:
            domain = ""
            if 'apiBase' in model:
                parsed_url = urlparse(model['apiBase'])
                domain = parsed_url.netloc
                if not domain:
                    raise ValueError(f"Invalid apiBase URL: {model['apiBase']}")

            if 'apiKey' in model:
                if domain in domain_keys:
                    if domain_keys[domain] != model['apiKey']:
                        raise ValueError(f"Conflicting API keys found for domain {domain}")
                else:
                    domain_keys[domain] = model['apiKey']

        return domain_keys

    @cached_property
    def openrouter_key(self) -> str:
        return self.domain_keys.get('openrouter.ai', '')

    @cached_property
    def apipie_key(self) -> str:
        return self.domain_keys.get('apipie.ai', '')


api_config = APIConfig()

if __name__ == "__main__":
    api_config = APIConfig()
    keys = api_config.domain_keys
    print(keys)
    print(api_config.openrouter_key)
