from django.core.management.base import BaseCommand
from microservices.application.models import Admission_Category

class Command(BaseCommand):
    help = 'Seed data for the admission_category table'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Admission_Category.objects.create(name='Sports')
        Admission_Category.objects.create(name='Disability')
        Admission_Category.objects.create(name='Scholarship')
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Admission Category Table seeded successfully!'))