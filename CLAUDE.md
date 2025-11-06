# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

FastAPI Wallet is a virtual wallet simulation API built with FastAPI following the "bigger applications" architecture pattern. The project implements:

- **Role-Based Access Control (RBAC)**:
  - Regular users: Manage only their own wallets and transactions
  - Staff users: Access and manage all wallets and transactions
  - Superusers: All staff permissions plus direct wallet balance modification

- **Multi-Wallet Support**: Users can have multiple wallets with different currencies (default: EUR)
- **Transaction Types**: Deposits, withdrawals, transfers (in/out)
- **Scheduled Transactions**: Immediate, one-time scheduled, or recurring (daily/weekly/monthly)
- **JWT Authentication**: Token-based authentication with OAuth2 password flow
- **Background Processing**: Celery + Redis for processing scheduled/recurring transactions

**Critical Design Decision**: Uses Decimal with 6 decimal precision (not floats) to prevent floating-point precision problems. Always use `Decimal` types for monetary values.

## Development Commands

```bash
# Install dependencies
poetry install

# Database migrations
poetry run alembic upgrade head
poetry run alembic revision --autogenerate -m "description"

# Docker Compose (recommended for development)
docker-compose up --build
docker-compose exec app alembic upgrade head

# Run development server with hot reload
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Start Celery worker and beat (for scheduled tasks)
poetry run celery -A app.tasks.celery_app worker --loglevel=info
poetry run celery -A app.tasks.celery_app beat --loglevel=info

# Run tests
poetry run pytest
poetry run pytest --cov=app --cov-report=html

# Lint code (Ruff is configured with specific rules in pyproject.toml)
poetry run ruff check .

# Type checking (strict mode enabled)
poetry run mypy .

# Format code (auto-fix)
poetry run ruff check --fix .
```

## Architecture Pattern: FastAPI "Bigger Applications"

This project follows the FastAPI recommended structure for larger applications with clear separation of concerns:

### Layered Architecture

1. **Routers** (`app/routers/`): HTTP endpoints and request/response handling
2. **Services** (`app/services/`): Business logic and orchestration
3. **Models** (`app/models/`): SQLAlchemy database models
4. **Schemas** (`app/schemas/`): Pydantic models for validation and serialization
5. **Dependencies** (`app/dependencies.py`): Reusable dependency injection functions
6. **Core** (`app/core/`): Configuration, database, security utilities
7. **Tasks** (`app/tasks/`): Celery background tasks

### Key Principles

- **Separation of Concerns**: Each layer has a single responsibility
- **Dependency Injection**: Use FastAPI's DI system for database sessions, authentication
- **Async/Await**: All database operations and I/O are async for better performance
- **Type Safety**: Full type hints on all functions (enforced by MyPy strict mode)

## Project Structure

```text
app/
├── core/
│   ├── config.py           # pydantic-settings for environment variables
│   ├── database.py         # Async SQLAlchemy session management
│   └── security.py         # Password hashing, JWT creation/validation
├── models/
│   ├── base.py             # Base model with UUID, created_at, updated_at
│   ├── user.py             # User model with role enum
│   ├── wallet.py           # Wallet model with Decimal balance
│   └── transaction.py      # Transaction with scheduling fields
├── schemas/
│   ├── user.py             # UserCreate (with password validation), UserResponse, Token
│   ├── wallet.py           # WalletCreate, WalletResponse, WalletUpdate
│   ├── transaction.py      # TransactionCreate (with amount validation), TransactionResponse
│   └── pagination.py       # CursorPagination, PaginatedResponse (generic)
├── services/
│   ├── user_service.py     # User registration, authentication, soft delete
│   ├── wallet_service.py   # Wallet CRUD with RBAC checks
│   └── transaction_service.py  # Transaction creation, pagination, cancellation
├── routers/
│   ├── auth.py             # POST /register, POST /login
│   ├── users.py            # GET/PATCH/DELETE /users/me
│   ├── wallets.py          # CRUD endpoints for wallets
│   └── transactions.py     # Create, list (paginated), get, cancel transactions
├── tasks/
│   ├── celery_app.py       # Celery config with beat schedule (every 5 min)
│   └── transaction_tasks.py  # Process pending scheduled/recurring transactions
├── dependencies.py         # get_current_user, require_role, require_staff, require_superuser
└── main.py                 # FastAPI app with router registration

alembic/
├── versions/               # Database migration files
├── env.py                  # Async Alembic environment
└── script.py.mako          # Migration template

tests/
├── conftest.py             # Fixtures: db_session, client, users with different roles
├── test_auth_integration.py
├── test_users_integration.py
├── test_wallets_integration.py
├── test_transactions_integration.py
└── test_role_permissions.py  # Unit tests for RBAC business logic
```

## Dependencies & Tech Stack

### Production Dependencies

