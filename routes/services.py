import requests
import math
from typing import List, Dict, Tuple, Optional
from decimal import Decimal
from django.conf import settings
from django.db import models
from .models import FuelStation


class GeocodingService:
    """Service to geocode addresses and get routes using free APIs"""
    
    ORS_BASE_URL = "https://api.openrouteservice.org"
    NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org"
    OSRM_BASE_URL = "http://router.project-osrm.org"  # Free routing service
    
    def __init__(self, api_key: Optional[str] = None):
        # OpenRouteService requires API key for most requests now
        # Nominatim is free and doesn't require an API key
        self.api_key = api_key or getattr(settings, 'ORS_API_KEY', None)
        self.headers = {}
        if self.api_key:
            self.headers['Authorization'] = f'Bearer {self.api_key}'
        # Nominatim requires a user agent
        self.nominatim_headers = {
            'User-Agent': 'RouteOptimizer/1.0'
        }
    
    def geocode_nominatim(self, address: str) -> Optional[Tuple[float, float]]:
        """Geocode using Nominatim (OpenStreetMap) - free, no API key required"""
        try:
            url = f"{self.NOMINATIM_BASE_URL}/search"
            params = {
                'q': f"{address}, USA",
                'format': 'json',
                'limit': 1,
                'addressdetails': 1
            }
            response = requests.get(url, params=params, headers=self.nominatim_headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if data and len(data) > 0:
                result = data[0]
                lon = float(result['lon'])
                lat = float(result['lat'])
                return (lon, lat)  # [lon, lat]
            return None
        except requests.exceptions.ConnectionError as e:
            error_msg = str(e)
            if 'getaddrinfo failed' in error_msg or 'Failed to resolve' in error_msg:
                print(f"Network/DNS error: Cannot resolve nominatim.openstreetmap.org")
                print(f"Please check your internet connection and DNS settings.")
            else:
                print(f"Nominatim connection error for {address}: {e}")
            return None
        except requests.exceptions.Timeout:
            print(f"Nominatim timeout for {address}. The service may be slow or unavailable.")
            return None
        except Exception as e:
            print(f"Nominatim geocoding error for {address}: {e}")
            return None
    
    def geocode_ors(self, address: str) -> Optional[Tuple[float, float]]:
        """Geocode using OpenRouteService (requires API key)"""
        if not self.api_key:
            return None
        try:
            url = f"{self.ORS_BASE_URL}/geocoding"
            params = {
                'text': address,
                'boundary.country': 'US',
                'size': 1
            }
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if data.get('features') and len(data['features']) > 0:
                coords = data['features'][0]['geometry']['coordinates']
                return tuple(coords)  # [lon, lat]
            return None
        except Exception as e:
            print(f"OpenRouteService geocoding error for {address}: {e}")
            return None
    
    def geocode(self, address: str) -> Optional[Tuple[float, float]]:
        """Geocode an address to coordinates [longitude, latitude]"""
        # Try Nominatim first (free, no API key needed)
        result = self.geocode_nominatim(address)
        if result:
            return result
        
        # Fallback to OpenRouteService if API key is available
        if self.api_key:
            result = self.geocode_ors(address)
            if result:
                return result
        
        return None
    
    def get_route_osrm(self, start: Tuple[float, float], end: Tuple[float, float]) -> Optional[Dict]:
        """Get route using OSRM (free, no API key required)"""
        try:
            url = f"{self.OSRM_BASE_URL}/route/v1/driving/{start[0]},{start[1]};{end[0]},{end[1]}"
            params = {
                'overview': 'full',
                'geometries': 'geojson',
                'steps': 'false'
            }
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if 'routes' in data and len(data['routes']) > 0:
                route = data['routes'][0]
                geometry = route['geometry']['coordinates']  # GeoJSON format: List of [lon, lat] pairs
                distance = route['distance'] / 1609.34  # Convert meters to miles
                return {
                    'geometry': geometry,
                    'distance': distance
                }
            return None
        except Exception as e:
            print(f"OSRM routing error: {e}")
            return None
    
    def get_route_ors(self, start: Tuple[float, float], end: Tuple[float, float]) -> Optional[Dict]:
        """Get route using OpenRouteService (requires API key)"""
        if not self.api_key:
            return None
        try:
            url = f"{self.ORS_BASE_URL}/v2/directions/driving-car"
            params = {
                'coordinates': f"{start[0]},{start[1]}|{end[0]},{end[1]}",
                'format': 'json',
                'geometry': 'true',
                'geometry_format': 'geojson',
                'instructions': 'false'
            }
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if 'routes' in data and len(data['routes']) > 0:
                route = data['routes'][0]
                if 'geometry' in route:
                    if isinstance(route['geometry'], dict) and 'coordinates' in route['geometry']:
                        geometry = route['geometry']['coordinates']
                    elif isinstance(route['geometry'], list):
                        geometry = route['geometry']
                    else:
                        return None
                else:
                    return None
                
                distance = route['summary']['distance'] / 1609.34
                return {
                    'geometry': geometry,
                    'distance': distance
                }
            return None
        except Exception as e:
            print(f"OpenRouteService routing error: {e}")
            return None
    
    def get_route(self, start: Tuple[float, float], end: Tuple[float, float]) -> Optional[Dict]:
        """Get route between two points - tries OSRM first (free), then OpenRouteService"""
        # Try OSRM first (free, no API key needed)
        result = self.get_route_osrm(start, end)
        if result:
            return result
        
        # Fallback to OpenRouteService if API key is available
        if self.api_key:
            result = self.get_route_ors(start, end)
            if result:
                return result
        
        return None


class FuelOptimizer:
    """Service to find optimal fuel stops along a route"""
    
    MAX_RANGE_MILES = 500
    MPG = 10
    
    def __init__(self):
        self.geocoding = GeocodingService()
    
    def haversine_distance(self, coord1: Tuple[float, float], coord2: Tuple[float, float]) -> float:
        """Calculate distance between two coordinates in miles"""
        R = 3959  # Earth radius in miles
        
        lat1, lon1 = math.radians(coord1[1]), math.radians(coord1[0])
        lat2, lon2 = math.radians(coord2[1]), math.radians(coord2[0])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c
    
    def find_stations_near_route(self, route_geometry: List[List[float]], 
                                 max_distance: float = 5.0) -> List[Dict]:
        """Find fuel stations within max_distance miles of any point on the route"""
        stations = []
        
        # Get all stations from database
        all_stations = FuelStation.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False
        ).values('id', 'name', 'address', 'city', 'state', 'price', 'latitude', 'longitude')
        
        # Check each station against route points
        for station in all_stations:
            station_coord = (float(station['longitude']), float(station['latitude']))
            
            # Find minimum distance to any route point
            min_dist = float('inf')
            for route_point in route_geometry:
                route_coord = (route_point[0], route_point[1])
                dist = self.haversine_distance(station_coord, route_coord)
                min_dist = min(min_dist, dist)
            
            if min_dist <= max_distance:
                stations.append({
                    'id': station['id'],
                    'name': station['name'],
                    'address': station['address'],
                    'city': station['city'],
                    'state': station['state'],
                    'price': float(station['price']),
                    'latitude': float(station['latitude']),
                    'longitude': float(station['longitude']),
                    'distance_to_route': min_dist
                })
        
        return stations
    
    def calculate_distance_along_route(self, route_geometry: List[List[float]], 
                                       point: Tuple[float, float]) -> float:
        """Calculate distance along route from start to nearest point on route"""
        total_distance = 0.0
        min_point_dist = float('inf')
        best_index = 0
        
        # Find closest point on route
        for i, route_point in enumerate(route_geometry):
            route_coord = (route_point[0], route_point[1])
            dist = self.haversine_distance(point, route_coord)
            if dist < min_point_dist:
                min_point_dist = dist
                best_index = i
        
        # Calculate distance from start to this point
        for i in range(best_index):
            coord1 = (route_geometry[i][0], route_geometry[i][1])
            coord2 = (route_geometry[i+1][0], route_geometry[i+1][1])
            total_distance += self.haversine_distance(coord1, coord2)
        
        return total_distance
    
    def optimize_fuel_stops(self, route_geometry: List[List[float]], 
                           total_distance: float,
                           start_coord: Tuple[float, float],
                           end_coord: Tuple[float, float]) -> List[Dict]:
        """Find optimal fuel stops along the route"""
        if total_distance <= self.MAX_RANGE_MILES:
            # No stops needed
            return []
        
        # Find stations near route
        nearby_stations = self.find_stations_near_route(route_geometry, max_distance=10.0)
        
        if not nearby_stations:
            return []
        
        # Calculate distance along route for each station
        for station in nearby_stations:
            station_coord = (station['longitude'], station['latitude'])
            station['distance_along_route'] = self.calculate_distance_along_route(
                route_geometry, station_coord
            )
        
        # Sort by distance along route
        nearby_stations.sort(key=lambda x: x['distance_along_route'])
        
        # Greedy algorithm: find optimal stops
        fuel_stops = []
        current_fuel_miles = self.MAX_RANGE_MILES  # Start with full tank
        current_position = 0.0
        
        while current_position + current_fuel_miles < total_distance:
            # Find best station in next 400 miles (leaving 100 mile buffer)
            search_end = min(current_position + 400, total_distance)
            
            candidates = [
                s for s in nearby_stations
                if current_position < s['distance_along_route'] <= search_end
            ]
            
            if not candidates:
                # No station found, use closest one ahead
                candidates = [
                    s for s in nearby_stations
                    if s['distance_along_route'] > current_position
                ]
                if not candidates:
                    break
            
            # Choose cheapest station among candidates
            best_station = min(candidates, key=lambda x: x['price'])
            
            # Calculate distance to this station
            distance_to_station = best_station['distance_along_route'] - current_position
            
            # Calculate how much fuel we'll have left when we arrive
            fuel_remaining_miles = current_fuel_miles - distance_to_station
            
            # Calculate distance to next stop or destination
            next_stop_distance = total_distance - best_station['distance_along_route']
            
            # Calculate gallons needed: enough to reach next stop + buffer, but not more than max range
            miles_needed = min(next_stop_distance + 100, self.MAX_RANGE_MILES) - fuel_remaining_miles
            gallons_needed = max(miles_needed, 0) / self.MPG
            
            # If we need fuel, add this stop
            if gallons_needed > 0:
                fuel_stops.append({
                    'station_name': best_station['name'],
                    'address': best_station['address'],
                    'city': best_station['city'],
                    'state': best_station['state'],
                    'price': Decimal(str(best_station['price'])),
                    'latitude': Decimal(str(best_station['latitude'])),
                    'longitude': Decimal(str(best_station['longitude'])),
                    'distance_from_start': best_station['distance_along_route'],
                    'gallons_needed': gallons_needed
                })
                
                # After filling up, we have max range
                current_fuel_miles = self.MAX_RANGE_MILES
            else:
                # We have enough fuel, just update position
                current_fuel_miles = fuel_remaining_miles
            
            current_position = best_station['distance_along_route']
        
        # Check if we need fuel at the end
        remaining_distance = total_distance - current_position
        if remaining_distance > current_fuel_miles:
            # Need one more stop
            candidates = [
                s for s in nearby_stations
                if current_position < s['distance_along_route'] <= total_distance
            ]
            if candidates:
                best_station = min(candidates, key=lambda x: x['price'])
                distance_to_station = best_station['distance_along_route'] - current_position
                fuel_remaining = current_fuel_miles - distance_to_station
                gallons_needed = max((remaining_distance - fuel_remaining) / self.MPG, 0)
                
                if gallons_needed > 0:
                    fuel_stops.append({
                        'station_name': best_station['name'],
                        'address': best_station['address'],
                        'city': best_station['city'],
                        'state': best_station['state'],
                        'price': Decimal(str(best_station['price'])),
                        'latitude': Decimal(str(best_station['latitude'])),
                        'longitude': Decimal(str(best_station['longitude'])),
                        'distance_from_start': best_station['distance_along_route'],
                        'gallons_needed': gallons_needed
                    })
        
        return fuel_stops
    
    def calculate_total_fuel_cost(self, fuel_stops: List[Dict], total_distance: float) -> Tuple[Decimal, float]:
        """Calculate total fuel cost and gallons"""
        total_cost = Decimal('0')
        total_gallons = total_distance / self.MPG
        
        # Calculate cost from fuel stops
        for stop in fuel_stops:
            cost = stop['price'] * Decimal(str(stop['gallons_needed']))
            total_cost += cost
        
        # If no stops needed (route is within range), calculate direct cost
        # Use average price from database
        if not fuel_stops:
            avg_price = FuelStation.objects.aggregate(
                avg_price=models.Avg('price')
            )['avg_price']
            if avg_price:
                total_cost = Decimal(str(avg_price)) * Decimal(str(total_gallons))
            else:
                # Fallback to $3.50/gallon if no data
                total_cost = Decimal('3.50') * Decimal(str(total_gallons))
        
        return total_cost, total_gallons

