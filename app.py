from contextlib import asynccontextmanager
from datetime import datetime, timezone
import asyncio, random, sqlite3
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "opendevice.db"
clients: set[WebSocket] = set()
simulation_task = None

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS devices (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT 'Unassigned', online INTEGER NOT NULL DEFAULT 1,
            temperature REAL NOT NULL DEFAULT 24, humidity REAL NOT NULL DEFAULT 45,
            voltage REAL NOT NULL DEFAULT 3.3, signal INTEGER NOT NULL DEFAULT 90,
            last_seen TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT NOT NULL,
            temperature REAL, humidity REAL, voltage REAL, signal INTEGER,
            recorded_at TEXT NOT NULL,
            FOREIGN KEY(device_id) REFERENCES devices(id)
        )""")
        if conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 0:
            seeds = [
                ("esp32-lab-01", "ESP32 Lab Sensor", "ESP32", "Electronics Lab", 1, 24.6, 48.2, 3.29, 94),
                ("arduino-room-02", "Arduino Room Monitor", "Arduino", "Living Room", 1, 22.9, 51.0, 5.02, 87),
                ("esp32-greenhouse", "Greenhouse Node", "ESP32", "Greenhouse", 1, 28.4, 67.5, 3.27, 81),
                ("sensor-garage-04", "Garage Environment", "Sensor Node", "Garage", 0, 19.3, 42.1, 3.30, 0),
            ]
            for row in seeds:
                conn.execute("INSERT INTO devices VALUES (?,?,?,?,?,?,?,?,?,?)", (*row, now_iso()))
        conn.commit()

def device_dict(row):
    return dict(row)

def get_devices():
    with db() as conn:
        return [device_dict(r) for r in conn.execute("SELECT * FROM devices ORDER BY name")]

def add_reading(device):
    with db() as conn:
        conn.execute("""INSERT INTO readings(device_id,temperature,humidity,voltage,signal,recorded_at)
            VALUES(?,?,?,?,?,?)""", (device["id"], device["temperature"], device["humidity"],
                                    device["voltage"], device["signal"], now_iso()))
        # Keep the latest 500 readings per device to prevent unbounded growth.
        conn.execute("""DELETE FROM readings WHERE device_id=? AND id NOT IN
            (SELECT id FROM readings WHERE device_id=? ORDER BY id DESC LIMIT 500)""",
            (device["id"], device["id"]))
        conn.commit()

async def broadcast():
    payload = {"type": "devices", "devices": get_devices()}
    stale = []
    for ws in list(clients):
        try:
            await ws.send_json(payload)
        except Exception:
            stale.append(ws)
    for ws in stale:
        clients.discard(ws)

async def simulator():
    while True:
        with db() as conn:
            rows = conn.execute("SELECT * FROM devices").fetchall()
            for row in rows:
                d = dict(row)
                if d["online"]:
                    d["temperature"] = round(max(10, min(45, d["temperature"] + random.uniform(-0.35, 0.35))), 1)
                    d["humidity"] = round(max(20, min(90, d["humidity"] + random.uniform(-1.1, 1.1))), 1)
                    d["voltage"] = round(max(2.8, min(5.3, d["voltage"] + random.uniform(-0.025, 0.025))), 2)
                    d["signal"] = max(55, min(100, d["signal"] + random.randint(-2, 2)))
                    d["last_seen"] = now_iso()
                    conn.execute("""UPDATE devices SET temperature=?,humidity=?,voltage=?,signal=?,last_seen=?
                        WHERE id=?""", (d["temperature"], d["humidity"], d["voltage"], d["signal"], d["last_seen"], d["id"]))
                    add_reading(d)
            conn.commit()
        await broadcast()
        await asyncio.sleep(2)

@asynccontextmanager
async def lifespan(app: FastAPI):
    global simulation_task
    init_db()
    simulation_task = asyncio.create_task(simulator())
    yield
    simulation_task.cancel()

app = FastAPI(title="OpenDevice API", description="Open-source IoT & embedded systems monitoring platform", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")

class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    kind: str = Field(default="ESP32", max_length=40)
    location: str = Field(default="Unassigned", max_length=80)

class ReadingIn(BaseModel):
    temperature: float
    humidity: float
    voltage: float
    signal: int = Field(ge=0, le=100)

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "OpenDevice", "time": now_iso()}

@app.get("/api/devices")
def devices():
    return get_devices()

@app.post("/api/devices", status_code=201)
async def create_device(payload: DeviceCreate):
    import uuid
    device = {"id": "node-" + uuid.uuid4().hex[:8], "name": payload.name, "kind": payload.kind,
              "location": payload.location, "online": 1, "temperature": 24.0, "humidity": 45.0,
              "voltage": 3.3, "signal": 90, "last_seen": now_iso()}
    with db() as conn:
        conn.execute("INSERT INTO devices VALUES (?,?,?,?,?,?,?,?,?,?)",
            (device["id"], device["name"], device["kind"], device["location"], 1, 24.0, 45.0, 3.3, 90, device["last_seen"]))
        conn.commit()
    await broadcast()
    return device

@app.delete("/api/devices/{device_id}")
async def delete_device(device_id: str):
    with db() as conn:
        exists = conn.execute("SELECT id FROM devices WHERE id=?", (device_id,)).fetchone()
        if not exists:
            raise HTTPException(404, "Device not found")
        conn.execute("DELETE FROM readings WHERE device_id=?", (device_id,))
        conn.execute("DELETE FROM devices WHERE id=?", (device_id,))
        conn.commit()
    await broadcast()
    return {"deleted": device_id}

@app.post("/api/devices/{device_id}/toggle")
async def toggle_device(device_id: str):
    with db() as conn:
        row = conn.execute("SELECT online FROM devices WHERE id=?", (device_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Device not found")
        online = 0 if row["online"] else 1
        conn.execute("UPDATE devices SET online=?,last_seen=? WHERE id=?", (online, now_iso(), device_id))
        conn.commit()
    await broadcast()
    return {"id": device_id, "online": online}

@app.post("/api/devices/{device_id}/readings")
async def ingest_reading(device_id: str, payload: ReadingIn):
    """Hardware can POST readings here; send JSON with temperature/humidity/voltage/signal."""
    with db() as conn:
        exists = conn.execute("SELECT id FROM devices WHERE id=?", (device_id,)).fetchone()
        if not exists:
            raise HTTPException(404, "Device not found")
        conn.execute("""UPDATE devices SET temperature=?,humidity=?,voltage=?,signal=?,online=1,last_seen=?
            WHERE id=?""", (payload.temperature, payload.humidity, payload.voltage, payload.signal, now_iso(), device_id))
        conn.commit()
    with db() as conn:
        row = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
    add_reading(dict(row))
    await broadcast()
    return {"accepted": True, "device_id": device_id, "recorded_at": now_iso()}

@app.get("/api/devices/{device_id}/history")
def history(device_id: str, limit: int = 60):
    limit = max(1, min(limit, 300))
    with db() as conn:
        if not conn.execute("SELECT id FROM devices WHERE id=?", (device_id,)).fetchone():
            raise HTTPException(404, "Device not found")
        rows = conn.execute("SELECT * FROM readings WHERE device_id=? ORDER BY id DESC LIMIT ?",
                            (device_id, limit)).fetchall()
    return list(reversed([dict(r) for r in rows]))

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    await ws.send_json({"type": "devices", "devices": get_devices()})
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
