README- VERSION 2:-
first version : around 15NOV
second version: 5-12-2026


# IntelliStock — Intelligent Inventory Management System

IntelliStock is a backend-focused inventory management platform designed to manage products, suppliers, warehouses and stock movements while providing reliable low-stock alerts. It emphasizes transactional consistency, concurrency control, asynchronous processing and fault recovery.

> **Project status:** Active development. Core inventory and notification functionality implemented; purchase and sales management is the next phase.

## Features

### Inventory management
- Product, category, supplier and warehouse management.
- Multi-warehouse inventory with configurable reorder levels.
- Stock-in, stock-out and inter-warehouse transfers.
- Stock movement history, filtering and pagination.
- Low-stock monitoring.
- Database constraints and row-level locking for inventory operations.

### Authentication and authorization
- JWT-based authentication and Argon2 password hashing.
- Role-based access control (admin, manager and staff).
- Protected API endpoints and centralized exception handling.

### Caching
- Redis-backed product list caching with TTL and cache invalidation.

### Resilient notification system
- Asynchronous low-stock email alerts using Celery and Redis.
- Threshold-crossing detection and duplicate-alert prevention.
- Persistent notification records in PostgreSQL.
- Notification lifecycle: `PENDING`, `SENDING`, `SENT`, `FAILED`.
- Automatic retries for eligible SMTP failures.
- Manual retry and resolution endpoints.
- Scheduled recovery of stale pending notifications using Celery Beat.
- Atomic task claiming using PostgreSQL row-level locks to prevent concurrent duplicate processing.
- Recovery following Redis unavailability.
- Manual review of uncertain SMTP delivery outcomes rather than blindly resending.

## Technology stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| ORM and validation | SQLAlchemy, Pydantic v2 |
| Database | PostgreSQL, psycopg |
| Migrations | Alembic |
| Cache and message broker | Redis |
| Background processing | Celery, Celery Beat |
| Authentication | PyJWT, Argon2 (pwdlib) |
| Email | SMTP |
| Testing | pytest, FastAPI TestClient |
| Local infrastructure | Docker |
| API documentation | Swagger UI, OpenAPI |

## Architecture

```mermaid
flowchart LR
    Client[API Client / Swagger UI] --> API
    subgraph Application[Application Layer]
        API[FastAPI]
        Auth[JWT / RBAC]
        API --> Auth
    end
    subgraph Persistence[Data and Messaging]
        DB[(PostgreSQL)]
        Redis[(Redis)]
    end
    subgraph Background[Background Processing]
        Beat[Celery Beat]
        Worker[Celery Worker]
    end
    API -->|Transactions| DB
    API <-->|Cache| Redis
    API -->|Publish tasks| Redis
    Beat -->|Schedule recovery| Redis
    Redis -->|Consume tasks| Worker
    Worker -->|Claim and update alerts| DB
    Worker --> SMTP[SMTP Server]
    SMTP --> Recipient[Email Recipient]
    classDef app fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef data fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef bg fill:#fef3c7,stroke:#d97706,color:#78350f
    class API,Auth app
    class DB,Redis data
    class Beat,Worker bg
```

PostgreSQL stores inventory and persistent notification state. Redis provides caching and task transport. FastAPI publishes tasks, Celery workers execute them, and Celery Beat schedules recovery scans.

### Notification recovery workflow

```mermaid
flowchart TD
    A[Stock crosses reorder threshold] --> B[Persist pending notification]
    B --> C[Commit database transaction]
    C --> D{Publish task to Redis}
    D -->|Success| E[Worker claims notification]
    D -->|Failure| F[Notification remains pending]
    F --> G[Scheduled recovery scan]
    G --> D
    E --> H[SENDING]
    H -->|SMTP success| I[SENT]
    H -->|Retryable pre-submission failure| J[Retry or FAILED]
    H -->|Uncertain submission outcome| K[Manual review]
```

| Recovery configuration | Value |
|---|---|
| Scheduled scan interval | 5 minutes |
| Pending notification grace period | 10 minutes |
| Maximum scheduled recovery attempts | 3 |
| Maximum automatic SMTP retries | 3 |
| Recovery batch size | 50 |

The design reduces duplicate processing and recovers pending notifications after broker failures. It does not guarantee exactly-once email delivery across SMTP and database failures.

