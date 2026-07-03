import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class Vector2D:
    x: float = 0.0
    y: float = 0.0

@dataclass
class Player:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    position: Vector2D = field(default_factory=Vector2D)
    velocity: Vector2D = field(default_factory=Vector2D)
    rotation: float = 0.0
    health: int = 100
    is_alive: bool = True
    last_shot_time: float = 0.0
    respawn_timer: float = 0.0
    echo_recording_start_time: float = 0.0
    echo_buffer: List[Dict] = field(default_factory=list)
    active_echoes: List[Dict] = field(default_factory=list)

@dataclass
class Bullet:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    owner_id: str
    position: Vector2D
    velocity: Vector2D
    damage: int = 10

@dataclass
class GameState:
    players: Dict[str, Player] = field(default_factory=dict)
    bullets: Dict[str, Bullet] = field(default_factory=dict)
    timestamp: float = 0.0
