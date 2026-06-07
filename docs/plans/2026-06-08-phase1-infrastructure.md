# Phase 1: Infrastructure Implementation Plan

> **Goal:** Set up project scaffolding: Docker, database, authentication, user roles, frontend layout.
> **Design Doc:** docs/specs/2026-06-08-furun-arbitrage-design.md
> **Coding Rule:** Every function MUST have detailed Chinese comments. Critical code lines also need Chinese comments.

---

## Tasks

| # | Task | Creates | Purpose |
|---|------|---------|---------|
| 1 | Docker + .env | docker-compose.yml, .env | PostgreSQL 16 + Redis 7 containers |
| 2 | requirements + config | requirements.txt, config.py | Python deps + pydantic-settings config |
| 3 | DB models | models/base.py, models/user.py, core/database.py | SQLAlchemy async models + engine |
| 4 | Auth service | services/auth_service.py, core/deps.py | JWT token, password hashing, get_current_user |
| 5 | Auth API | api/auth.py, api/__init__.py | Login/logout/captcha/refresh endpoints |
| 6 | User API | api/users.py | User CRUD (admin only) |
| 7 | FastAPI main | main.py | App entry: CORS, lifespan, health, metrics |
| 8 | DB seed | scripts/init_db.py | Create tables + seed admin user |
| 9 | Verify | manual + pytest | docker up -> API test -> health check |
| 10 | Commit | git | git add -A && git commit |

---

## Task 1: Docker + .env

**Files:** docker-compose.yml, .env

- [ ] **Step 1:** Create docker-compose.yml with PostgreSQL 16 + Redis 7 services
- [ ] **Step 2:** Create .env with all required environment variables
- [ ] **Step 3:** Run docker compose up -d and verify both services are healthy
- [ ] **Step 4:** Commit

## Task 2: requirements.txt + config.py

**Files:** backend/requirements.txt, backend/config.py

- [ ] **Step 1:** Create requirements.txt (fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, pydantic-settings, python-jose, passlib[bcrypt], python-multipart, redis, celery[redis], ccxt, structlog, tenacity, pandas, openpyxl, websockets, httpx, cryptography, prometheus-client)
- [ ] **Step 2:** Run pip install -r backend/requirements.txt
- [ ] **Step 3:** Create config.py with Settings(BaseSettings) class
  - Properties: DATABASE_URL (async), DATABASE_URL_SYNC (sync), REDIS_URL, CELERY_BROKER_URL, CELERY_RESULT_BACKEND
  - JWT: JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRE_MINUTES
  - AES: AES_ENCRYPTION_KEY (for API key encryption)
  - CORS_ORIGINS
  - get_settings() with @lru_cache singleton
- [ ] **Step 4:** Verify: python -c "from backend.config import get_settings; print(get_settings().APP_NAME)" outputs "FuRun"
- [ ] **Step 5:** Commit

## Task 3: Database Models

**Files:** backend/models/__init__.py, backend/models/base.py, backend/models/user.py, backend/core/__init__.py, backend/core/database.py

- [ ] **Step 1:** Create models/base.py
  - Base class (SQLAlchemy 2.0 DeclarativeBase)
  - TimestampMixin: created_at (server_default=func.now()), updated_at (onupdate=func.now())
- [ ] **Step 2:** Create core/database.py
  - create_async_engine() with pool_size=20, max_overflow=10, pool_pre_ping=True
  - async_sessionmaker()
  - get_db() async generator for FastAPI Depends
- [ ] **Step 3:** Create models/user.py
  - UserRole enum: super_admin, admin, trader, readonly
  - UserStatus enum: active, disabled
  - User model (tablename="users"): id(BIGINT PK), username(unique), password_hash, nickname, email, role, status, sound_alert_enabled, float_loss_alert_pct, telegram_chat_id, dingtalk_webhook
  - set_password(password): bcrypt hash via passlib
  - verify_password(password): bcrypt verify
