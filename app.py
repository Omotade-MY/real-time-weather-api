import os
import requests
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
import schedule
import time
from pymongo import MongoClient, ASCENDING, DESCENDING

# Load credentials from environment variables
load_dotenv(find_dotenv())
MONGO_USER = os.getenv("MONGO_USER", "admin")
MONGO_PASS = os.getenv("MONGO_PASS", "pass123")
MONGO_HOST = os.getenv("MONGO_HOST", "127.0.0.1")
MONGO_PORT = int(os.getenv("MONGO_PORT", 27017))
# MONGO_URI = f"mongodb://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}:{MONGO_PORT}"
MONGO_URI = os.getenv("MONGO_URI", f"mongodb://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}:{MONGO_PORT}")


# MongoDB connection setup

def create_mongo_collection(client=None):
    """
    Connects to MongoDB and creates the weather_snapshot collection
    with a unique index on city + updatedAt if it doesn't already exist.
    """
    # Connect to MongoDB
    if client is None:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI)
    db = client["weather_db"]

    # Create collection if it doesn't exist
    if "weather_snapshot" not in db.list_collection_names():
        collection = db.create_collection("weather_snapshot")
        print("✔️ Created weather_snapshot collection")
        
    else:
        collection = db["weather_snapshot"]
        print("✔️ Collection already exists")
        
    # Create unique index on city + updatedAt
    collection.create_index([("city", ASCENDING), ("updatedAt", DESCENDING)], unique=True)
    print("✔️ Created index on city and updatedAt")
    return True


def get_mongo_collection():
    db_name = os.getenv("MONGO_DB")
    collection_name = os.getenv("MONGO_COLLECTION")

    if not db_name or not collection_name:
        raise ValueError("Missing MongoDB environment variables")

    client = MongoClient(MONGO_URI)
    db = client[db_name]
    collection = db[collection_name]

    return collection

def get_or_create_mongo_collection():
    db_name = os.getenv("MONGO_DB")
    collection_name = os.getenv("MONGO_COLLECTION")

    if not db_name or not collection_name:
        raise ValueError("Missing MongoDB environment variables")

    client = MongoClient(MONGO_URI)
    create_mongo_collection(client)
    db = client[db_name]
    collection = db[collection_name]

    return collection



CITIES = {
    "Lagos":       {"lat": 6.5244,  "lon": 3.3792},
    "Accra":       {"lat": 5.6037,  "lon": -0.1870},
    "Johannesburg": {"lat": -26.2041, "lon": 28.0473},
}


def fetch_current_weather_for_all():
    """
    Fetch weather for Lagos, Accra, and Johannesburg.
    Returns a dict: { city_name: raw_api_response }
    """

    load_dotenv(find_dotenv())
    api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        raise ValueError("Missing environment variable: OPENWEATHER_API_KEY")

    results = {}

    for city, coords in CITIES.items():
        lat = coords["lat"]
        lon = coords["lon"]

        url = (
            "https://api.openweathermap.org/data/2.5/weather"
            f"?lat={lat}&lon={lon}&appid={api_key}"
        )

        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            results[city] = response.json()

        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Failed to fetch weather for {city}: {e}")

    return results



def transform_weather_payload(raw):
    """
    Flatten and clean OpenWeather API response for MongoDB.
    """

    return {
        "city": raw.get("name"),
        "country": raw.get("sys", {}).get("country"),
        "coordinates": {
            "lat": raw.get("coord", {}).get("lat"),
            "lon": raw.get("coord", {}).get("lon"),
        },

        "weather_main": raw.get("weather", [{}])[0].get("main"),
        "weather_description": raw.get("weather", [{}])[0].get("description"),

        "temperature": raw.get("main", {}).get("temp"),
        "feels_like": raw.get("main", {}).get("feels_like"),
        "pressure": raw.get("main", {}).get("pressure"),
        "humidity": raw.get("main", {}).get("humidity"),
        "sea_level": raw.get("main", {}).get("sea_level"),
        "ground_level": raw.get("main", {}).get("grnd_level"),

        "wind_speed": raw.get("wind", {}).get("speed"),
        "wind_deg": raw.get("wind", {}).get("deg"),

        "visibility": raw.get("visibility"),
        "cloudiness": raw.get("clouds", {}).get("all"),

        "sunrise": raw.get("sys", {}).get("sunrise"),
        "sunset": raw.get("sys", {}).get("sunset"),

        "updatedAt": raw.get("dt"),
        "ingested_at": datetime.utcnow().isoformat(),
    }


def store_weather_snapshot(record):
    collection = get_mongo_collection()
    collection.insert_one(record)
    print(f"✔️ Weather snapshot stored in MongoDB for {record['city']}")


def ingest_weather():
    # Fetch weather for all cities
    raw_data = fetch_current_weather_for_all()
    
    for city, raw in raw_data.items():
        record = transform_weather_payload(raw)
        store_weather_snapshot(record)
        print("Stored:", record["updatedAt"], "for", city)



def job():
    ingest_weather()

create_mongo_collection()  # Ensure collection exists on start-up
# Schedule to run every 2 minutes
schedule.every(2).minutes.do(job)

print("Scheduler started. Fetching weather every 2 minutes...")

while True:
    schedule.run_pending()
    time.sleep(1)
