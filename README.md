# AI Monitoring Monorepo

This repository contains the full system, not just the web application. It is organized as a monorepo with two main runtime domains:

- `ros2_ws/`: edge robotics and perception pipeline
- `backend/`, `frontend/`, `k8s/`: API, UI, and deployment layer

The intended end-to-end flow is:

`Camera / ROS 2 -> perception and event processing -> FastAPI multi-agent layer -> operator UI / APIs / cloud deployment`

## Monorepo Structure

```text
ROS Core Link/
|- backend/          FastAPI + LangChain multi-agent API
|- frontend/         React dashboard
|- k8s/              Kubernetes manifests for backend and frontend
|- ros2_ws/          ROS 2 workspace for the intelligent security system
|- docker-compose.yml
`- README.md
```

## Architecture

### 1. Edge / Robotics Layer

The ROS 2 workspace in `ros2_ws/` contains the intelligent security system:

- camera publishing
- OpenCV-based vision detection
- event aggregation
- decision service
- control/alert actions
- mock or AWS-oriented cloud persistence

That subsystem is designed to run independently as the robotics edge pipeline.

### 2. Application / AI Layer

The top-level web stack adds a second layer on top of robotics events:

- `backend/`: FastAPI API with Perception, Analysis, Decision, and Action agents
- `frontend/`: operator-facing monitoring dashboard
- `k8s/`: deployment manifests for cloud environments

The backend supports two modes:

- **LLM mode** when `OPENAI_API_KEY` is configured
- **deterministic mode** when no key is present

### 3. Integration Boundary

The contract between the ROS 2 system and the application layer is HTTP:

- ROS 2 or any bridge process can forward processed events to `POST /event/ros`
- the backend normalizes those events through `backend/app/services/ros_bridge.py`
- the multi-agent pipeline classifies, explains, and publishes the result to the UI

This keeps the robotics layer decoupled from the web deployment layer.

## Repository Components

### `backend/`

FastAPI service with:

- `POST /analyze`
- `POST /event`
- `POST /event/ros`
- `POST /decision`
- `GET /events/latest`
- `GET /health`
- `WS /ws/logs`

Core backend responsibilities:

- event normalization
- risk analysis
- decision generation
- operator response generation
- real-time log streaming

### `frontend/`

React dashboard with:

- command and event input
- decision status cards
- trace visualization
- WebSocket log stream
- operator interaction history

### `k8s/`

Deployment assets for the web stack:

- backend deployment
- frontend deployment
- services
- ingress
- config map

### `ros2_ws/`

ROS 2 workspace for the intelligent security system package. This is the robotics side of the repository and should be treated as a first-class part of the monorepo, not as an unrelated subfolder.

## Local Development

### Backend

Linux/macOS:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

For local Vite development, point the frontend directly at the backend:

Linux/macOS:

```bash
cd frontend
npm install
VITE_API_BASE_URL=http://localhost:8000 \
VITE_WS_URL=ws://localhost:8000/ws/logs \
npm run dev
```

Windows PowerShell:

```powershell
cd frontend
npm install
$env:VITE_API_BASE_URL="http://localhost:8000"
$env:VITE_WS_URL="ws://localhost:8000/ws/logs"
npm run dev
```

### ROS 2 Workspace

The ROS 2 workspace is built and run separately from the web stack:

```bash
cd ros2_ws
colcon build --symlink-install
source install/setup.bash
ros2 launch intelligent_security_system system.launch.py
```

The exact ROS 2 prerequisites depend on the host environment and are not handled by the root `docker-compose.yml`.

## Integration Example

A typical integrated deployment looks like this:

1. Run the ROS 2 system from `ros2_ws/`
2. Publish or forward processed robotics events to `POST /event/ros`
3. Run the backend from `backend/`
4. Run the dashboard from `frontend/`
5. Review alerts, traces, and live logs in the browser

Example ROS-derived request:

```bash
curl -X POST http://localhost:8000/event/ros \
  -H "Content-Type: application/json" \
  -d '{
    "event_type": "ros_security_event",
    "summary": "multiple detections aggregated; suspicious movement",
    "zone": "dock_area",
    "camera_id": "ros_cam_3",
    "threat_score": 0.74
  }'
```

## Docker

The root `docker-compose.yml` covers the web application only:

- `backend`
- `frontend`

Run from the repository root:

```bash
docker compose build
docker compose up -d
```

Access points:

- frontend: `http://localhost:3000`
- backend: `http://localhost:8000`

The ROS 2 workspace is intentionally not part of this compose file, because robotics runtime dependencies are different from the web stack and should remain isolated.

## Kubernetes

The Kubernetes manifests in `k8s/` also target the web application layer only.

Build images:

```bash
docker build -t ai-monitoring-backend:latest ./backend
docker build -t ai-monitoring-frontend:latest ./frontend
```

Optional OpenAI secret:

```bash
kubectl create secret generic ai-monitoring-secrets \
  --from-literal=OPENAI_API_KEY=your_key_here
```

Apply manifests:

```bash
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/backend-deployment.yaml
kubectl apply -f k8s/frontend-deployment.yaml
kubectl apply -f k8s/services.yaml
kubectl apply -f k8s/ingress.yaml
```

## Environment

Backend settings live in `backend/.env.example`.

Important variables:

- `OPENAI_API_KEY`
- `LLM_MODEL`
- `RISK_ALERT_THRESHOLD`
- `RISK_ELEVATED_THRESHOLD`
- `MEMORY_WINDOW`
- `CORS_ORIGINS`
- `ROS2_BRIDGE_ENABLED`

## Validation Status

Validated in this workspace:

- Python syntax compilation for `backend/app`
- Python syntax compilation for `backend/tests`

Not fully validated in this sandbox:

- `npm install` and frontend production build
- Docker image builds
- Kubernetes rollout
- ROS 2 runtime execution

## Public Repository Positioning

If this repository is going to GitHub, the correct way to present it is as a monorepo with two clearly visible product areas:

- **edge robotics** in `ros2_ws/`
- **application platform** in `backend/`, `frontend/`, and `k8s/`

That is the repository shape now. There is no nested `project/` application wrapper anymore.
