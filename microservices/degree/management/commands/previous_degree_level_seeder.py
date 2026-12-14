from django.core.management.base import BaseCommand
from microservices.degree.models import Previous_Degree_Level

class Command(BaseCommand):
    help = 'Seed data for the degree_certificate_level'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Previous_Degree_Level.objects.create(name='Martic/SSC/O-Level')
        Previous_Degree_Level.objects.create(name='Intermediate/HSSC/A-Level')
        Previous_Degree_Level.objects.create(name='Bachelors')
        Previous_Degree_Level.objects.create(name='Masters')
        Previous_Degree_Level.objects.create(name='Post Graduate')
        Previous_Degree_Level.objects.create(name='Others/Entry Test')
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Previous Degree Level Table seeded successfully!'))