### Notification state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Persist alert
    PENDING --> SENDING: Atomic claim
    SENDING --> SENT: SMTP submission succeeds
    SENDING --> PENDING: Retryable pre-submission failure
    SENDING --> FAILED: SMTP retries exhausted
    PENDING --> FAILED: Recovery attempts exhausted
    FAILED --> PENDING: Manual retry
    PENDING --> PENDING: Scheduled requeue
    SENDING --> SENDING: Uncertain delivery / review
    SENDING --> SENT: Manual resolution
    SENDING --> FAILED: Manual resolution
```

### Concurrent worker execution

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as PostgreSQL
    participant B as Worker B
    participant Mail as SMTP
    par Duplicate tasks arrive
        A->>DB: SELECT FOR UPDATE
        B->>DB: SELECT FOR UPDATE
    end
    Note over A,DB: Example: A acquires lock first
    DB-->>A: PENDING
    A->>DB: Set SENDING and commit
    DB-->>B: SENDING (after lock release)
    B->>DB: Release transaction without sending
    Note over B: Duplicate task skipped
    A->>Mail: Submit email
    Mail-->>A: Success
    A->>DB: Set SENT and commit
```

### Recovery after a Redis outage

```mermaid
sequenceDiagram
    participant API as FastAPI
    participant DB as PostgreSQL
    participant R as Redis
    participant Beat as Celery Beat
    participant W as Celery Worker
    API->>DB: Commit PENDING notification
    API-xR: Publish fails (Redis unavailable)
    Note over API,DB: Notification remains durable
    Note over R: Redis restored
    Beat->>R: Publish recovery scan
    R->>W: Execute recovery task
    W->>DB: Find stale PENDING alerts
    DB-->>W: Eligible notifications
    W->>DB: Update recovery attempt and timestamp
    W->>R: Requeue notification
    R->>W: Execute notification task
    W->>DB: Claim and commit SENDING
    Note over W: SMTP submission succeeds
    W->>DB: Commit SENT
```

The manual-retry outage test returned HTTP 503 while preserving the pending notification. Automatic recovery succeeded after Redis was restored and the test timestamp was artificially aged.

### Stock-out transaction

```mermaid
flowchart TD
    A[Stock-out request] --> B[Authenticate and authorize]
    B --> C[Lock warehouse stock row]
    C --> D{Sufficient stock?}
    D -->|No| E[Reject request]
    D -->|Yes| F[Deduct quantity and record movement]
    F --> G{Crossed reorder threshold?}
    G -->|No| J[Commit transaction]
    G -->|Yes| H{Duplicate-alert guard allows?}
    H -->|No| J
    H -->|Yes| I[Create PENDING notification]
    I --> J
    J --> K{New notification?}
    K -->|No| L[Return stock result]
    K -->|Yes| M[Attempt asynchronous publish]
    M --> L
    M -. Publish failure .-> N[Scheduled recovery later]
```

### Product list caching

```mermaid
flowchart TD
    A[GET products] --> B[Authenticate and authorize]
    B --> C{Redis cache hit?}
    C -->|Yes| D[Return cached product list]
    C -->|Miss or unavailable| E[Query PostgreSQL]
    E --> F[Serialize response]
    F --> G[Attempt cache write with TTL]
    G --> H[Return product list]
    I[Product mutation] --> J[Commit database changes]
    J --> K[Invalidate product list cache]
```

## Database entities

| Entity | Responsibility |
|---|---|
| User | Authentication and roles |
| Product | Product details and SKU |
| Category | Product classification |
| Supplier | Supplier information |
| Warehouse | Warehouse information |
| WarehouseStock | Product quantities and reorder levels per warehouse |
| StockMovement | Inventory movement history |
| Notification | Alert state, retry and recovery tracking |

