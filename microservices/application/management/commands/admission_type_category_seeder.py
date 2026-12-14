from django.core.management.base import BaseCommand
from microservices.application.models import Admission_Type_Category
from microservices.application.models import Admission_Type
from microservices.application.models import Admission_Category

class Command(BaseCommand):
    help = 'Seed data for the admission_type table'

    def handle(self, *args, **options):
        # Your seeding logic here
        admission_type = Admission_Type.objects.get(name='Regular')
        if(admission_type):
            admission_category = Admission_Category.objects.filter(name='Sports').first()
            Admission_Type_Category.objects.create(admission_category=admission_category, admission_type=admission_type)
            admission_category = Admission_Category.objects.filter(name='Disability').first()
            Admission_Type_Category.objects.create(admission_category=admission_category, admission_type=admission_type)
        else:
            self.stdout.write(self.style.ERROR('Seed Admission Type table first!'))
            admission_type = Admission_Type.objects.get(name='International')
        if(admission_type):
            admission_category = Admission_Category.objects.filter(name='Sports').first()
            Admission_Type_Category.objects.create(admission_category=admission_category, admission_type=admission_type)
            admission_category = Admission_Category.objects.filter(name='Disability').first()
            Admission_Type_Category.objects.create(admission_category=admission_category, admission_type=admission_type)
            admission_category = Admission_Category.objects.filter(name='Scholarship').first()
            Admission_Type_Category.objects.create(admission_category=admission_category, admission_type=admission_type)
        else:
            self.stdout.write(self.style.ERROR('Seed Admission Type table first!'))
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Admission Type Category Table seeded successfully!'))