- **fastapi**: Web framework
- **uvicorn[standard]**: ASGI server
- **pydantic**: Data validation (v2)
- **pydantic-settings**: Environment variable management
- **sqlalchemy[asyncio]**: ORM with async support (v2.0)
- **alembic**: Database migrations
- **asyncpg**: PostgreSQL async driver
- **python-jose[cryptography]**: JWT token handling
- **passlib[bcrypt]**: Password hashing
- **celery**: Distributed task queue
- **redis**: Message broker for Celery
- **email-validator**: Email validation for Pydantic
- **python-multipart**: Form data parsing (for OAuth2 password flow)

### Development Dependencies

- **pytest**: Testing framework
- **pytest-asyncio**: Async test support
- **httpx**: Async HTTP client for testing
- **ruff**: Fast linter and formatter
- **mypy**: Static type checker

### Code Quality Configuration

- **Ruff**: Line length 100, targeting Python 3.11+, configured with pycodestyle, pyflakes, isort, flake8-bugbear, flake8-comprehensions, and pyupgrade rules
- **MyPy**: Strict mode enabled with `disallow_untyped_defs=true` - all functions must have type annotations
- **pytest**: Async mode auto-enabled (`asyncio_mode = "auto"`) for testing async FastAPI endpoints

## Database Design

### Schema Decisions

1. **UUID Primary Keys**: All models use UUID4 for security (prevents ID enumeration)
2. **Timestamps**: All models have `created_at` and `updated_at` (auto-managed)
3. **Soft Deletes**: Users and Wallets have `deleted_at` timestamp (nullable)
4. **Decimal Precision**: `Numeric(18, 6)` for all monetary values (6 decimal places)
5. **Enums**: PostgreSQL native enums for user roles, transaction types, statuses, recurrence types
6. **Indexes**: Composite indexes on frequently queried columns (wallet_id + updated_at, status + updated_at)

### Models

**User**:
- `id` (UUID), `email` (unique), `password_hash`, `fullname`
- `role` (regular/staff/superuser), `is_active`, `deleted_at`
- Relationships: `wallets`, `performed_transactions`

**Wallet**:
- `id` (UUID), `user_id` (FK to User), `balance` (Decimal), `currency`
- `is_active`, `deleted_at`
- Constraint: `balance >= 0`
- Relationships: `user`, `transactions`

**Transaction**:
- `id` (UUID), `wallet_id` (FK to Wallet), `amount` (Decimal), `transaction_type`, `status`
- `description`, `scheduled_for`, `recurrence_type`, `performed_by` (FK to User, nullable)
- Constraint: `amount > 0`
- Indexes: `wallet_id`, `status`, `(wallet_id, updated_at)`, `(status, updated_at)`

### Migration Strategy

- Use Alembic for all schema changes
- Async migrations configured in `alembic/env.py`
- Initial migration: `20250104_0001-initial_migration.py` creates all tables, enums, indexes

## Authentication & Authorization

### JWT Token Flow

1. User registers via `POST /api/auth/register` (creates user + default wallet)
2. User logs in via `POST /api/auth/login` with email/password
3. Server returns JWT access token (expires in 30 minutes, configurable)
4. Client includes token in `Authorization: Bearer <token>` header
5. `get_current_user` dependency validates token and loads user from DB

### Role-Based Access Control (RBAC)

**Implementation**: Service layer enforces permissions based on user role

**Role Hierarchy**: Regular (0) < Staff (1) < Superuser (2)

**Permission Matrix**:

| Action | Regular | Staff | Superuser |
|--------|---------|-------|-----------|
| View own wallet | ✅ | ✅ | ✅ |
| View any wallet | ❌ | ✅ | ✅ |
| Create transaction for own wallet | ✅ | ✅ | ✅ |
| Create transaction for any wallet | ❌ | ✅ | ✅ |
| Cancel own transaction | ✅ | ✅ | ✅ |
| Cancel any transaction | ❌ | ✅ | ✅ |
| Modify wallet balance directly | ❌ | ❌ | ✅ |

**Dependencies**:
- `get_current_active_user`: Returns authenticated user
- `require_role(role)`: Factory for role-based dependencies
- `require_staff`: Requires staff or higher
- `require_superuser`: Requires superuser

**Service Layer**: All services check `current_user.role` and raise `HTTPException(403)` if unauthorized

## Validation Rules

### Password Strength (Pydantic validator)
- Minimum 8 characters
- At least 1 number
- At least 1 uppercase letter
- Validated in `UserCreate` and `UserUpdate` schemas

### Email (Pydantic EmailStr)
- RFC 5322 compliant email validation
- Uses `email-validator` library

### Transaction Amount (Pydantic Field validators)
- Minimum: €1.00
- Must be positive (enforced by Pydantic and database constraint)
- 6 decimal places

### Wallet Balance
- Must be >= 0 (database constraint: `balance_non_negative`)
- Withdrawals/transfers checked in service layer before execution
- 6 decimal places

### Currency
- 3-letter code (e.g., EUR, USD, GBP)
- Default: EUR
- No automatic conversion (see FUTURE.md for planned feature)

## Pagination Strategy

### Cursor-Based Pagination

**Why**: More consistent than offset/limit for real-time data

