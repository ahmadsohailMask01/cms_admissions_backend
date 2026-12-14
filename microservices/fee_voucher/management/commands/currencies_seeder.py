from django.core.management.base import BaseCommand
from microservices.fee_voucher.models import Currencies

class Command(BaseCommand):
    help = 'Seed data for the admission_category table'

    def handle(self, *args, **options):
        # Your seeding logic here
        currencies_data = [
            {'name': 'Pakistan Rupee', 'code': 'PKR', 'symbol': 'Rs.'},
            {'name': 'US Dollar', 'code': 'USD', 'symbol': '$'},
            {'name': 'Pound Sterling', 'code': 'GBP', 'symbol': '£'},
        ]

        for currency in currencies_data:
            Currencies.objects.create(name=currency['name'], code=currency['code'], symbol=currency['symbol'])
        
        self.stdout.write(self.style.SUCCESS('Currencies Table seeded successfully!'))
