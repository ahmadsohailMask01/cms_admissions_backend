from django.core.management.base import BaseCommand
from microservices.application.models import Admission_Type

class Command(BaseCommand):
    help = 'Seed data for the admission_type table'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Admission_Type.objects.create(name='Regular')
        Admission_Type.objects.create(name='International')
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Admission Type Table seeded successfully!'))