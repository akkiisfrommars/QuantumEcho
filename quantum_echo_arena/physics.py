from quantum_echo_arena.models import Vector2D, Player, Bullet
import quantum_echo_arena.config as config

def update_player_position(player: Player, delta_time: float):
    player.position.x += player.velocity.x * delta_time
    player.position.y += player.velocity.y * delta_time

def update_bullet_position(bullet: Bullet, delta_time: float):
    bullet.position.x += bullet.velocity.x * delta_time
    bullet.position.y += bullet.velocity.y * delta_time

def clamp_position(position: Vector2D, width: int, height: int):
    position.x = max(0.0, min(position.x, float(width)))
    position.y = max(0.0, min(position.y, float(height)))

def calculate_velocity(speed: float, rotation: float) -> Vector2D:
    rad = rotation * (3.14159 / 180.0)
    return Vector2D(x=speed * math.sin(rad), y=-speed * math.cos(rad))

import math
