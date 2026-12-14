from django.core.management.base import BaseCommand
from microservices.application.models import Admission_SubCategory
from microservices.application.models import Admission_Category
class Command(BaseCommand):
    help = 'Seed data for the admission_category table'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        admission_category = Admission_Category.objects.filter(name='Sports').first()
        if(admission_category):
            Admission_SubCategory.objects.create(name='Archery',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Athletics',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Badminton',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Basketball',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Boxing',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Cricket',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Football',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Gymnastics',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Hockey',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Judo',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Kabaddi',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Karate',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Lawn Tennis',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Net Ball',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Rock Climbing',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Rowing',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Rugby',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Skiing',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Swimming',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Table Tennis',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Taekwondo',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Volleyball',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Weight Lifting',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Wrestling',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Yoga',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Others',admission_category=admission_category)   
        else:
            self.stdout.write(self.style.SUCCESS('Please seed Admission Type Table first!'))  
        admission_category = Admission_Category.objects.filter(name='Disability').first()
        if(admission_category):
            Admission_SubCategory.objects.create(name='Need Personal Care',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Have Mental Health Difficulties',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Blind / Visual Impairment',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Deaf / Hearing Impairment',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Wheelchair User / Mobility Difficulties',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Other Physical Disabilities',admission_category=admission_category)
        else:
            self.stdout.write(self.style.SUCCESS('Please seed Admission Type Table first!'))   
        admission_category = Admission_Category.objects.filter(name='Scholarship').first()
        if(admission_category):
            Admission_SubCategory.objects.create(name='Hec Scholarships',admission_category=admission_category)
            Admission_SubCategory.objects.create(name='Other',admission_category=admission_category)
        else:
            self.stdout.write(self.style.SUCCESS('Please seed Admission Type Table first!'))   
            
        self.stdout.write(self.style.SUCCESS('Admission Category Table seeded successfully!'))