### Entity relationship diagram

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : classifies
    SUPPLIER o|--o{ PRODUCT : supplies
    PRODUCT ||--o{ WAREHOUSE_STOCK : tracked_in
    WAREHOUSE ||--o{ WAREHOUSE_STOCK : holds
    PRODUCT ||--o{ STOCK_MOVEMENT : records
    WAREHOUSE ||--o{ STOCK_MOVEMENT : occurs_at
    PRODUCT ||--o{ NOTIFICATION : concerns
    WAREHOUSE ||--o{ NOTIFICATION : concerns
    USER {
        int id PK
        string email UK
        string role
    }
    PRODUCT {
        int id PK
        string sku UK
        int category_id FK
        int supplier_id FK
    }
    CATEGORY {
        int id PK
        string name UK
    }
    SUPPLIER {
        int id PK
        string name UK
    }
    WAREHOUSE {
        int id PK
        string name UK
    }
    WAREHOUSE_STOCK {
        int id PK
        int product_id FK
        int warehouse_id FK
        int quantity
        int reorder_level
    }
    STOCK_MOVEMENT {
        int id PK
        int product_id FK
        int warehouse_id FK
        string movement_type
        int quantity
    }
    NOTIFICATION {
        int id PK
        int product_id
        int warehouse_id
        string status
        int recovery_attempts
        datetime last_queued_at
    }
```

This is a simplified logical ER diagram, not an exhaustive physical schema. Warehouse stock has a composite uniqueness constraint on product and warehouse. Notification links represent logical associations.

## API overview

| Endpoint | Responsibility |
|---|---|
| `/auth` | Registration and authentication |
| `/products` | Product management |
| `/categories` | Category management |
| `/suppliers` | Supplier management |
| `/warehouses` | Warehouse management |
| `/stock` | Inventory queries and operations |
| `/stock/in` | Stock-in operations |
| `/stock/out` | Stock-out operations |
| `/stock/transfer` | Warehouse transfers |
| `/stock/low-stock` | Low-stock inventory |
| `/stock/movements` | Stock movement history |
| `/notifications` | Notification history |
| `/notifications/{notification_id}/retry` | Manual notification retry |
| `/notifications/{notification_id}/resolve` | Manual resolution of uncertain outcomes |

Interactive API documentation is available at `http://localhost:8000/docs` when the backend is running.

## Local development

### Prerequisites

- Python 3.12
- PostgreSQL
- Docker (for local Redis)
- SMTP account for email notifications

Run the following commands from the backend directory. Examples use Windows PowerShell.

### 1. Set up Python environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a local `.env` file using the database, JWT, Redis and SMTP configuration expected by the application. Never commit real credentials or the `.env` file.

Known environment settings include `REDIS_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` and `LOW_STOCK_ALERT_EMAIL`. Consult the application configuration for the exact database and JWT variable names.

### 2. Start Redis

For a new local container:

```powershell
docker run -d --name intellistock-redis -p 127.0.0.1:6379:6379 redis:latest
```

For an existing container:

```powershell
docker start intellistock-redis
```

### 3. Apply database migrations

```powershell
alembic upgrade head
```

### 4. Start the API

```powershell
uvicorn app.main:app --reload
```

### 5. Start Celery worker

In a separate terminal with the virtual environment activated:

```powershell
celery -A app.celery_app worker --loglevel=INFO --pool=solo
```

The solo pool is used for local Windows development.

### 6. Start Celery Beat

In another terminal:

```powershell
celery -A app.celery_app beat --loglevel=INFO
```

## Testing

Run the automated test suite from the backend directory:

```powershell
python -m pytest
```

The project includes unit and integration tests for core backend functionality. Notification reliability has also been validated through manual integration and failure-scenario testing:

- Normal email delivery and retry handling.
- Scheduled recovery and recovery attempt exhaustion.
- Recovery of pending notifications with missing queue timestamps.
- Sequential and concurrent duplicate task execution.
- Exclusion of recently queued notifications from recovery.
- Redis outage during manual retry, followed by automatic recovery after Redis restoration.

These tests validate specific scenarios rather than proving correctness under all possible infrastructure failures.

## Roadmap

- [x] Core inventory management
- [x] Multi-warehouse stock management and movement tracking
- [x] Database migrations and constraints
- [x] JWT authentication and role-based authorization
- [x] Redis product caching
- [x] Celery-based low-stock notifications and scheduled recovery
- [ ] Purchase orders, goods receipts and partial deliveries
- [ ] Customer management and sales orders
- [ ] Inventory reservation and transactional order fulfilment
- [ ] Business analytics and reporting
- [ ] ML-based demand forecasting, stockout risk and reorder recommendations
- [ ] Angular frontend and dashboards
- [ ] Expanded automated testing, security and performance hardening
- [ ] Docker Compose, CI/CD and AWS deployment

## Engineering focus

IntelliStock is designed as a practical exploration of backend engineering beyond basic CRUD: relational data modeling, transaction boundaries, concurrency control, cache consistency, asynchronous task processing, failure recovery and maintainable API design.
