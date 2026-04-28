from dataclasses import dataclass
from typing import Dict


@dataclass
class PromptTemplate:
    name: str
    system: str
    developer: str
    user: str


class PromptRegistry:
    def __init__(self) -> None:
        self._templates: Dict[str, PromptTemplate] = {}

    def register(self, template: PromptTemplate) -> None:
        self._templates[template.name] = template

    def get(self, name: str) -> PromptTemplate:
        if name not in self._templates:
            raise KeyError(f"Prompt template not found: {name}")
        return self._templates[name]

    def list_names(self):
        return list(self._templates.keys())
