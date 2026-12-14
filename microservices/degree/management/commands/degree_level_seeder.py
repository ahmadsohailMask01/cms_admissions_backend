from django.core.management.base import BaseCommand
from microservices.degree.models import Degree_Level

class Command(BaseCommand):
    help = 'Seed data for the degree_level table'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Degree_Level.objects.create(name='Associate')
        Degree_Level.objects.create(name='Bachelors')
        Degree_Level.objects.create(name='Diploma')
        Degree_Level.objects.create(name='MS/M.Phil')
        Degree_Level.objects.create(name='Masters')
        Degree_Level.objects.create(name='Other')
        Degree_Level.objects.create(name='PhD')
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Table seeded successfully!'))