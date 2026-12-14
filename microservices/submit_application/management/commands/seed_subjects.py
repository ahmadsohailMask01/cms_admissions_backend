from django.core.management.base import BaseCommand
from microservices.submit_application.models import Subject

class Command(BaseCommand):
    help = "Seed subjects into the database"

    def handle(self, *args, **kwargs):
        subjects = [
            "Others / Not in List", "Accounting", "Arabic", "Biology", "Chemistry", "Agronomy",
            "Entomology", "Finance", "Food Science & Technology", 
            "Forestry & Range Management", "Horticulture", "HRM",
            "Leadership & OB", "Marketing", "Plant Breeding & Genetics",
            "Plant Pathology", "Soil Science", "Supply Chain Management",
            "Civics", "Computer Science", "Economics", "Education",
            "English Literature", "Fine Arts", "Geography",
            "History of Islam", "Home Economics", "Islamic Studies",
            "Mathematics", "Persian", "Philosophy", "Physical Education",
            "Physics", "Psychology", "Punjabi", "Sociology",
            "Statistics", "Urdu Literature", "Zoology"
        ]

        # Directly create subjects
        for subject in subjects:
            Subject.objects.create(name=subject)
            self.stdout.write(self.style.SUCCESS(f"Created: {subject}"))

        self.stdout.write(self.style.SUCCESS("Subjects seeded successfully."))
