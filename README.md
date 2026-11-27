# Automated Performance Testing Framework

An enterprise-ready, web-based platform designed for developers and QA engineers to register web applications, configure performance test scenarios, trigger automated Apache JMeter load tests, analyze telemetry metrics, and generate detailed reports.

---

## 1. System Architecture

The platform follows a modular, decoupled multi-tier architecture:

```
+-------------------------------------------------------------------------+
|                              Client Layer                               |
|       React.js (v18) + Vite + Recharts + Lucide Icons (Port 5173)       |
+-------------------------------------------------------------------------+
                                    |
                           HTTP / REST / JSON
                                    v
+-------------------------------------------------------------------------+
|                           API & Backend Layer                           |
|       Django 5.x + Django REST Framework + CORS Headers (Port 8000)     |
|   - apps.core: Health checks, system status, orchestration router       |
+-------------------------------------------------------------------------+
             |                                             |
             v                                             v
+-----------------------------+               +---------------------------+
|       Database Layer        |               | Performance Engine Layer  |
|      MySQL 8.0 (Port 3306)  |               | Apache JMeter Non-GUI CLI |
| (Host, Port, User, Pass via |               |  - JMX Scenario Builder   |
|     Environment Vars)       |               |  - JTL / CSV Results      |
+-----------------------------+               +---------------------------+
                                                           |
                                                           v
                                              +---------------------------+
                                              | Observability (Planned)   |
                                              |  Prometheus + Grafana     |
                                              +---------------------------+
```

### Architecture Highlights:
- **Frontend (Presentation Tier):** Single Page Application (SPA) built using React.js and Vite for ultra-fast HMR. Handles user authentication, application registration, test plan configuration, and interactive data visualization powered by **Recharts**.
- **Backend (Service Tier):** Python Django and Django REST Framework (DRF). Provides secure RESTful API endpoints, request validation, authentication, and acts as the central coordinator for test scheduling and metric processing.
- **Database (Persistence Tier):** MySQL 8.0 storing application metadata, test scenarios, run history, and aggregated performance benchmarks. All credentials are parameterized via `.env`.
- **Performance Engine (Execution Tier):** Apache JMeter CLI runner invoked in non-GUI mode by backend workers to perform high-concurrency load and stress tests.
- **DevOps Tier:** Containerized with multi-stage Dockerfiles, Docker Compose for local full-stack execution, and Jenkinsfile for automated CI/CD validation.

---

## 2. Frontend-Backend Communication

Communication between the frontend and backend operates over standard **HTTP REST APIs**:

1. **Client Setup (`frontend/src/services/api.js`):**
   - Centralized Axios client configured with `baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'`.
   - Sends requests with `Content-Type: application/json` and standard request headers.

2. **CORS Handling (`backend/config/settings.py`):**
   - Handled via `django-cors-headers`.
   - The middleware intercepts cross-origin preflight `OPTIONS` requests from `http://localhost:5173`.
   - Allowed origins are controlled by the `CORS_ALLOWED_ORIGINS` environment variable.

3. **Data Flow Example:**
   ```
   [User interacts with React Dashboard]
                    │
                    ▼
     Axios GET /api/health/ (Port 5173 -> Port 8000)
                    │
                    ▼
    [Django CorsMiddleware validates origin]
                    │
                    ▼
    [apps.core.views.health_check validates DB & Service state]
                    │
                    ▼
     JSON Response 200 OK:
     {
       "status": "healthy",
       "service": "Automated Performance Testing Framework API",
       "version": "1.0.0",
       "database": { "engine": "...", "host": "127.0.0.1", ... }
     }
                    │
                    ▼
    [React state updates and renders status badges & terminal logs]
   ```

---

## 3. Project Directory Structure

