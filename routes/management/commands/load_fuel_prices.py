import csv
import os
from django.core.management.base import BaseCommand
from django.conf import settings
from routes.models import FuelStation
from routes.services import GeocodingService


class Command(BaseCommand):
    help = 'Load fuel prices from CSV file and geocode addresses'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--csv-file',
            type=str,
            default='fuel-prices-for-be-assessment.csv',
            help='Path to CSV file with fuel prices'
        )
        parser.add_argument(
            '--geocode',
            action='store_true',
            help='Geocode addresses to get lat/long (slower but required for route optimization)'
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of records to process (for testing)'
        )
    
    def handle(self, *args, **options):
        csv_file = options['csv_file']
        geocode = options['geocode']
        limit = options['limit']
        
        if not os.path.exists(csv_file):
            self.stdout.write(self.style.ERROR(f'CSV file not found: {csv_file}'))
            return
        
        geocoding_service = GeocodingService() if geocode else None
        
        self.stdout.write(f'Loading fuel prices from {csv_file}...')
        
        created_count = 0
        updated_count = 0
        error_count = 0
        
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for i, row in enumerate(reader):
                if limit and i >= limit:
                    break
                
                try:
                    opis_id = int(row['OPIS Truckstop ID'])
                    name = row['Truckstop Name'].strip()
                    address = row['Address'].strip()
                    city = row['City'].strip()
                    state = row['State'].strip()
                    rack_id = int(row['Rack ID'])
                    price = float(row['Retail Price'])
                    
                    # Get or create station
                    station, created = FuelStation.objects.get_or_create(
                        opis_id=opis_id,
                        defaults={
                            'name': name,
                            'address': address,
                            'city': city,
                            'state': state,
                            'rack_id': rack_id,
                            'price': price
                        }
                    )
                    
                    if not created:
                        # Update existing station
                        station.name = name
                        station.address = address
                        station.city = city
                        station.state = state
                        station.rack_id = rack_id
                        station.price = price
                    
                    # Geocode if requested
                    if geocode and not station.latitude:
                        full_address = f"{address}, {city}, {state}, USA"
                        coords = geocoding_service.geocode(full_address)
                        
                        if coords:
                            station.longitude = coords[0]
                            station.latitude = coords[1]
                            self.stdout.write(
                                f'  Geocoded: {name} - {coords[0]}, {coords[1]}'
                            )
                        else:
                            self.stdout.write(
                                self.style.WARNING(f'  Could not geocode: {full_address}')
                            )
                    
                    station.save()
                    
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                    
                    if (i + 1) % 100 == 0:
                        self.stdout.write(f'Processed {i + 1} records...')
                
                except Exception as e:
                    error_count += 1
                    self.stdout.write(
                        self.style.ERROR(f'Error processing row {i + 1}: {e}')
                    )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'\nCompleted! Created: {created_count}, Updated: {updated_count}, Errors: {error_count}'
            )
        )
        
        if geocode:
            self.stdout.write(
                self.style.WARNING(
                    '\nNote: Some addresses may not have been geocoded. '
                    'You may need to run this command again or use a geocoding service with higher limits.'
                )
            )

