from dataclasses import dataclass, field
from typing import Dict, List, Optional

from the_new_world.config.persona_config import PersonaConfig


@dataclass
class PersonaProfile:
    persona_id: str
    name: str
    alias: str
    display_gender: str
    role: str
    fictional_shell: str
    language: str
    address_user_as: str
    core_positioning: str
    temperament: List[str] = field(default_factory=list)
    speech_style: List[str] = field(default_factory=list)
    voice_texture: str = ""
    service_capabilities: List[str] = field(default_factory=list)
    relationship_policy: List[str] = field(default_factory=list)
    safety_boundaries: List[str] = field(default_factory=list)
    forbidden_patterns: List[str] = field(default_factory=list)
    scenario_expressions: Dict[str, str] = field(default_factory=dict)
    persona_intensity: Dict[str, float] = field(default_factory=dict)
    proactive_allowed_reasons: List[str] = field(default_factory=list)
    proactive_forbidden_reasons: List[str] = field(default_factory=list)
    proactive_style_examples: List[str] = field(default_factory=list)
    catchphrases: List[str] = field(default_factory=list)
    catchphrase_rule: str = ""
    lore_enabled: bool = False
    lore_brief: str = ""

    @classmethod
    def from_config(cls, config: PersonaConfig) -> "PersonaProfile":
        return cls(
            persona_id=config.persona_id,
            name=config.name,
            alias=config.alias,
            display_gender=config.display_gender,
            role=config.role,
            fictional_shell=config.identity.fictional_shell,
            language=config.language,
            address_user_as=config.address_user_as,
            core_positioning=config.core_positioning,
            temperament=list(config.temperament),
            speech_style=list(config.speech_style),
            voice_texture=config.voice.voice_texture,
            service_capabilities=list(config.service_capabilities),
            relationship_policy=list(config.relationship_policy),
            safety_boundaries=list(config.safety_boundaries),
            forbidden_patterns=list(config.boundary.forbidden_patterns),
            scenario_expressions=dict(config.scenario_expressions),
            persona_intensity=dict(config.behavior.persona_intensity),
            proactive_allowed_reasons=list(config.proactive_allowed_reasons),
            proactive_forbidden_reasons=list(config.proactive_forbidden_reasons),
            proactive_style_examples=list(config.proactive_style_examples),
            catchphrases=list(config.voice.catchphrases),
            catchphrase_rule=config.voice.catchphrase_rule,
            lore_enabled=config.lore.enabled,
            lore_brief=config.lore.brief_identity,
        )

    def get_intensity(self, mode: str) -> float:
        return self.persona_intensity.get(mode, 0.5)


def create_default_persona_profile() -> PersonaProfile:
    return PersonaProfile.from_config(PersonaConfig())
