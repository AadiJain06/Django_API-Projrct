# Route Optimizer API

A Django REST API that optimizes routes with cost-effective fuel stops for long-distance travel within the USA.

## Features

- Calculates optimal route between two locations in the USA
- Finds cost-effective fuel stops along the route
- Considers vehicle range (500 miles) and fuel efficiency (10 MPG)
- Returns route geometry for map visualization
- Calculates total fuel cost

## Requirements

- Python 3.8+
- Django 6.0+
- Django REST Framework
- Free geocoding and routing APIs (no API key required)

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run migrations:
```bash
python manage.py migrate
```

3. Load fuel prices data:
```bash
python manage.py load_fuel_prices --csv-file fuel-prices-for-be-assessment.csv --geocode
```

Note: The `--geocode` flag will geocode all addresses, which may take a while. For testing, you can use `--limit 100` to process only the first 100 records.

## API Usage

### Endpoint

`POST /api/optimize-route/`

### Request Body

```json
{
    "start_location": "New York, NY",
    "finish_location": "Los Angeles, CA"
}
```

### Response

```json
{
    "route_geometry": [[lon1, lat1], [lon2, lat2], ...],
    "total_distance": 2789.45,
    "total_fuel_cost": 976.31,
    "total_gallons": 278.95,
    "fuel_stops": [
        {
            "station_name": "PILOT TRAVEL CENTER #1243",
            "address": "I-8, EXIT 119 & SR-85",
            "city": "Gila Bend",
            "state": "AZ",
            "price": 3.899,
            "latitude": 32.9478,
            "longitude": -112.7167,
            "distance_from_start": 450.2,
            "gallons_needed": 50.0
        }
    ],
    "start_location": [-74.0060, 40.7128],
    "finish_location": [-118.2437, 34.0522]
}
```

## Testing with Postman

1. Start the Django development server:
```bash
python manage.py runserver
```

2. In Postman:
   - Method: POST
   - URL: `http://localhost:8000/api/optimize-route/`
   - Headers: `Content-Type: application/json`
   - Body (raw JSON):
   ```json
   {
       "start_location": "Chicago, IL",
       "finish_location": "Miami, FL"
   }
   ```

## Configuration

### OpenRouteService API Key (Optional)

The API works without an API key for limited requests. For production use, get a free API key from https://openrouteservice.org and set it in your environment:

```bash
export ORS_API_KEY=your_api_key_here
```

Or create a `.env` file:
```
ORS_API_KEY=your_api_key_here
```

## Project Structure

```
route_optimizer/
├── routes/
│   ├── models.py          # FuelStation model
│   ├── views.py           # API view
│   ├── serializers.py     # Request/response serializers
│   ├── services.py        # Route optimization logic
│   ├── urls.py            # URL routing
│   └── management/
│       └── commands/
│           └── load_fuel_prices.py  # Data loading command
├── route_optimizer/
│   ├── settings.py
│   └── urls.py
└── requirements.txt
```

## Algorithm

The fuel optimization algorithm:
1. Calculates the route between start and finish locations
2. Finds all fuel stations within 10 miles of the route
3. Uses a greedy algorithm to select cost-effective fuel stops:
   - Considers vehicle range (500 miles)
   - Selects cheapest stations within reachable distance
   - Ensures vehicle never runs out of fuel

## Notes

- The API makes minimal calls to the routing service (typically 1-2 calls per request: one for geocoding start, one for geocoding end, one for route)
- Geocoding fuel stations is done during data loading to improve performance
- Route geometry is returned in GeoJSON format for easy map visualization
- The algorithm uses a greedy approach to find cost-effective fuel stops within the vehicle's 500-mile range

## Performance Optimization

- Fuel station coordinates are pre-geocoded and stored in the database
- Route calculation is done in a single API call
- Station lookup is optimized with database indexes on state and price

## Limitations

- OpenRouteService free tier has rate limits (get an API key for production use)
- Geocoding all 8000+ fuel stations may take time (consider running in batches)
- The algorithm assumes direct route access to fuel stations (within 10 miles of route)

## Testing

You can test the API using curl:

```bash
curl -X POST http://localhost:8000/api/optimize-route/ \
  -H "Content-Type: application/json" \
  -d '{"start_location": "Chicago, IL", "finish_location": "Miami, FL"}'
```

Or using Python requests:

```python
import requests

response = requests.post(
    'http://localhost:8000/api/optimize-route/',
    json={
        'start_location': 'Chicago, IL',
        'finish_location': 'Miami, FL'
    }
)
print(response.json())
```