- [ ] **Step 4:** Commit

## Task 4: Auth Service + Dependencies

**Files:** backend/services/__init__.py, backend/services/auth_service.py, backend/core/deps.py

- [ ] **Step 1:** Create core/deps.py
  - security = HTTPBearer()
  - create_access_token(user_id, username, role) -> JWT with HS256, 24h expiry
  - decode_access_token(token) -> payload (raises 401 on invalid)
  - get_current_user(Depends) -> User object (validates token, checks user exists and not disabled)
  - get_current_admin(Depends) -> User (checks role is admin/super_admin)
- [ ] **Step 2:** Create services/auth_service.py
  - authenticate_user(db, username, password) -> User | None
  - create_user(db, user_data) -> User
- [ ] **Step 3:** Commit

## Task 5: Auth API Endpoints

**Files:** backend/api/__init__.py, backend/api/auth.py

- [ ] **Step 1:** Create api/__init__.py with APIRouter that includes auth.router and users.router
- [ ] **Step 2:** Create api/auth.py
  - POST /api/v1/auth/login (username, password, captcha_verification) -> JWT token
  - POST /api/v1/auth/captcha/get -> captcha data (placeholder for now)
  - POST /api/v1/auth/captcha/check -> verify captcha (placeholder)
  - GET /api/v1/auth/user-info -> current user info + menu permissions
  - POST /api/v1/auth/logout -> clear token
  - POST /api/v1/auth/refresh-token -> new token
- [ ] **Step 3:** Commit

## Task 6: User API (Admin)

**Files:** backend/api/users.py

- [ ] **Step 1:** Create api/users.py with CRUD endpoints (admin-only)
  - GET /api/v1/admin/users (list, paginated)
  - POST /api/v1/admin/users (create)
  - GET /api/v1/admin/users/:id
  - PUT /api/v1/admin/users/:id
  - DELETE /api/v1/admin/users/:id
- [ ] **Step 2:** Commit

## Task 7: FastAPI main.py

**Files:** backend/main.py

- [ ] **Step 1:** Create main.py
  - FastAPI() with title/version/docs_url/redoc_url
  - lifespan: startup (create tables, log) / shutdown (dispose engine, log)
  - CORS middleware with settings.CORS_ORIGINS
  - Mount /metrics (prometheus asgi app)
  - Include api router with prefix /api/v1
  - /health, /health/live, /health/ready endpoints
  - structlog configuration
- [ ] **Step 2:** Run uvicorn backend.main:app --reload
- [ ] **Step 3:** Verify: curl http://localhost:8000/health returns {"status":"ok"}
- [ ] **Step 4:** Commit

## Task 8: Database Init Script

**Files:** scripts/init_db.py

- [ ] **Step 1:** Create init_db.py
  - Create all tables using Base.metadata.create_all
  - Seed super_admin user (username: admin, password: admin123)
- [ ] **Step 2:** Run python scripts/init_db.py
- [ ] **Step 3:** Verify by querying users table
- [ ] **Step 4:** Commit

## Task 9: Verify Everything

- [ ] **Step 1:** docker compose up -d (ensure postgres + redis are running)
- [ ] **Step 2:** python scripts/init_db.py
- [ ] **Step 3:** uvicorn backend.main:app --reload
- [ ] **Step 4:** curl POST /api/v1/auth/login -> get JWT token
- [ ] **Step 5:** curl GET /api/v1/auth/user-info with token -> get user data
- [ ] **Step 6:** curl GET /api/v1/admin/users with token -> list users
- [ ] **Step 7:** Verify /health, /docs (Swagger UI), /redoc all work

## Task 10: Final Commit

- [ ] git add -A
- [ ] git commit -m "feat: Phase 1 infrastructure complete - Docker + DB + Auth + API skeleton"

---

*Plan complete. Next: Phase 2 (Exchange integration + Market data).*
