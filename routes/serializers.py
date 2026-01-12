from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start_location = serializers.CharField(help_text="Starting location (address or city, state)")
    finish_location = serializers.CharField(help_text="Destination location (address or city, state)")


class FuelStopSerializer(serializers.Serializer):
    station_name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    price = serializers.DecimalField(max_digits=6, decimal_places=3)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    distance_from_start = serializers.FloatField(help_text="Distance in miles from start")
    gallons_needed = serializers.FloatField(help_text="Gallons to fill up")


class RouteResponseSerializer(serializers.Serializer):
    route_geometry = serializers.ListField(
        child=serializers.ListField(child=serializers.FloatField()),
        help_text="Route coordinates as [longitude, latitude] pairs"
    )
    total_distance = serializers.FloatField(help_text="Total distance in miles")
    total_fuel_cost = serializers.DecimalField(max_digits=10, decimal_places=2, help_text="Total fuel cost in USD")
    total_gallons = serializers.FloatField(help_text="Total gallons needed")
    fuel_stops = FuelStopSerializer(many=True)
    start_location = serializers.ListField(child=serializers.FloatField(), help_text="[longitude, latitude]")
    finish_location = serializers.ListField(child=serializers.FloatField(), help_text="[longitude, latitude]")

