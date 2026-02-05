"""
FX Rate Summary API - EUR to USD Exchange Rate Service
🍍 Pineapple by the door
"""

import json
import statistics
from datetime import datetime
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_exponential

app = FastAPI(
    title="FX Rate Summary API",
    description="EUR→USD exchange rate service with day-by-day breakdown 🍍",
    version="1.0.0",
)

FRANKFURTER_BASE_URL = "https://api.frankfurter.dev"
FALLBACK_FILE = Path("data/sample_fx.json")


class Breakdown(str, Enum):
    day = "day"
    none = "none"


class DayRate(BaseModel):
    date: str
    rate: float
    pct_change: Optional[float] = None


class Totals(BaseModel):
    start_rate: float
    end_rate: float
    total_pct_change: float
    mean_rate: float


class SummaryResponse(BaseModel):
    from_currency: str
    to_currency: str
    start_date: str
    end_date: str
    breakdown: list[DayRate]
    totals: Totals
    source: str


def safe_pct_change(current: float, previous: float) -> float:
    if previous == 0:
        return 0.0
    return round(((current - previous) / previous) * 100, 4)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=4))
def fetch_with_retry(url: str) -> dict:
    with httpx.Client(timeout=10.0) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.json()


@lru_cache(maxsize=100)
def cached_fetch(url: str) -> str:
    return json.dumps(fetch_with_retry(url))


def fetch_fx_rates(start_date: str, end_date: str) -> tuple[dict, str]:
    url = f"{FRANKFURTER_BASE_URL}/{start_date}..{end_date}?from=EUR&to=USD"

    try:
        data = json.loads(cached_fetch(url))
        return data, "api"
    except Exception:
        if FALLBACK_FILE.exists():
            with open(FALLBACK_FILE) as f:
                return json.load(f), "fallback"
        raise HTTPException(
            status_code=503, detail="FX API unavailable and no fallback data found"
        )


def fetch_latest_rate() -> tuple[float, str]:
    url = f"{FRANKFURTER_BASE_URL}/latest?from=EUR&to=USD"

    try:
        data = json.loads(cached_fetch(url))
        return data["rates"]["USD"], "api"
    except Exception:
        if FALLBACK_FILE.exists():
            with open(FALLBACK_FILE) as f:
                data = json.load(f)
                rates = data.get("rates", {})
                if rates:
                    last_date = sorted(rates.keys())[-1]
                    return rates[last_date]["USD"], "fallback"
        raise HTTPException(
            status_code=503, detail="FX API unavailable and no fallback data found"
        )


@app.get("/health")
def health_check():
    latest_rate, source = fetch_latest_rate()
    return {
        "status": "healthy",
        "service": "fx-rate-api",
        "latest_eur_usd": latest_rate,
        "data_source": source,
        "pineapple": "🍍",
    }


@app.get("/summary", response_model=SummaryResponse)
def get_summary(
    start: str = Query(
        ..., description="Start date (YYYY-MM-DD)", example="2025-07-01"
    ),
    end: str = Query(..., description="End date (YYYY-MM-DD)", example="2025-07-03"),
    breakdown: Breakdown = Query(
        Breakdown.day, description="Breakdown level: 'day' or 'none'"
    ),
):
    try:
        start_dt = datetime.strptime(start, "%Y-%m-%d")
        end_dt = datetime.strptime(end, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Invalid date format. Use YYYY-MM-DD"
        )

    if start_dt > end_dt:
        raise HTTPException(
            status_code=400, detail="Start date must be before end date"
        )

    data, source = fetch_fx_rates(start, end)
    rates_dict = data.get("rates", {})

    if not rates_dict:
        raise HTTPException(
            status_code=404, detail="No rate data found for the given period"
        )

    sorted_dates = sorted(rates_dict.keys())
    day_rates = []
    previous_rate = None

    for date in sorted_dates:
        rate = rates_dict[date]["USD"]
        pct_change = None

        if previous_rate is not None:
            pct_change = safe_pct_change(rate, previous_rate)

        day_rates.append(DayRate(date=date, rate=rate, pct_change=pct_change))
        previous_rate = rate

    all_rates = [rates_dict[d]["USD"] for d in sorted_dates]
    start_rate = all_rates[0]
    end_rate = all_rates[-1]
    total_pct_change = safe_pct_change(end_rate, start_rate)
    mean_rate = round(statistics.mean(all_rates), 4) if all_rates else 0.0

    totals = Totals(
        start_rate=start_rate,
        end_rate=end_rate,
        total_pct_change=total_pct_change,
        mean_rate=mean_rate,
    )

    response_breakdown = day_rates if breakdown == Breakdown.day else []

    return SummaryResponse(
        from_currency="EUR",
        to_currency="USD",
        start_date=start,
        end_date=end,
        breakdown=response_breakdown,
        totals=totals,
        source=source,
    )


