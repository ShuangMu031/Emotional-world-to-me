from enum import Enum, auto


class EventType(Enum):
    SYSTEM_START = auto()
    SYSTEM_STOP = auto()
    USER_INPUT = auto()
    BACKGROUND_TICK = auto()
    STATE_CHANGE = auto()
    WORLD_UPDATE = auto()
