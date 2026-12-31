# Climate and Air Quality Germany

A PostgreSQL and Streamlit capstone for 16 German state capitals. The pipeline
collects 2015-2025 daily weather and available hourly air quality, derives
daily air-quality metrics in SQL, runs data-quality checks, and visualizes the
results.

## Features

- Raw Open-Meteo JSON files for reproducible rebuilds
- Planned, paced API requests with HTTP 429 backoff
- Star-schema dimensions and fact tables
- Idempotent upserts for daily weather and hourly air quality
- SQL-built daily air-quality mart
- 16 documented analysis queries
- 12 data-quality rules
- Cached Streamlit dashboard with no API calls
- Plain-Python orchestration with two-worker parallelism and retries

## Start the database

```powers
docker compose up -d
copy .env.example .env
python -m pip install -r requirements.txt
python -m src.pipeline --mode full
```

Docker is not available on every machine. PostgreSQL 16 can be used locally if
the `DATABASE_URL` in `.env` points to it.

## Commands

```powers
# API extraction plus database load
python -m src.pipeline --mode full

# Only revised and new values from the latest 10 days
python -m src.pipeline --mode incremental

# Rebuild facts from data/raw without any API request
python -m src.pipeline --mode full --raw-only

# Dashboard
python -m streamlit run app/streamlit_app.py

# Tests
pytest -q
```

## Request plan

The full plan contains 176 weather requests (16 cities x 11 years) and 64 air
quality requests (16 cities for Aug-Dec 2022 and full 2023-2025). It prints
before network calls. Incremental mode contains 32 requests: one weather and
one air period for each city. Extraction waits one second after every response
and retries HTTP 429 responses with increasing backoff.

## Raw-layer rebuild

Every successful API response is saved below `data/raw/openmeteo`. The
`--raw-only` command parses those JSON files and rebuilds database facts. It
does not call Open-Meteo.

## Project structure

```text
src/extract/      API extraction and request planning
src/transform/    JSON flattening and units cleaning
src/load/         PostgreSQL schema and upserts
src/quality/      12-rule data-quality framework
sql/              Schema, indexes, and 16 analysis queries
app/              SQL-only Streamlit application
tests/            Parser and calculation tests
docs/             ER diagram, data dictionary, report
```

Source: Open-Meteo.com
