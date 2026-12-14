from django.core.management.base import BaseCommand
from microservices.campaign.models import Campaign_Type

class Command(BaseCommand):
    help = 'Seed data for the campaign_type table'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Campaign_Type.objects.create(name='Fall')
        Campaign_Type.objects.create(name='Spring')
        Campaign_Type.objects.create(name='Summer')
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Campaign Type Table seeded successfully!'))