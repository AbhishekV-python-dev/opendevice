<div align="center">

# ◈ OpenDevice

### A real-time command center for your IoT devices

Monitor connected hardware, explore live sensor readings, and bring your
Arduino or ESP32 projects together in one clean dashboard.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)

</div>

---

## At a glance

OpenDevice is a lightweight, open-source IoT monitoring platform with a
responsive web dashboard, a REST API, and live updates over WebSockets. Start
with simulated devices—no hardware required—or send readings from your own
sensor nodes.

| Live dashboard | Device controls | Sensor history |
| --- | --- | --- |
| See device status, temperature, humidity, voltage, and signal strength | Search, filter, register, and toggle devices | Follow live temperature activity and query recent readings |

### Highlights

- **Live by default:** device telemetry and dashboard updates stream over
  WebSockets.
- **Ready to explore:** sample devices and a built-in simulator make the
  dashboard useful as soon as it starts.
- **Hardware-friendly:** post readings from Arduino, ESP32, or any HTTP-capable
  device.
- **Simple stack:** FastAPI serves the API and static dashboard; SQLite stores
  devices and recent readings.
- **Easy to extend:** interactive API documentation is available at `/docs`.

## Get started

You’ll need **Python 3.10+** and `pip`.

```bash
git clone https://github.com/AbhishekV-python-dev/opendevice.git
cd opendevice

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

python -m pip install -r requirements.txt
uvicorn app:app --reload
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** to see the dashboard.
The SQLite database is created automatically on first startup and seeded with
example devices.

| Destination | URL |
| --- | --- |
| Dashboard | [localhost:8000](http://127.0.0.1:8000) |
| Interactive API docs | [localhost:8000/docs](http://127.0.0.1:8000/docs) |
| Health check | [localhost:8000/api/health](http://127.0.0.1:8000/api/health) |

## Send device telemetry

Register a device in the dashboard or through the API, then send readings to
its device ID:

```bash
curl -X POST http://127.0.0.1:8000/api/devices/esp32-lab-01/readings \
  -H "Content-Type: application/json" \
  -d '{"temperature":26.4,"humidity":48.5,"voltage":3.29,"signal":92}'
```

The reading payload accepts `temperature` (°C), `humidity` (%), `voltage` (V),
and `signal` (0–100).

### API routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/devices` | List devices and their latest readings |
| `POST` | `/api/devices` | Register a device |
| `DELETE` | `/api/devices/{device_id}` | Remove a device |
| `POST` | `/api/devices/{device_id}/toggle` | Toggle online status |
| `POST` | `/api/devices/{device_id}/readings` | Ingest a sensor reading |
| `GET` | `/api/devices/{device_id}/history?limit=60` | Get recent readings |
| `WS` | `/ws` | Subscribe to live device updates |

## Project layout

```text
.
├── app.py                  # FastAPI application, API, simulator, and SQLite
├── requirements.txt
└── static/
    ├── index.html          # Dashboard
    ├── style.css
    └── app.js
```

## Contributing

Issues and pull requests are welcome. Keep changes focused and include
reproduction steps or tests when appropriate.

## License

OpenDevice is available under the [MIT License](LICENSE).
