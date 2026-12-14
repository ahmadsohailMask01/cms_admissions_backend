from django.core.management.base import BaseCommand
from microservices.degree.models import Degree_Certificate_Title

class Command(BaseCommand):
    help = 'Seed data for the degree_certificate_title'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Degree_Certificate_Title.objects.create(degree_certificate_title='Matric',degree_level_id='1')
        Degree_Certificate_Title.objects.create(degree_certificate_title='O-level',degree_level_id='1')
        Degree_Certificate_Title.objects.create(degree_certificate_title='Diploma',degree_level_id='1')
        Degree_Certificate_Title.objects.create(degree_certificate_title='F.A.',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='F.sc.',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='A-Level',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='ICS',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='I.Com',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='GSC',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='DAE',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='Nursing',degree_level_id='2')
        Degree_Certificate_Title.objects.create(degree_certificate_title='14 Years(B.A./B.Sc.)',degree_level_id='3')
        Degree_Certificate_Title.objects.create(degree_certificate_title='16 Years(BBA/BS)',degree_level_id='3')
        Degree_Certificate_Title.objects.create(degree_certificate_title='17 Years(MBBS/BA-LLB)',degree_level_id='3')
        Degree_Certificate_Title.objects.create(degree_certificate_title='16 Years(M.A./M.sc./LLB)',degree_level_id='4')
        Degree_Certificate_Title.objects.create(degree_certificate_title='18 Years(Ms/M.Phil)',degree_level_id='4')
        Degree_Certificate_Title.objects.create(degree_certificate_title='Ph.D.',degree_level_id='5')
        Degree_Certificate_Title.objects.create(degree_certificate_title='ETEA',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='NTS',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='SAT',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='SAT2',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='GAT-General',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='GAT-Subject',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='MDCAT',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='LAT',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='UCAT',degree_level_id='6')
        Degree_Certificate_Title.objects.create(degree_certificate_title='MCAT(foregine)',degree_level_id='6')
        
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('degree certificate Table seeded successfully!'))