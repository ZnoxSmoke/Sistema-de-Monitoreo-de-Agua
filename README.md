# Sistema de detección del nivel del agua

Sistema de bajo costo para medir, monitorear y mostrar el nivel de un tinaco o cisterna cilíndrica. Un ESP32 con sensor HC-SR04 envía a la API los **litros restantes ya calculados**, y el dashboard muestra el nivel, las estadísticas y el histórico.

- **Backend:** FastAPI + SQLAlchemy + PostgreSQL (`backend/`).
- **Frontend:** React + Vite + react-chartjs-2 (`frontend/`).
- **Firmware del ESP32:** MicroPython v1.29.0 para ESP32-WROOM-32 (`firmware/`, ver [`firmware/README.md`](firmware/README.md)).
- **Simulador y generador del ESP32:** `tools/simulator/` y `tools/generator/` (solo datos ficticios).
- **Contrato de la API:** [`docs/api.md`](docs/api.md).
- **Banco de pruebas con recipientes pequeños (0.5–6 L):** [`docs/banco-de-pruebas.md`](docs/banco-de-pruebas.md).
- **Guía para agentes y personas:** [`AGENTS.md`](AGENTS.md). Léela antes de contribuir.

## Inicio rápido

Requisitos: Docker (con Compose), Python ≥ 3.12 y Node ≥ 20.

```bash
# 1. Variables de entorno y base de datos (PostgreSQL en el puerto 5433)
cp .env.example .env && cp .env.example backend/.env
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 3. Frontend (otra terminal)
cd frontend
npm install
npm run dev            # http://localhost:5173
```

## Pruebas (solo datos ficticios)

```bash
cd backend && pytest && ruff check .
cd frontend && npm test && npm run lint
```

Para el simulador, ver [`tools/simulator/README.md`](tools/simulator/README.md) y la sección 3 de AGENTS.md. El simulador usa su propia base de datos, `agua_sim`.
