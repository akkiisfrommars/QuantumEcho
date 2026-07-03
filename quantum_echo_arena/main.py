import asyncio
import sys
import websockets
import json

from quantum_echo_arena.server import QuantumEchoArenaServer
from quantum_echo_arena.client import QuantumEchoArenaClient

def run_server():
    server = QuantumEchoArenaServer()
    server.run()

def run_client(uri):
    client = QuantumEchoArenaClient(uri)
    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        print("Client stopped.")

def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py <server|client> [ws://host:port] [player_name] [game_name] ...")
        sys.exit(1)

    mode = sys.argv[1].lower()

    if mode == 'server':
        run_server()
    elif mode == 'client':
        uri = "ws://localhost:8080" # Default URI
        if len(sys.argv) > 2:
            uri = sys.argv[2]
        
        # Basic client setup - in a real app, you'd handle player name, etc.
        # For now, the client will try to connect and use default name.
        run_client(uri)
    else:
        print(f"Unknown mode: {mode}. Use 'server' or 'client'.")
        sys.exit(1)

if __name__ == '__main__':
    main()
