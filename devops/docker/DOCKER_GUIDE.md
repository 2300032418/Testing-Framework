# Automated Performance Testing Framework — Docker Containerization Guide

This guide provides end-to-end instructions for building, running, and managing the containerized Automated Performance Testing Framework on **Windows** using **Docker Desktop** (with WSL2 or Hyper-V backend).

---

## Architecture Overview

```
                      +-----------------------------------+
                      |      Host Browser / Client        |
                      |   http://localhost:5173 or :80    |
                      +-----------------+-----------------+
                                        |
                                        v
                 [ Docker Bridge Network: perf_testing_network ]
                                        |
     +----------------------------------+----------------------------------+
     |                                                                     |
     v                                                                     v
+-------------------------+      Proxy /api/       +------------------------------------+
|  perf_frontend          | ---------------------> |  perf_backend                      |
|  - Nginx 1.27 (Alpine)  |                        |  - Python 3.12 (Django REST API)   |
|  - React Vite SPA       |                        |  - OpenJDK 17 (JRE Headless)       |
|  - Port 80 / 5173       |                        |  - Apache JMeter 5.6.3 (CLI)       |
|  - Health: /healthz     |                        |  - Port 8000                       |
+-------------------------+                        |  - Health: /api/health/            |
                                                   +-----------------+------------------+
                                                                     |
                                                     Database Conn   | Port 3306
                                                                     v
                                                   +------------------------------------+
                                                   |  perf_db                           |
                                                   |  - MySQL 8.0 Server                |
                                                   |  - Volume: mysql_data              |
                                                   |  - Health: mysqladmin ping         |
                                                   +------------------------------------+
```

---

## 1. Prerequisites for Windows Users

1. **Docker Desktop for Windows**:
   - Install from [Docker Desktop Official Site](https://www.docker.com/products/docker-desktop/).
   - Ensure the WSL2 backend or Hyper-V backend is enabled.
   - Start Docker Desktop and verify it is running in your Windows taskbar.
2. Verify Docker CLI is accessible:
   - Open Command Prompt (`cmd`) or PowerShell:
     ```powershell
     docker --version
     docker compose version
     ```

---

## 2. Environment Configuration

Before starting containers, copy the template `.env.example` to `.env`:

### In PowerShell:
```powershell
Copy-Item .env.example .env
```

### In Command Prompt (CMD):
```cmd
copy .env.example .env
```

> **Security Note:** `.env` contains database passwords and Django secret keys. The `.gitignore` and `.dockerignore` files prevent committing `.env` to version control.

---

## 3. Quick Start Commands (Build & Run)

### In PowerShell:
```powershell
# 1. Build all container images without cache
docker compose build --no-cache

# 2. Start all services in the background (detached mode)
docker compose up -d

# 3. Monitor startup logs in real-time
docker compose logs -f
```

### In Command Prompt (CMD):
```cmd
:: 1. Build all container images without cache
docker compose build --no-cache

:: 2. Start all services in the background (detached mode)
docker compose up -d

:: 3. Monitor startup logs in real-time
docker compose logs -f
```

---

## 4. Health Check Verification

All 3 containers have automated health checks configured:

```powershell
# View running containers and their health status
docker compose ps
```

Expected Output:
```text
NAME             IMAGE                  COMMAND                  SERVICE    STATUS
perf_db          mysql:8.0              "docker-entrypoint.s…"   db         Up (healthy)
perf_backend     testing-backend        "/usr/local/bin/dock…"   backend    Up (healthy)
perf_frontend    testing-frontend       "/docker-entrypoint.…"   frontend   Up (healthy)
```

### Test Individual Health Endpoints:

#### In PowerShell:
```powershell
# Check Frontend Nginx Health
curl http://localhost/healthz

# Check Backend API Health
curl http://localhost:8000/api/health/

# Check MySQL Ping
docker exec -it perf_db mysqladmin ping -h 127.0.0.1 -u root -p
```

#### In Command Prompt (CMD):
```cmd
curl http://localhost/healthz
curl http://localhost:8000/api/health/
docker exec -it perf_db mysqladmin ping -h 127.0.0.1 -u root -p
```

---

## 5. Accessing the Application

Once running, the application is accessible on:
- **Frontend Dashboard (Nginx):** [http://localhost](http://localhost) or [http://localhost:5173](http://localhost:5173)
- **Django REST API Root:** [http://localhost:8000/api/](http://localhost:8000/api/)
- **Backend Health Check:** [http://localhost:8000/api/health/](http://localhost:8000/api/health/)
- **Sample JMeter Target App:** [http://localhost:8000/api/sample-target/](http://localhost:8000/api/sample-target/)
- **MySQL Database Port:** `localhost:3306`

---

## 6. Verifying Apache JMeter Inside Backend

To verify that Java OpenJDK 17 and Apache JMeter 5.6.3 run headlessly inside the backend container:

```powershell
# Check JMeter version inside container
docker exec -it perf_backend jmeter -v

# Check Java runtime inside container
docker exec -it perf_backend java -version
```

---

## 7. Useful Operational Commands (Windows)

### View Logs for a Specific Service:
```powershell
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

### Run Django Migrations Manually:
```powershell
docker exec -it perf_backend python manage.py migrate
```

### Create a Superuser in the Backend:
```powershell
docker exec -it perf_backend python manage.py createsuperuser
```

### Re-seed Demo Test Data:
```powershell
docker exec -it perf_backend python manage.py seed_data
```

### Access Container Shell:
```powershell
# Backend (Python + JMeter)
docker exec -it perf_backend /bin/bash

# Database (MySQL CLI)
docker exec -it perf_db mysql -u perf_user -p perf_testing_db
```

---

## 8. Stopping and Teardown

### Stop Containers (Preserves MySQL Data and JMeter JTL Results):
```powershell
docker compose down
```

### Stop Containers AND Wipe Persistent Volumes (Clean Slate Reset):
```powershell
docker compose down -v
```

### Remove Unused Images and Free Disk Space:
```powershell
docker system prune -f
```
