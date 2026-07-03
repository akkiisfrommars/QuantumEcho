import asyncio
import json
import websockets
import time
import math

# Mock rendering and input handling for demonstration
class MockRenderer:
    def __init__(self):
        self.last_state = None
        self.player_id = None
        self.player_name = ""
        self.input_buffer = []
        self.last_input_time = 0
        self.is_recording_echo = False

    def set_player_id(self, player_id, player_name):
        self.player_id = player_id
        self.player_name = player_name
        print(f"You are: {self.player_name} ({self.player_id})")

    def update_state(self, state):
        self.last_state = state
        self.render()

    def render(self):
        if not self.last_state:
            print("Waiting for game state...")
            return

        print("\033[H\033[J", end="") # Clear screen
        print(f"--- Quantum Echo Arena ---")
        print(f"Players: {len(self.last_state.get('players', {}))}/{self.max_players}")
        print(f"Time: {self.last_state.get('timestamp', 0):.2f}")
        print("------------------------")

        for p_id, player in self.last_state.get('players', {}).items():
            status = "(Alive)" if player['is_alive'] else "(Dead)"
            echo_count = len(player.get('active_echoes', []))
            echo_status = f"[{echo_count} echoes]" if echo_count > 0 else ""
            print(f"- {player['name']} ({p_id[:4]}...): HP={player['health']}, Pos=({player['position']['x']:.1f}, {player['position']['y']:.1f}), Rot={player['rotation']:.1f}° {status} {echo_status}")

        print("------------------------")
        print("Controls:")
        print("  WASD: Move")
        print("  Mouse: Aim (rotation)")
        print("  Left Click: Shoot")
        print("  R: Start/Stop Echo Recording")
        print("  Enter: Send message (e.g. set_name <name>)")
        print("------------------------")
        if self.is_recording_echo:
            print("RECORDING ECHO...")

    def get_input(self):
        # This is a very basic input simulation
        # In a real client, this would capture keyboard/mouse events
        current_time = time.time()
        if current_time - self.last_input_time < 0.1: # Simulate input at ~10Hz
            return None
        self.last_input_time = current_time

        # Simulate some basic movement/aiming if player is alive
        input_data = {}
        if self.player_id and self.last_state and self.last_state['players'].get(self.player_id, {}).get('is_alive'):
            # Basic simulated movement: move forward if 'w' is pressed, rotate slightly
            move_x, move_y = 0, 0
            rotation = self.last_state['players'][self.player_id]['rotation'] # Default to current rotation

            # Simulate WASD - very crude, needs real input capture
            # For now, let's just make the player turn and move forward a bit if alive
            rotation += 1.0 # Rotate slightly
            rad = math.radians(rotation)
            move_x = math.sin(rad) * 50 # Simulate forward movement speed
            move_y = -math.cos(rad) * 50

            input_data['move'] = {'x': move_x, 'y': move_y}
            input_data['rotate'] = rotation

            # Simulate shooting occasionally
            if time.time() % 2 < 0.1: # Shoot roughly every 2 seconds
                input_data['shoot'] = True

            # Simulate echo recording toggle
            if self.is_recording_echo:
                 input_data['record_echo'] = True

        return input_data

    def handle_message(self, message):
        data = json.loads(message)
        msg_type = data.get('type')

        if msg_type == 'player_joined':
            print(f"Player joined: {data['player_name']} ({data['player_id'][:4]}...)")
            if data['player_id'] == self.player_id:
                self.player_name = data['player_name']
        elif msg_type == 'player_left':
            print(f"Player left: {data['player_id'][:4]}...")
        elif msg_type == 'game_state':
            self.max_players = len(data['state']['players']) + 1 # Estimate max players
            self.update_state(data['state'])
        elif msg_type == 'error':
            print(f"Server error: {data['message']}")
        elif msg_type == 'name_set':
            print(f"Name set for {data['player_id'][:4]}... to {data['player_name']}")
            if data['player_id'] == self.player_id:
                self.player_name = data['player_name']

class QuantumEchoArenaClient:
    def __init__(self, uri):
        self.uri = uri
        self.websocket = None
        self.renderer = MockRenderer()
        self.player_id = None
        self.player_name = ""
        self.last_send_time = 0

    async def connect(self):
        try:
            self.websocket = await websockets.connect(self.uri)
            print(f"Connected to {self.uri}")
            await self.receive_messages()
        except websockets.exceptions.ConnectionClosedOK:
            print("Connection closed normally.")
        except Exception as e:
            print(f"Connection error: {e}")

    async def receive_messages(self):
        while True:
            try:
                message = await self.websocket.recv()
                self.renderer.handle_message(message)
                # Update player ID and name once received from server
                if self.player_id is None:
                    try:
                        data = json.loads(message)
                        if data.get('type') == 'player_joined' and data.get('player_id'):
                            self.player_id = data['player_id']
                            self.player_name = data['player_name']
                            self.renderer.set_player_id(self.player_id, self.player_name)
                    except Exception:
                        pass # Ignore errors here, will be handled by renderer
            except websockets.exceptions.ConnectionClosed:
                print("Connection closed.")
                break
            except Exception as e:
                print(f"Error receiving message: {e}")
                break

    async def send_input(self):
        while True:
            await asyncio.sleep(0.05) # Send input at ~20Hz
            if not self.websocket or self.websocket.closed:
                break

            input_data = self.renderer.get_input()
            if input_data:
                message = {
                    'type': 'input',
                    'payload': input_data
                }
                try:
                    await self.websocket.send(json.dumps(message))
                    self.last_send_time = time.time()
                except Exception as e:
                    print(f"Error sending input: {e}")
                    break

    async def run(self):
        connect_task = asyncio.create_task(self.connect())
        send_task = asyncio.create_task(self.send_input())

        # Keep the client running, handle potential reconnections or graceful exit
        try:
            await asyncio.gather(connect_task, send_task)
        except asyncio.CancelledError:
            print("Client stopped.")
        finally:
            if self.websocket and not self.websocket.closed:
                await self.websocket.close()