```
Testing Framework/
├── .env.example                     # Master environment variables template
├── .gitignore                       # Git ignore rules for Python, Node, MySQL, JMeter
├── README.md                        # Documentation & setup guide
├── backend/                         # Django REST Framework Backend
│   ├── .env.example                 # Backend-specific environment template
│   ├── manage.py                    # Django administration script
│   ├── requirements.txt             # Python backend dependencies
│   ├── apps/                        # Scalable modular Django apps
│   │   ├── __init__.py
│   │   └── core/                    # Core health check & registry app
│   │       ├── __init__.py
│   │       ├── apps.py
│   │       ├── urls.py
│   │       └── views.py
│   └── config/                      # Django project configuration
│       ├── __init__.py              # PyMySQL compatibility wrapper
│       ├── asgi.py                  # ASGI entrypoint
│       ├── settings.py              # Environment-driven settings & MySQL config
│       ├── urls.py                  # Master routing configuration
│       └── wsgi.py                  # WSGI entrypoint
├── devops/                          # DevOps & Containerization assets
│   ├── docker/
│   │   ├── Dockerfile.backend       # Multi-stage Python build
│   │   ├── Dockerfile.frontend      # Multi-stage Vite + Nginx build
│   │   └── docker-compose.yml       # Full-stack composition (DB, Backend, Frontend)
│   └── jenkins/
│       └── Jenkinsfile              # Declarative CI/CD pipeline
└── frontend/                        # React.js + Vite Frontend
    ├── .env.example                 # Frontend-specific environment template
    ├── index.html                   # HTML entrypoint
    ├── package.json                 # Node dependencies (React, Recharts, Axios, Lucide)
    ├── vite.config.js               # Vite configuration
    ├── public/                      # Static assets
    └── src/                         # Application source code
        ├── App.css                  # UI theme & styling
        ├── App.jsx                  # Main dashboard component
        ├── index.css                # Base CSS variables & resets
        ├── main.jsx                 # React root renderer
        ├── assets/                  # Images and SVG icons
        ├── components/              # Modular UI components
        └── services/                # API integration layer
            └── api.js               # Axios client & endpoints
```

---

## 4. Installation & Execution Guide (Windows 10 / 11)

### Prerequisites:
- **Python 3.10+** (Python 3.12 verified)
- **Node.js 18+** and **npm**
- **MySQL 8.0 Server** (running locally or via Docker)

---

### Step 1: Environment Configuration

Open PowerShell or CMD in the project root:

#### In Windows PowerShell:
```powershell
# Copy environment variable templates
Copy-Item .env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

#### In Windows CMD:
```cmd
copy .env.example backend\.env
copy frontend\.env.example frontend\.env
```

Edit `backend\.env` to configure your MySQL database credentials:
```env
DB_ENGINE=django.db.backends.mysql
DB_NAME=perf_testing_db
DB_USER=root
DB_PASSWORD=your_actual_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

---

### Step 2: Backend Setup (Django REST Framework)

Open a terminal dedicated to the backend:

#### Windows PowerShell:
```powershell
cd backend

# Create Python virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r requirements.txt

# Run system verification
python manage.py check

# Start development server
python manage.py runserver 8000
```

#### Windows CMD:
```cmd
cd backend

:: Create Python virtual environment
python -m venv venv

:: Activate virtual environment
venv\Scripts\activate.bat

:: Install backend dependencies
pip install -r requirements.txt

:: Run system verification
python manage.py check

:: Start development server
python manage.py runserver 8000
```

Backend will be available at: **`http://localhost:8000/api/health/`**

---

### Step 3: Frontend Setup (React + Vite)

Open a separate terminal window dedicated to the frontend:

#### Windows PowerShell or CMD:
```cmd
cd frontend

# Install frontend dependencies
npm install

# Start Vite development server
npm run dev
```

Frontend will be available at: **`http://localhost:5173`**

---

### Step 4: Full-Stack Docker Deployment (Production-Ready)

To run the entire containerized stack (MySQL 8.0 + Django REST with OpenJDK/JMeter + React Nginx SPA) using Docker Compose:

#### Windows PowerShell:
```powershell
# Copy environment configuration
Copy-Item .env.example .env

# Build and start all 3 services in detached mode
docker compose up --build -d

# Check service health status
docker compose ps

# View backend logs (including JMeter & database readiness)
docker compose logs -f backend
```

#### Windows CMD:
```cmd
:: Copy environment configuration
copy .env.example .env

:: Build and start all 3 services in detached mode
docker compose up --build -d

:: Check service health status
docker compose ps

:: View backend logs (including JMeter & database readiness)
docker compose logs -f backend
```

- **Frontend Application:** `http://localhost:5173` or `http://localhost`
- **Django REST API:** `http://localhost:8000/api/`
- **Health Check:** `http://localhost:8000/api/health/`
- **JMeter Target Endpoint:** `http://localhost:8000/api/sample-target/`

See [DOCKER_GUIDE.md](file:///c:/Users/lalit/OneDrive/Desktop/Testing Framework/devops/docker/DOCKER_GUIDE.md) for full Windows operational instructions, database backup commands, and health verification.
