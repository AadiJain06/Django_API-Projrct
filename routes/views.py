from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import RouteRequestSerializer, RouteResponseSerializer
from .services import GeocodingService, FuelOptimizer


class RouteOptimizerView(APIView):
    """API endpoint to optimize route with fuel stops"""
    
    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        start_location = serializer.validated_data['start_location']
        finish_location = serializer.validated_data['finish_location']
        
        # Initialize services
        geocoding = GeocodingService()
        optimizer = FuelOptimizer()
        
        # Geocode start and end locations
        start_coord = geocoding.geocode(start_location)
        end_coord = geocoding.geocode(finish_location)
        
        if not start_coord:
            return Response(
                {'error': f'Could not geocode start location: {start_location}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not end_coord:
            return Response(
                {'error': f'Could not geocode finish location: {finish_location}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get route
        route_data = geocoding.get_route(start_coord, end_coord)
        
        if not route_data:
            return Response(
                {'error': 'Could not calculate route'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        route_geometry = route_data['geometry']
        total_distance = route_data['distance']
        
        # Find optimal fuel stops
        fuel_stops = optimizer.optimize_fuel_stops(
            route_geometry,
            total_distance,
            start_coord,
            end_coord
        )
        
        # Calculate total fuel cost
        total_fuel_cost, total_gallons = optimizer.calculate_total_fuel_cost(
            fuel_stops,
            total_distance
        )
        
        # Prepare response
        response_data = {
            'route_geometry': route_geometry,
            'total_distance': round(total_distance, 2),
            'total_fuel_cost': float(total_fuel_cost),
            'total_gallons': round(total_gallons, 2),
            'fuel_stops': [
                {
                    'station_name': stop['station_name'],
                    'address': stop['address'],
                    'city': stop['city'],
                    'state': stop['state'],
                    'price': float(stop['price']),
                    'latitude': float(stop['latitude']),
                    'longitude': float(stop['longitude']),
                    'distance_from_start': round(stop['distance_from_start'], 2),
                    'gallons_needed': round(stop['gallons_needed'], 2)
                }
                for stop in fuel_stops
            ],
            'start_location': list(start_coord),
            'finish_location': list(end_coord)
        }
        
        response_serializer = RouteResponseSerializer(data=response_data)
        if response_serializer.is_valid():
            return Response(response_serializer.validated_data, status=status.HTTP_200_OK)
        else:
            return Response(response_data, status=status.HTTP_200_OK)
