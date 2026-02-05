# FX Rate Summary API 🍍

ancursor ✅

A FastAPI service that provides EUR→USD exchange rate summaries with day-by-day breakdown, percentage changes, and visual dashboard.

## Features

- **Two endpoints**: `/health` and `/summary`
- **Day-by-day breakdown** with percentage changes from prior day
- **Totals calculation**: start_rate, end_rate, total_pct_change, mean_rate
- **Visual dashboard** at `/` with ASCII chart and table
- **Fallback support**: Uses local file when Frankfurter API is unavailable
- **GREENATIVE shield**: Retry logic (3 attempts with exponential backoff) + LRU cache

## Installation

```bash
pip install -r requirements.txt
```

## Running the Server

```bash
python main.py
```

Or with uvicorn directly:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Server runs on **port 8000**.

## API Endpoints

### GET /health

Health check endpoint.

**Example:**
```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "fx-rate-api",
  "latest_eur_usd": 1.0892,
  "data_source": "api",
  "pineapple": "🍍"
}
```

### GET /summary

Get FX rate summary between two dates.

**Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| start | string | Yes | Start date (YYYY-MM-DD) |
| end | string | Yes | End date (YYYY-MM-DD) |
| breakdown | string | No | `day` (default) or `none` |

**Example - Day breakdown:**
```bash
curl "http://localhost:8000/summary?start=2025-07-01&end=2025-07-03&breakdown=day"
```

**Response:**
```json
{
  "from_currency": "EUR",
  "to_currency": "USD",
  "start_date": "2025-07-01",
  "end_date": "2025-07-03",
  "breakdown": [
    {"date": "2025-07-01", "rate": 1.0892, "pct_change": null},
    {"date": "2025-07-02", "rate": 1.0915, "pct_change": 0.2112},
    {"date": "2025-07-03", "rate": 1.0878, "pct_change": -0.339}
  ],
  "totals": {
    "start_rate": 1.0892,
    "end_rate": 1.0878,
    "total_pct_change": -0.1285,
    "mean_rate": 1.0895
  },
  "source": "api"
}
```

**Example - No breakdown (totals only):**
```bash
curl "http://localhost:8000/summary?start=2025-07-01&end=2025-07-03&breakdown=none"
```

**Response:**
```json
{
  "from_currency": "EUR",
  "to_currency": "USD",
  "start_date": "2025-07-01",
  "end_date": "2025-07-03",
  "breakdown": [],
  "totals": {
    "start_rate": 1.0892,
    "end_rate": 1.0878,
    "total_pct_change": -0.1285,
    "mean_rate": 1.0895
  },
  "source": "api"
}
```

### GET / (Dashboard)

Visual dashboard with ASCII chart and rate table.

**Example:**
```bash
open http://localhost:8000/?start=2025-07-01&end=2025-07-03
```

Shows:
- Interactive date picker
- Summary totals with color-coded changes
- ASCII bar chart showing rate patterns
- Day-by-day table with percentage changes

## Data Sources

1. **Primary**: [Frankfurter API](https://api.frankfurter.dev)
   - Range: `https://api.frankfurter.dev/{start}..{end}?from=EUR&to=USD`
   - Latest: `https://api.frankfurter.dev/latest?from=EUR&to=USD`

2. **Fallback**: `data/sample_fx.json` (when API is unavailable)

## GREENATIVE Protection Shield

- **Retry**: 3 attempts with exponential backoff (1s, 2s, 4s)
- **Cache**: LRU cache (100 entries) for repeated requests
- **Graceful fallback**: Local JSON file when network fails

## Division by Zero Protection

When the denominator is zero, percentage change returns `0.0` (be kind).

## Project Structure

```
.
├── main.py              # FastAPI application
├── requirements.txt     # Python dependencies
├── data/
│   └── sample_fx.json   # Fallback FX data
└── README.md            # This file
```

## Interactive API Docs

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

🍍 *Pineapple by the door*
