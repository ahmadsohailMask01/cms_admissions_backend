from django.core.management.base import BaseCommand
from microservices.degree.models import Specialization

class Command(BaseCommand):
    help = 'Seed data for the Specialization'

    def handle(self, *args, **options):
        # Your seeding logic here
        # Create instances of Degree_Level and save them to the database
        Specialization.objects.create(specialization='Science',degree_certificate_title_id='1')
        Specialization.objects.create(specialization='Humanities',degree_certificate_title_id='1')
        Specialization.objects.create(specialization='Dars-E-Nizami',degree_certificate_title_id='1')
        Specialization.objects.create(specialization='Daaf And Defective',degree_certificate_title_id='1')
        Specialization.objects.create(specialization='Diploma',degree_certificate_title_id='1')
        Specialization.objects.create(specialization='V/A',degree_certificate_title_id='2')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='3')
        Specialization.objects.create(specialization='Humanities',degree_certificate_title_id='4')
        Specialization.objects.create(specialization='Arts',degree_certificate_title_id='4')
        Specialization.objects.create(specialization='General Science',degree_certificate_title_id='4')
        Specialization.objects.create(specialization='Pre-Engineering',degree_certificate_title_id='5')
        Specialization.objects.create(specialization='Pre-Medical',degree_certificate_title_id='5')
        Specialization.objects.create(specialization='Eqv. Pre-Engineering',degree_certificate_title_id='6')
        Specialization.objects.create(specialization='Eqv. Pre-Medical',degree_certificate_title_id='6')
        Specialization.objects.create(specialization='Eqv. Computer Science',degree_certificate_title_id='6')
        Specialization.objects.create(specialization='Eqv. Humanities',degree_certificate_title_id='6')
        Specialization.objects.create(specialization='Genral Science',degree_certificate_title_id='6')
        Specialization.objects.create(specialization='Computer Science',degree_certificate_title_id='7')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='8')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='9')
        Specialization.objects.create(specialization='Architecture',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Auto Mobile & diesel',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Automotion',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Bio Medical',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Cast Metal & Foundry Technology',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Chemical',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Civil',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Computer',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Computer Information Technology',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Electical',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Electronics',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Food Processing & Presevation Technology',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Foundry & Pattern Marking',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Instrument',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Land & Mine Surveying',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Mechanic',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Mechanical Technology',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Metallurgy & Welding',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Petrochemical',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Printing & Graphic Arts',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Refrigeration & Air Conditioning',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Telecommunication',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='Textile Dying & Printing',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='D.com (02 years)',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='DBA (02 years)',degree_certificate_title_id='10')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='11')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='12')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='13')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='14')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='15')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='16')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='17')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='18')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='19')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='20')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='21')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='22')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='23')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='24')
        Specialization.objects.create(specialization='N/A',degree_certificate_title_id='25')
        
        
        
        
        # Add more instances as needed

        self.stdout.write(self.style.SUCCESS('Specialization Table seeded successfully!'))