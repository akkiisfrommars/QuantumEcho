import asyncio
import json
import time
import uuid
from quantum_echo_arena.game_logic import GameLogic
import quantum_echo_arena.config as config

class QuantumEchoArenaServer:
    def __init__(self):
        self.game_logic = GameLogic()
        self.clients = {}
        self.last_state_send_time = 0
        self.game_loop_task = None

    async def handle_connection(self, websocket, path):
        client_id = str(uuid.uuid4())
        self.clients[client_id] = {
            'websocket': websocket,
            'player_name': f'Player_{client_id[:4]}',
            'last_message_time': time.time()
        }
        print(f"Client connected: {client_id} ({self.clients[client_id]['player_name']})")

        # Add player to game logic
        if self.game_logic.add_player(client_id, self.clients[client_id]['player_name']):
            await self.send_to_client(client_id, {'type': 'player_joined', 'player_id': client_id, 'player_name': self.clients[client_id]['player_name']})
            await self.send_initial_state(client_id)
        else:
            await self.send_to_client(client_id, {'type': 'error', 'message': 'Game is full or player ID already exists.'})
            del self.clients[client_id]
            return

        try:
            async for message in websocket:
                self.clients[client_id]['last_message_time'] = time.time()
                try:
                    data = json.loads(message)
                    if data.get('type') == 'input':
                        self.game_logic.handle_input(client_id, data.get('payload', {}))
                    elif data.get('type') == 'set_name':
                        new_name = data.get('name', f'Player_{client_id[:4]}')
                        self.clients[client_id]['player_name'] = new_name
                        if client_id in self.game_logic.game_state.players:
                            self.game_logic.game_state.players[client_id].name = new_name
                        await self.send_to_client(client_id, {'type': 'name_set', 'player_id': client_id, 'player_name': new_name})
                except json.JSONDecodeError:
                    print(f"Received invalid JSON from {client_id}")
                except Exception as e:
                    print(f"Error handling message from {client_id}: {e}")
        except asyncio.CancelledError:
            print(f"Connection cancelled for {client_id}")
        except Exception as e:
            print(f"Connection error with {client_id}: {e}")
        finally:
            print(f"Client disconnected: {client_id} ({self.clients[client_id]['player_name']})")
            self.game_logic.remove_player(client_id)
            del self.clients[client_id]
            await self.broadcast({'type': 'player_left', 'player_id': client_id})

    async def send_to_client(self, client_id, data):
        if client_id in self.clients:
            try:
                await self.clients[client_id]['websocket'].send(json.dumps(data))
            except Exception as e:
                print(f"Error sending to {client_id}: {e}")
                # Consider removing client if send fails persistently

    async def broadcast(self, data, sender_id=None):
        message = json.dumps(data)
        disconnected_clients = []
        for client_id, client_data in self.clients.items():
            if sender_id and client_id == sender_id:
                continue
            try:
                await client_data['websocket'].send(message)
            except Exception as e:
                print(f"Error broadcasting to {client_id}: {e}")
                disconnected_clients.append(client_id)
        # Clean up disconnected clients
        for client_id in disconnected_clients:
            if client_id in self.clients:
                print(f"Removing disconnected client during broadcast: {client_id}")
                self.game_logic.remove_player(client_id)
                del self.clients[client_id]
                await self.broadcast({'type': 'player_left', 'player_id': client_id})

    async def send_initial_state(self, client_id):
        state = self.game_logic.get_state()
        await self.send_to_client(client_id, {'type': 'game_state', 'state': state})

    async def send_game_state_updates(self):
        while True:
            await asyncio.sleep(1.0 / config.GAME_TICK_RATE) # Target tick rate
            current_time = time.time()
            if current_time - self.last_state_send_time >= (1.0 / config.GAME_TICK_RATE):
                self.game_logic.update()
                state = self.game_logic.get_state()
                await self.broadcast({'type': 'game_state', 'state': state})
                self.last_state_send_time = current_time

    async def start(self):
        print(f"Starting server on port {config.PORT}")
        import websockets
        self.game_loop_task = asyncio.create_task(self.send_game_state_updates())
        async with websockets.serve(self.handle_connection, '0.0.0.0', config.PORT):
            await asyncio.Future()  # Run forever

    def run(self):
        try:
            asyncio.run(self.start())
        except KeyboardInterrupt:
            print("Server stopped.")
            if self.game_loop_task:
                self.game_loop_task.cancel()

