from abc import ABC, abstractmethod
from typing import Any, Dict, List

from the_new_world.core.contracts.rule_contract import RuleContract, RuleOutput


class BaseRule(RuleContract, ABC):
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def applies_to(self, state: Any) -> bool:
        pass

    @abstractmethod
    def apply(self, state: Any, delta_seconds: float) -> RuleOutput:
        pass

    def priority(self) -> int:
        return 100

    def category(self) -> str:
        return "lifecycle"