@app.get("/", response_class=HTMLResponse)
def dashboard(
    start: str = Query("2025-07-01", description="Start date"),
    end: str = Query("2025-07-03", description="End date"),
):
    try:
        data, source = fetch_fx_rates(start, end)
        rates_dict = data.get("rates", {})
        sorted_dates = sorted(rates_dict.keys())

        # Build table rows
        table_rows = []
        previous_rate = None
        all_rates = []

        for date in sorted_dates:
            rate = rates_dict[date]["USD"]
            all_rates.append(rate)
            pct_change = "-"
            change_class = ""

            if previous_rate is not None:
                pct = safe_pct_change(rate, previous_rate)
                if pct > 0:
                    pct_change = f"+{pct}%"
                    change_class = "positive"
                elif pct < 0:
                    pct_change = f"{pct}%"
                    change_class = "negative"
                else:
                    pct_change = "0%"

            table_rows.append(
                f"""
                <tr>
                    <td>{date}</td>
                    <td>{rate:.4f}</td>
                    <td class="{change_class}">{pct_change}</td>
                </tr>
            """
            )
            previous_rate = rate

        # Calculate totals
        start_rate = all_rates[0] if all_rates else 0
        end_rate = all_rates[-1] if all_rates else 0
        total_change = safe_pct_change(end_rate, start_rate)
        mean_rate = statistics.mean(all_rates) if all_rates else 0

        # Build ASCII chart
        if all_rates:
            min_rate = min(all_rates)
            max_rate = max(all_rates)
            range_rate = max_rate - min_rate if max_rate != min_rate else 1
            chart_height = 10
            chart_lines = []

            for i in range(chart_height, -1, -1):
                threshold = min_rate + (range_rate * i / chart_height)
                line = f"{threshold:.4f} |"
                for rate in all_rates:
                    if rate >= threshold:
                        line += " █ "
                    else:
                        line += "   "
                chart_lines.append(line)

            chart_lines.append("         +" + "---" * len(all_rates))
            date_labels = "          " + " ".join([d[-2:] for d in sorted_dates])
            chart_lines.append(date_labels)
            ascii_chart = "\n".join(chart_lines)
        else:
            ascii_chart = "No data to display"

        total_class = (
            "positive" if total_change > 0 else "negative" if total_change < 0 else ""
        )

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>FX Rate Dashboard - EUR→USD 🍍</title>
            <style>
                body {{
                    font-family: 'Courier New', monospace;
                    max-width: 900px;
                    margin: 50px auto;
                    padding: 20px;
                    background: #1a1a2e;
                    color: #eee;
                }}
                h1 {{ color: #00d4ff; }}
                h2 {{ color: #00ff88; margin-top: 30px; }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin: 20px 0;
                }}
                th, td {{
                    padding: 12px;
                    text-align: left;
                    border-bottom: 1px solid #333;
                }}
                th {{ background: #16213e; color: #00d4ff; }}
                tr:hover {{ background: #16213e; }}
                .positive {{ color: #00ff88; }}
                .negative {{ color: #ff6b6b; }}
                .totals {{
                    background: #16213e;
                    padding: 20px;
                    border-radius: 8px;
                    margin: 20px 0;
                }}
                .totals span {{ margin-right: 30px; }}
                pre {{
                    background: #0f0f23;
                    padding: 20px;
                    border-radius: 8px;
                    overflow-x: auto;
                    color: #00ff88;
                }}
                form {{
                    background: #16213e;
                    padding: 20px;
                    border-radius: 8px;
                    margin-bottom: 30px;
                }}
                input, button {{
                    padding: 10px;
                    margin: 5px;
                    border: none;
                    border-radius: 4px;
                }}
                input {{ background: #0f0f23; color: #eee; }}
                button {{
                    background: #00d4ff;
                    color: #1a1a2e;
                    cursor: pointer;
                    font-weight: bold;
                }}
                button:hover {{ background: #00ff88; }}
                .source {{ color: #888; font-size: 0.9em; }}
                .pineapple {{ font-size: 2em; }}
            </style>
        </head>
        <body>
            <h1><span class="pineapple">🍍</span> FX Rate Dashboard</h1>
            <p>EUR → USD Exchange Rates</p>

            <form method="get" action="/">
                <label>Start: <input type="date" name="start" value="{start}"></label>
                <label>End: <input type="date" name="end" value="{end}"></label>
                <button type="submit">Update</button>
            </form>

            <div class="totals">
                <h3>Summary</h3>
                <span>Start Rate: <strong>{start_rate:.4f}</strong></span>
                <span>End Rate: <strong>{end_rate:.4f}</strong></span>
                <span>Total Change: <strong class="{total_class}">{'+' if total_change > 0 else ''}{total_change}%</strong></span>
                <span>Mean Rate: <strong>{mean_rate:.4f}</strong></span>
            </div>

            <h2>📊 Rate Pattern</h2>
            <pre>{ascii_chart}</pre>

            <h2>📅 Day-by-Day Breakdown</h2>
            <table>
                <tr>
                    <th>Date</th>
                    <th>Rate (EUR→USD)</th>
                    <th>% Change</th>
                </tr>
                {''.join(table_rows)}
            </table>

            <p class="source">Data source: {source} | <a href="/health" style="color:#00d4ff;">/health</a> | <a href="/summary?start={start}&end={end}&breakdown=day" style="color:#00d4ff;">/summary</a></p>
        </body>
        </html>
        """
        return html

    except HTTPException:
        raise
    except Exception as e:
        return f"""
        <!DOCTYPE html>
        <html>
        <body style="font-family: monospace; padding: 50px; background: #1a1a2e; color: #ff6b6b;">
            <h1>🍍 Error</h1>
            <p>Could not fetch FX data: {str(e)}</p>
            <p><a href="/" style="color:#00d4ff;">Try again</a></p>
        </body>
        </html>
        """


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
