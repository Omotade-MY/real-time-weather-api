**Overview**
- This document explains how to run the extractor/stager (`app.py`) that pulls current weather from OpenWeather, stages snapshots into MongoDB, and how to use Airbyte to load that data into DuckDB.
- Only files inside the inner `real-time-weather-api/` folder are considered here.

**What the system does**
- `app.py` periodically fetches weather data for predefined cities and inserts records into a MongoDB collection (`weather_db.weather_snapshot` by default).
- Airbyte is used to move data from that MongoDB collection into a DuckDB destination (Airbyte connection configs are in `airbbyte_connection/`).

**Prerequisites**
- Python 3.8+ installed.
- A running MongoDB instance reachable by the host running `app.py`.
- Airbyte already installed and running (you said you already set this up).
- An OpenWeather API key.

**Important files (inner folder)**
- `app.py` — extractor/stager script (fetches and inserts snapshots into MongoDB).
- `airbbyte_connection/source.yml` and `airbbyte_connection/destination.yml` — (your Airbyte connection configs).

**Environment variables**
app.py uses `python-dotenv` and `os.getenv`. Create a `.env` file in the same folder (inner `real-time-weather-api/`) containing at minimum:

- Either a full connection URI:
  - `MONGO_URI=mongodb://<user>:<pass>@<host>:<port>`

- Or the parts (app will read these and fall back to `MONGO_URI`):
  - `MONGO_USER=admin`
  - `MONGO_PASS=pass123`
  - `MONGO_HOST=127.0.0.1`
  - `MONGO_PORT=27017`

- Mongo DB target names (used by `get_mongo_collection()`):
  - `MONGO_DB=weather_db`
  - `MONGO_COLLECTION=weather_snapshot`

- OpenWeather API key:
  - `OPENWEATHER_API_KEY=your_openweather_api_key`

```
OPENWEATHER_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxx
MONGO_URI=mongodb://admin:pass123@127.0.0.1:27017
MONGO_DB=weather_db
MONGO_COLLECTION=weather_snapshot
```

**Install Python dependencies**
There is no `requirements.txt` inside the inner folder. Install the dependencies used by `app.py`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install requests python-dotenv schedule pymongo
```

(If you already use a global / other virtual environment, activate that instead.)

**Run the extractor (app.py)**
- From the inner `real-time-weather-api` folder run:

```powershell
# Activate venv if you created it:
.\.venv\Scripts\Activate.ps1
# Run the script (it schedules repeated fetches and runs continuously):
python .\app.py
```

- The script calls `create_mongo_collection()` at start-up to ensure the collection and the unique index exist. It then uses `schedule` to fetch every 2 minutes and insert snapshots.

**Notes about runtime behaviour**
- `app.py` uses a unique index on `("city", ASCENDING), ("updatedAt", DESCENDING)` and creates that index automatically. If you try to insert identical city+updatedAt documents, MongoDB will raise a duplicate key error.
- The script currently calls `collection.insert_one(record)` for each record. If you expect repeated identical `updatedAt` values or want idempotency, you can replace this with an upsert in the future.

**Airbyte: hooking up MongoDB -> DuckDB**
-
- Open the Airbyte UI and create (or update) a connection with:
  - Source: MongoDB
    - Point it to the same `MONGO_URI` (or host/port/user/pass) and the `MONGO_DB` used by `app.py`.
    - Configure the source to read the `MONGO_COLLECTION` (e.g., `weather_snapshot`).
  - Destination: DuckDB
    - Configure destination path (Airbyte will create or append to a DuckDB file; the repo contains `warehouse.duckdb` in the inner folder — you can point Airbyte there or use a new path).

- If your `airbbyte_connection` YAMLs already have correct values, import or reference them in Airbyte. Otherwise, create a new Source and Destination in the Airbyte UI using values from your `.env`.

- Create a sync in Airbyte from the MongoDB source to the DuckDB destination and run a sync. Airbyte will transfer documents from the specified collection into DuckDB.

**Troubleshooting**
- If `OPENWEATHER_API_KEY` is missing, `app.py` will raise `ValueError`.
- If Mongo connection fails, ensure:
  - MongoDB is running and network reachable.
  - Credentials in `.env` or `MONGO_URI` are correct.
- If inserts fail with duplicate key error, consider switching to upsert or adjust index.
- Check logs on Airbyte UI for sync problems; ensure Airbyte source config references the same DB and collection as the running `app.py`.

**Security & housekeeping**
- Keep `.env` and any keyfiles out of source control. Your repo-level `.gitignore` should include the `.env` and any local DB files (it does by default now).