import time
import math
from quantum_echo_arena.models import GameState, Player, Bullet, Vector2D
import quantum_echo_arena.config as config
import quantum_echo_arena.physics as physics

class GameLogic:
    def __init__(self):
        self.game_state = GameState()
        self.last_tick_time = time.time()

    def add_player(self, player_id: str, player_name: str):
        if len(self.game_state.players) >= config.MAX_PLAYERS:
            return False
        if player_id in self.game_state.players:
            return False

        new_player = Player(id=player_id, name=player_name)
        # Assign spawn positions to avoid overlap initially
        spawn_points = [
            Vector2D(50, 50), Vector2D(750, 50), Vector2D(50, 550), Vector2D(750, 550)
        ]
        for existing_player in self.game_state.players.values():
            if existing_player.position in spawn_points:
                spawn_points.remove(existing_player.position)
        if spawn_points:
            new_player.position = spawn_points[0]
        else:
            # Fallback if somehow all spawn points are taken
            new_player.position = Vector2D(100, 100)

        self.game_state.players[player_id] = new_player
        return True

    def remove_player(self, player_id: str):
        if player_id in self.game_state.players:
            del self.game_state.players[player_id]
            # Remove bullets owned by this player
            self.game_state.bullets = {k: v for k, v in self.game_state.bullets.items() if v.owner_id != player_id}

    def handle_input(self, player_id: str, input_data: Dict):
        if player_id not in self.game_state.players:
            return

        player = self.game_state.players[player_id]

        if not player.is_alive:
            if player.respawn_timer > 0:
                player.respawn_timer -= (time.time() - self.last_tick_time)
                if player.respawn_timer <= 0:
                    self.respawn_player(player_id)
            return

        if 'move' in input_data:
            player.velocity = Vector2D(input_data['move']['x'], input_data['move']['y'])
            # Normalize velocity if magnitude is greater than max speed
            magnitude = math.sqrt(player.velocity.x**2 + player.velocity.y**2)
            if magnitude > config.PLAYER_SPEED:
                player.velocity.x = (player.velocity.x / magnitude) * config.PLAYER_SPEED
                player.velocity.y = (player.velocity.y / magnitude) * config.PLAYER_SPEED
        else:
            player.velocity = Vector2D(0, 0)

        if 'rotate' in input_data:
            player.rotation = input_data['rotate']

        if 'shoot' in input_data and input_data['shoot']:
            current_time = time.time()
            if current_time - player.last_shot_time > 0.2:  # Fire rate limit
                player.last_shot_time = current_time
                bullet_velocity = physics.calculate_velocity(config.BULLET_SPEED, player.rotation)
                # Start bullet slightly in front of player
                bullet_start_pos = Vector2D(player.position.x + bullet_velocity.x * 0.1, player.position.y + bullet_velocity.y * 0.1)
                new_bullet = Bullet(owner_id=player_id, position=bullet_start_pos, velocity=bullet_velocity, damage=config.BULLET_DAMAGE)
                self.game_state.bullets[new_bullet.id] = new_bullet

        if 'record_echo' in input_data and input_data['record_echo']:
            self.start_echo_recording(player_id)

    def start_echo_recording(self, player_id: str):
        if player_id not in self.game_state.players:
            return
        player = self.game_state.players[player_id]
        if not player.is_alive or len(player.echo_buffer) >= config.MAX_ECHOES_PER_PLAYER:
            return

        player.echo_recording_start_time = time.time()
        player.echo_buffer = [] # Clear buffer to start new recording

    def update(self):
        current_time = time.time()
        delta_time = current_time - self.last_tick_time
        self.last_tick_time = current_time
        self.game_state.timestamp = current_time

        # Update player states (recording echoes, movement, respawn timers)
        for player_id, player in list(self.game_state.players.items()):
            if not player.is_alive:
                if player.respawn_timer > 0:
                    player.respawn_timer -= delta_time
                    if player.respawn_timer <= 0:
                        self.respawn_player(player_id)
                continue

            # Record echo data if recording
            if player.echo_recording_start_time > 0:
                if current_time - player.echo_recording_start_time < config.MAX_ECHO_DURATION:
                    player.echo_buffer.append({
                        'position': {'x': player.position.x, 'y': player.position.y},
                        'rotation': player.rotation,
                        'timestamp': current_time
                    })
                else:
                    player.echo_recording_start_time = 0 # Stop recording
                    if player.echo_buffer:
                        # Create an active echo from the recorded buffer
                        self.create_echo(player, player.echo_buffer)
                        player.echo_buffer = [] # Clear buffer after creating echo

            physics.update_player_position(player, delta_time)
            # Clamp player position to game boundaries (assuming 800x600)
            physics.clamp_position(player.position, 800, 600)

        # Update bullet states
        bullets_to_remove = []
        for bullet_id, bullet in self.game_state.bullets.items():
            physics.update_bullet_position(bullet, delta_time)
            # Remove bullets that go out of bounds (assuming 800x600)
            if not (0 <= bullet.position.x <= 800 and 0 <= bullet.position.y <= 600):
                bullets_to_remove.append(bullet_id)

        for bullet_id in bullets_to_remove:
            del self.game_state.bullets[bullet_id]

        # Collision detection (Bullets vs Players)
        for bullet_id, bullet in list(self.game_state.bullets.items()):
            for player_id, player in list(self.game_state.players.items()):
                if bullet.owner_id == player_id or not player.is_alive:
                    continue

                # Simple circle collision
                dist_sq = (bullet.position.x - player.position.x)**2 + (bullet.position.y - player.position.y)**2
                if dist_sq < (15)**2:  # Assuming player radius is 15
                    player.health -= bullet.damage
                    if player.health <= 0:
                        player.health = 0
                        player.is_alive = False
                        player.respawn_timer = config.RESPAWN_DELAY
                        # Award kill to the shooter (if shooter is still in game)
                        if bullet.owner_id in self.game_state.players:
                            pass # Implement scoring/kill tracking here
                    self.game_state.bullets.pop(bullet_id, None)
                    break # Bullet removed, move to next bullet

        # Update active echoes
        for player_id, player in list(self.game_state.players.items()):
            for echo in player.active_echoes:
                echo['lifetime'] -= delta_time
                if echo['lifetime'] <= 0:
                    player.active_echoes.remove(echo)
                    break

    def create_echo(self, player: Player, recorded_actions: List[Dict]):
        if not recorded_actions:
            return

        # Create a new echo object that replays the recorded actions
        echo_data = {
            'id': str(uuid.uuid4()),
            'owner_id': player.id,
            'actions': recorded_actions,
            'current_action_index': 0,
            'start_time': time.time(),
            'lifetime': config.MAX_ECHO_DURATION, # Echo lasts for the max duration
            'position': Vector2D(**recorded_actions[0]['position']),
            'rotation': recorded_actions[0]['rotation']
        }
        player.active_echoes.append(echo_data)

    def respawn_player(self, player_id: str):
        if player_id not in self.game_state.players:
            return
        player = self.game_state.players[player_id]
        player.health = config.PLAYER_HEALTH
        player.is_alive = True
        player.respawn_timer = 0
        player.echo_buffer = []
        player.active_echoes = []
        # Reset position to a spawn point
        spawn_points = [
            Vector2D(50, 50), Vector2D(750, 50), Vector2D(50, 550), Vector2D(750, 550)
        ]
        occupied_positions = {p.position for p in self.game_state.players.values()}
        for sp in spawn_points:
            if sp not in occupied_positions:
                player.position = sp
                return
        # Fallback if all spawn points are occupied
        player.position = Vector2D(400, 300)

    def get_state(self) -> Dict:
        # Convert game state to a serializable dictionary
        state = {
            'players': {},
            'bullets': {},
            'timestamp': self.game_state.timestamp
        }
        for player_id, player in self.game_state.players.items():
            state['players'][player_id] = {
                'id': player.id,
                'name': player.name,
                'position': {'x': player.position.x, 'y': player.position.y},
                'rotation': player.rotation,
                'health': player.health,
                'is_alive': player.is_alive,
                'active_echoes': player.active_echoes # Include active echoes
            }
        for bullet_id, bullet in self.game_state.bullets.items():
            state['bullets'][bullet_id] = {
                'id': bullet.id,
                'owner_id': bullet.owner_id,
                'position': {'x': bullet.position.x, 'y': bullet.position.y},
                'rotation': math.atan2(bullet.velocity.y, bullet.velocity.x) * (180.0 / math.pi)
            }
        return state

    def process_echo_action(self, echo: Dict, delta_time: float):
        # This function would simulate the echo's movement based on its recorded actions
        # For simplicity, we'll just advance its position based on its last known velocity
        # A more complex implementation would replay recorded states.
        if echo['current_action_index'] < len(echo['actions']):
            current_action = echo['actions'][echo['current_action_index']]
            next_action_time = current_action['timestamp'] # This is the timestamp of the action itself
            
            # Determine the time elapsed since the echo started playing back
            time_since_echo_start = time.time() - echo['start_time']
            
            # Find the correct action based on playback time
            action_to_apply = None
            for i, action in enumerate(echo['actions']):
                # We need to know the duration between actions to properly time playback
                # For now, let's assume actions are spaced by ECHO_RECORD_INTERVAL
                # A better approach would store time deltas in the recording.
                if time_since_echo_start >= (i * config.ECHO_RECORD_INTERVAL):
                    action_to_apply = action
                    echo['current_action_index'] = i
                else:
                    break
            
            if action_to_apply:
                echo['position'] = Vector2D(**action_to_apply['position'])
                echo['rotation'] = action_to_apply['rotation']
        else:
            # Echo has finished replaying its actions
            pass