**Implementation**:
- Primary cursor: `updated_at` (most recent first)
- Secondary cursor: `id` (tie-breaker for same timestamp)
- Query: `WHERE (updated_at < cursor_updated_at) OR (updated_at = cursor_updated_at AND id < cursor_id)`
- Order: `ORDER BY updated_at DESC, id DESC`

**Schema**:
```python
CursorPagination:
  - cursor_updated_at: datetime | None
  - cursor_id: UUID | None
  - limit: int (default 20, max 100)

PaginatedResponse[T]:
  - items: list[T]
  - next_cursor_updated_at: datetime | None
  - next_cursor_id: UUID | None
  - has_more: bool
```

**Usage**: Transaction listing endpoint at `GET /api/transactions?wallet_id={id}&limit=20`

## Background Tasks (Celery)

### Configuration
- Broker: Redis
- Backend: Redis
- Serializer: JSON
- Timezone: UTC

### Scheduled Task: `process_scheduled_transactions`
- **Schedule**: Every 5 minutes (configurable in `celery_app.py`)
- **Purpose**: Process all transactions with `status=PENDING` and `scheduled_for <= now`
- **Actions**:
  1. Find pending transactions due for execution
  2. Check wallet balance (for withdrawals/transfers)
  3. Update wallet balance
  4. Mark transaction as `COMPLETED` or `FAILED`
  5. For recurring transactions: create next scheduled transaction

### Recurrence Calculation
- **Daily**: Add 1 day to `scheduled_for`
- **Weekly**: Add 7 days to `scheduled_for`
- **Monthly**: Add 30 days to `scheduled_for` (simple implementation)

**Note**: For production, consider `python-dateutil` for accurate month calculations

## Testing Strategy

### Integration Tests
- Test full HTTP request → response flow
- Use `AsyncClient` from `httpx`
- Override `get_db` dependency with test database
- Test all CRUD operations, authentication, pagination
- Located in: `test_*_integration.py`

### Unit Tests
- Test business logic in isolation
- Focus on permission checks and edge cases
- Mock database calls when appropriate
- Located in: `test_role_permissions.py`

### Fixtures (`conftest.py`)
- `db_session`: Fresh database for each test
- `client`: HTTP test client with dependency overrides
- `regular_user`, `staff_user`, `superuser`: Pre-created users with wallets
- `*_user_token`: JWT tokens for authenticated requests

### Test Database
- Separate database: `wallet_test_db`
- Tables created/dropped for each test function
- Async SQLAlchemy engine

## Important Context for Development

### Critical Rules

1. **Monetary Precision**: ALWAYS use `Decimal` with 6 decimal places for wallet balances and transaction amounts. Never use `float`.

2. **Security**:
   - Never commit `.env` files
   - Use UUID4 for all model IDs
   - Hash passwords with bcrypt before storing
   - Validate JWT tokens on every protected endpoint

3. **Role Checks**: Enforce permissions in service layer, not just at router level

4. **Transactions**: Each transaction independently updates wallet balance (no related_transaction_id or double-entry)

5. **Soft Deletes**: Set `deleted_at` timestamp for Users and Wallets (don't actually delete from DB)

6. **Pagination**: Use cursor-based pagination with `updated_at` + `id` for consistency

7. **Type Safety**: All functions must have complete type annotations (enforced by MyPy)

### Common Patterns

**Creating a new endpoint**:
1. Add Pydantic schema in `app/schemas/`
2. Add service method in `app/services/` with business logic
3. Add router function in `app/routers/` using the service
4. Add integration test in `tests/test_*_integration.py`
5. Add unit test if complex business logic

**Adding a new model**:
1. Create model in `app/models/` inheriting from `Base, UUIDMixin, TimestampMixin`
2. Import in `app/models/__init__.py`
3. Create Alembic migration: `alembic revision --autogenerate -m "add model"`
4. Review and apply migration: `alembic upgrade head`

**Adding validation**:
- Use Pydantic `Field` for basic validation (min, max, regex)
- Use `@field_validator` for complex validation logic
- Add database constraints for data integrity

### API Documentation

- **Swagger UI**: `/api/docs`
- **ReDoc**: `/api/redoc`
- **Health Check**: `/health`

### Environment Variables

See `.env` for all required configuration. Key variables:
- `DATABASE_URL`: PostgreSQL connection string
- `SECRET_KEY`: JWT signing key (change in production!)
- `REDIS_URL`: Redis connection for Celery
- `ACCESS_TOKEN_EXPIRE_MINUTES`: JWT expiration (default: 30)

### Production Deployment

1. Set `DEBUG=False` in `.env`
2. Use strong `SECRET_KEY`
3. Run with multiple workers: `--workers 4`
4. Start Celery worker and beat processes
5. Set up database backups
6. Configure HTTPS/TLS
7. Set up monitoring and logging

## Future Features

See [FUTURE.md](./FUTURE.md) for planned enhancements including:
- Currency conversion with live exchange rates (ECB, Open Exchange Rates, forex-python)
- Transaction fees
- Multi-factor authentication
- Advanced analytics and reporting
- Webhook notifications
- Batch operations

## Python Version

Requires Python 3.12.3+
