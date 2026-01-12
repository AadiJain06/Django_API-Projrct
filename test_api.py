"""
Simple script to test the Route Optimizer API
Run: python test_api.py
"""
import requests
import json

API_URL = "http://localhost:8000/api/optimize-route/"

# Test data
test_data = {
    "start_location": "Chicago, IL",
    "finish_location": "Miami, FL"
}

print("Testing Route Optimizer API...")
print(f"Request: {json.dumps(test_data, indent=2)}\n")

try:
    response = requests.post(API_URL, json=test_data, timeout=30)
    
    print(f"Status Code: {response.status_code}\n")
    
    if response.status_code == 200:
        data = response.json()
        print("Response:")
        print(json.dumps(data, indent=2))
        
        print("\n" + "="*50)
        print("Summary:")
        print(f"Total Distance: {data.get('total_distance', 0)} miles")
        print(f"Total Fuel Cost: ${data.get('total_fuel_cost', 0):.2f}")
        print(f"Total Gallons: {data.get('total_gallons', 0):.2f}")
        print(f"Number of Fuel Stops: {len(data.get('fuel_stops', []))}")
    else:
        print(f"Error: {response.text}")
        
except requests.exceptions.ConnectionError:
    print("Error: Could not connect to the server.")
    print("Make sure the Django server is running: python manage.py runserver")
except Exception as e:
    print(f"Error: {e}")

