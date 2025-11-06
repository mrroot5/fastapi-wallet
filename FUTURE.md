# Future Features & Improvements

This document outlines potential features and improvements for the FastAPI Wallet project.

## Currency Conversion

### Overview
Currently, the wallet system supports multiple currencies (EUR, USD, etc.) but does not perform automatic currency conversion. This feature would allow:
- Converting balances between different currencies
- Displaying wallet balances in a preferred currency
- Handling cross-currency transfers
- Real-time or cached exchange rates

### Implementation Suggestions

#### Option 1: Open Exchange Rates API (Recommended for Production)
**Library:** `requests` (built-in) or `httpx` (already in dependencies)

**Service:** [Open Exchange Rates](https://openexchangerates.org/)

**Features:**
- Free tier: 1,000 requests/month
- 170+ currencies
- Historical rates
- Real-time updates

**Example Implementation:**
```python
import httpx
from decimal import Decimal

async def get_exchange_rate(from_currency: str, to_currency: str) -> Decimal:
    """Get exchange rate from Open Exchange Rates API."""
    api_key = settings.OPEN_EXCHANGE_RATES_API_KEY
    url = f"https://openexchangerates.org/api/latest.json?app_id={api_key}"

    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        data = response.json()

        # Convert via USD (base currency)
        from_rate = Decimal(str(data["rates"][from_currency]))
        to_rate = Decimal(str(data["rates"][to_currency]))

        return to_rate / from_rate

async def convert_amount(
    amount: Decimal,
    from_currency: str,
    to_currency: str
) -> Decimal:
    """Convert amount between currencies."""
    if from_currency == to_currency:
        return amount

    rate = await get_exchange_rate(from_currency, to_currency)
    return (amount * rate).quantize(Decimal("0.000001"))
```

#### Option 2: forex-python (Simple, No API Key)
**Library:** `forex-python`

**Installation:**
```bash
poetry add forex-python
```

**Features:**
- No API key required
- Free and open source
- Uses data from multiple sources
- May have rate limits or reliability issues

**Example Implementation:**
```python
from forex_python.converter import CurrencyRates
from decimal import Decimal

c = CurrencyRates()

def convert_amount(
    amount: Decimal,
    from_currency: str,
    to_currency: str
) -> Decimal:
    """Convert amount between currencies."""
    if from_currency == to_currency:
        return amount

    rate = Decimal(str(c.get_rate(from_currency, to_currency)))
    return (amount * rate).quantize(Decimal("0.000001"))
```

#### Option 3: European Central Bank (Free, No API Key)
**Library:** Built-in `httpx` or `requests`

**Service:** [ECB Exchange Rates](https://www.ecb.europa.eu/stats/eurofxref/)

**Features:**
- Free, no API key
- Official EU rates
- Updated daily
- Reliable for EUR-based conversions
- Limited to ~40 currencies

**Example Implementation:**
```python
import httpx
import xml.etree.ElementTree as ET
from decimal import Decimal

async def get_ecb_rates() -> dict[str, Decimal]:
    """Fetch exchange rates from ECB."""
    url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"

    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        root = ET.fromstring(response.text)

        # Parse XML and extract rates
        rates = {"EUR": Decimal("1.0")}
        for cube in root.findall(".//{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube[@currency]"):
            currency = cube.get("currency")
            rate = cube.get("rate")
            rates[currency] = Decimal(rate)

        return rates
```

### Database Schema Changes

Add a new table for caching exchange rates:

```python
class ExchangeRate(Base, UUIDMixin, TimestampMixin):
    """Exchange rate model for currency conversions."""

    __tablename__ = "exchange_rates"

    from_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    to_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g., "ECB", "OpenExchangeRates"
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_exchange_rates_currencies", "from_currency", "to_currency"),
    )
```

### API Endpoints

Add new endpoints for currency operations:

```
GET  /api/exchange-rates/{from_currency}/{to_currency}
  - Get current exchange rate

POST /api/wallets/{wallet_id}/convert
  - Convert wallet to different currency
  - Request: {"target_currency": "USD"}
  - Response: Updated wallet with new currency and converted balance

GET  /api/wallets/{wallet_id}/balance-in/{currency}
  - Get wallet balance converted to specified currency (read-only)
```

### Celery Task for Rate Updates

Add a periodic task to update exchange rates:

```python
@celery_app.task
def update_exchange_rates():
    """Update exchange rates from external API."""
    # Fetch latest rates
    # Store in database with TTL
    # Use Redis for caching
```

### Configuration

Add to `.env.example`:

```bash
# Currency Conversion
CURRENCY_CONVERSION_ENABLED=True
CURRENCY_CONVERSION_PROVIDER=ecb  # Options: ecb, openexchangerates, forex-python
OPEN_EXCHANGE_RATES_API_KEY=your_api_key_here  # Only if using openexchangerates
CURRENCY_RATE_CACHE_TTL=3600  # Seconds (1 hour)
```

## Other Future Improvements

### 1. Transaction Fees
- Add fee calculation for transfers
- Configurable fee rates based on transaction type or amount
- Separate fee tracking in transactions

### 2. Multi-Factor Authentication (MFA)
- TOTP (Time-based One-Time Password) support
- SMS verification
- Email confirmation for sensitive operations

### 3. Transaction Notifications
- Email notifications for transactions
- Webhook support for external integrations
- Real-time WebSocket notifications

### 4. Overdraft Protection
- Configurable overdraft limits per wallet
- Interest calculation on negative balances
- Overdraft approval workflows

### 5. Advanced Analytics
- Transaction history analytics
- Spending patterns
- Budget tracking
- Export to CSV/PDF

### 6. API Rate Limiting
- Implement rate limiting per user/IP
- Prevent API abuse
- Use Redis for distributed rate limiting

### 7. Audit Logging
- Comprehensive audit trail for compliance
- Log all operations with user, timestamp, and changes
- Immutable audit log table

### 8. Batch Operations
- Bulk transaction creation
- Batch transfers
- CSV import/export

### 9. Transaction Categories
- Categorize transactions (shopping, bills, salary, etc.)
- Category-based analytics
- Budget limits per category

### 10. Improved Scheduled Transactions
- More flexible recurrence options (bi-weekly, quarterly, yearly)
- End date for recurring transactions
- Skip functionality for specific dates
- Use `python-dateutil` for accurate date calculations
