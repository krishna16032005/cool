import json
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

app = FastAPI()

# --- CONFIGURATION ---
MAX_HISTORY = 30  # Keep last 30 thoughts for new users
BANNED_WORDS = {"hate", "kill", "stupid", "idiot"} # Add your own list here

# --- STATE MANAGEMENT ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.history: List[str] = [
            "Is anyone else awake?", 
            "The stars look different tonight.", 
            "I should call her...",
            "Just floating by."
        ]  # Pre-seeded content

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        # Send history to the new user so the screen isn't empty
        for thought in self.history:
            await websocket.send_text(thought)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        # Add to history, remove oldest if full
        self.history.append(message)
        if len(self.history) > MAX_HISTORY:
            self.history.pop(0)
            
        # Send to everyone connected
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

# --- ROUTES ---

@app.get("/")
async def get():
    with open("index.html", "r") as f:
        return HTMLResponse(content=f.read())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            
            # 1. Input Sanitization (Basic)
            clean_data = data.strip()
            if not clean_data or len(clean_data) > 140:
                continue # Ignore empty or too long
                
            # 2. The "Reddit Defense" (Filter)
            # If it contains a bad word, we silently ignore it (Shadowban)
            if any(bad in clean_data.lower() for bad in BANNED_WORDS):
                continue 

            # 3. Broadcast to the world
            await manager.broadcast(clean_data)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)