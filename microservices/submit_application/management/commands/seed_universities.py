from django.core.management.base import BaseCommand
from microservices.submit_application.models import University

class Command(BaseCommand):
    help = "Seed universities and boards of Pakistan into the database"

    def handle(self, *args, **kwargs):
        # List of universities
        universities = [
            "Abasyn University, Peshawar", "Abdul Wali Khan University, Mardan", 
            "Aga Khan University, Karachi", "Air University, Islamabad", 
            "Al-Hamd Islamic University, Quetta", "Al-Khair University, AJ&K", 
            "Ali Institute of Education", "Allama Iqbal Open University, Islamabad (AIOU)", 
            "Bacha Khan University, Charsadda", "Bahauddin Zakariya University, Multan", 
            "Bahria University, Islamabad", "Balochistan University of Engineering & Technology, Khuzdar", 
            "Balochistan University of Information Technology & Management Sciences, Quetta", 
            "Baqai Medical University, Karachi", "Beaconhouse National University, Lahore", 
            "Benazir Bhutto Shaheed University Lyari, Karachi", "CECOS University of Information Technology and Emerging Sciences, Peshawar", 
            "City University of Science and Information Technology, Peshawar", "Commecs Institute of Business & Emerging Sciences, Karachi", 
            "COMSATS Institute of Information Technology, Islamabad", "Dadabhoy Institute of Higher Education, Karachi", 
            "Dawood University of Engineering & Technology, Karachi", "DHA Suffa University, Karachi", 
            "DOW University of Health Sciences, Karachi", "Fatima Jinnah Women University, Rawalpindi", 
            "Federal Urdu University of Arts, Sciences & Technology, Islamabad", "Forman Christian College, Lahore (university status)", 
            "Foundation University, Islamabad", "Frontier Women University, Peshawar", "Gambat Institute of Medical Sciences, Khairpur", 
            "Gandhara University, Peshawar", "Ghazi University, Dera Ghazi Khan", "Ghulam Ishaq Khan Institute of Engineering Sciences & Technology, Topi", 
            "Global Institute, Lahore", "Gomal University, D.I. Khan", "Government College for Women University, Faisalabad", 
            "Government College for Women University, Sialkot", "Government College University, Faisalabad", 
            "Government College University, Lahore", "Government Sadiq College Women University, Bahawalpur", 
            "Govt.Emerson College, University, Multan", "Greenwich University, Karachi", "Habib University, Karachi", 
            "Hajvery University, Lahore", "Hamdard University, Karachi", "Hazara University, Dodhial, Mansehra", "HITEC University, Taxila", 
            "Imperial College of Business Studies, Lahore", "Indus University, Karachi", "Indus Valley School of Art and Architecture, Karachi", 
            "Information Technology University of the Punjab, Lahore", "Institute of Business Administration, Karachi", 
            "Institute of Business and Technology, Karachi", "Institute of Business Management, Karachi", 
            "Institute of Management Science, Peshawar (IMS)", "Institute of Management Sciences, Lahore", 
            "Institute of Southern Punjab, Multan", "Institute of Space Technology, Islamabad (IST)", 
            "International Islamic University, Islamabad", "Iqra National University, Peshawar", "Iqra University, Karachi", 
            "Islamia College University, Peshawar", "Islamia University, Bahawalpur", "Isra University, Hyderabad", 
            "Jinnah Sindh Medical University", "Jinnah University for Women, Karachi", "Karachi Institute of Economics & Technology, Karachi", 
            "Karachi School for Business & Leadership", "Karakurum International University, Gilgit, Gilgit Baltistan", 
            "KASB Institute of Technology, Karachi", "Khawaja Freed University of Engineering & Information Technology, Rahim Yar Khan", 
            "Khushal Khan Khattak University, Karak", "Khyber Medical University, Peshawar", "Khyber Pakhtunkhwa Agricultural University, Peshawar", 
            "King Edward Medical University, Lahore", "Kinnaird College for Women, Lahore", "Kohat University of Science and Technology, Kohat", 
            "Lahore College for Women University, Lahore", "Lahore Garrison University, Lahore", "Lahore Leads University, Lahore", 
            "Lahore School of Economics, Lahore", "Lahore University of Management Sciences (LUMS), Lahore", 
            "Lasbela University of Agriculture, Water and Marine Sciences", "Liaquat University of Medical and Health Sciences, Jamshoro Sindh.", 
            "Mehran University of Engineering & Technology, Jamshoro", "Minhaj University, Lahore", "Mirpur University of Science and Technology (MUST), AJ&K", 
            "Mohi-ud-Din Islamic University, AJK", "Muhammad Ali Jinnah University, Karachi", "Muhammad Nawaz Shareef University of Agriculture, Multan", 
            "MY University, Islamabad", "National College of Arts, Lahore (NCA)", "National College of Business Administration & Economics, Lahore", 
            "National Defense University, Islamabad (NDU)", "National Textile University, Faisalabad", 
            "National University of Computer and Emerging Sciences, Islamabad", "National University of Modern Languages, Islamabad (NUML)", 
            "National University of Sciences & Technology, Rawalpindi/ Islamabad (NUST)", "NED University of Engineering & Technology, Karachi", 
            "Newport Institute of Communications & Economics, Karachi", "NFC Institute of Engineering & Technology, Multan", 
            "Northern University, Nowshera", "Nur International University, Lahore", "Pakistan Institute of Development Economics (PIDE), Islamabad", 
            "Pakistan Institute of Engineering & Applied Sciences, Islamabad (PIEAS)", "Pakistan Institute of Fashion and Design, Lahore", 
            "Pakistan Military Academy, Abbottabad (PMA)", "Pakistan Naval Academy, Karachi", 
            "Peoples University of Medical and Health Sciences for Women, Nawabshah (Shaheed Benazirabad)", 
            "Pir Mehr Ali Shah Arid Agriculture, University Rawalpindi", "Preston Institute of Management, Science and Technology, Karachi", 
            "Preston University, Karachi", "Preston University, Kohat", "Qarshi University", 
            "Quaid-e-Awam University of Engineering, Sciences & Technology, Nawabshah", "Quaid-i-Azam University, Islamabad", 
            "Qurtaba University of Science and Information Technology, D.I. Khan", "Riphah International University, Islamabad", 
            "Sardar Bahadur Khan Women University, Quetta", "Sarhad University of Science and Information Technology, Peshawar", 
            "Shah Abdul Latif University, Khairpur", "Shaheed Benazir Bhutto City University, Karachi", 
            "Shaheed Benazir Bhutto Dewan University, Karachi", "Shaheed Benazir Bhutto University Shaheed Benazirabad", 
            "Shaheed Benazir Bhutto University, Sheringal, Dir", "Shaheed Mohtarma Benazir Bhutto Medical University, Larkana", 
            "Shaheed Zulfikar Ali Bhutto Institute of Sc. & Technology (SZABIST), Karachi", 
            "Shaheed Zulfiqar Ali Bhutto Medical University, Islamabad", "Shaheed Zulfiqar Ali Bhutto University of Law, Karachi", 
            "Shifa Tameer-e-Millat University, Islamabad", "Sindh Agriculture University, Tandojam", 
            "Sindh Institute of Medical Sciences, Karachi", "Sindh Madresatul Islam University, Karachi", 
            "Sir Syed University of Engg. & Technology, Karachi", "Sukkur Institute of Business Administration, Sukkur", 
            "Textile Institute of Pakistan, Karachi", "The GIFT University, Gujranwala", "The Nazeer Hussian University, Karachi", 
            "The Superior College, Lahore", "The University of Faisalabad, Faisalabad", "The Women University, Multan", 
            "University of Agriculture, Faisalabad", "University of Azad Jammu & Kashmir, Muzaffarabad, Azad Kashmir, Muzaffarabad", 
            "University of Balochistan, Quetta", "University of Central Punjab, Lahore", "University of Education, Lahore", 
            "University of Engineering & Technology, Lahore", "University of Engineering & Technology, Peshawar", 
            "University of Engineering & Technology, Taxila", "University of FATA, Kohat", "University of Gujrat, Gujrat", 
            "University of Haripur, Haripur", "University of Health Sciences, Lahore", "University of Karachi, Karachi", 
            "University of Lahore, Lahore", "University of Loralai, Loralai", "University of Malakand, Chakdara, Dir, Malakand", 
            "University of Management & Technology, Lahore", "University of Management Sciences and Information Technology, Kotli", 
            "University of Peshawar, Peshawar", "University of Poonch, Rawalakot", "University of Sargodha, Sargodha", 
            "University of Science & Technology, Bannu", "University of Sindh, Jamshoro", "University of South Asia, Lahore", 
            "University of Swabi", "University of Swat, Swat", "University of the Punjab, Lahore", "University of Turbat, Turbat", 
            "University of Veterinary & Animal Sciences, Lahore", "University of Wah, Wah", "Virtual University of Pakistan, Lahore","Other"
        ]

        # List of boards
        boards = [
            "BISE Bahawalpur", "BISE DG Khan", "BISE Faisalabad", "BISE Gujranwala", "BISE Lahore", 
            "BISE Multan", "BISE Rawalpindi", "BISE Sahiwal", "BISE Sargodha", "BISE Federal", 
            "PBTE Lahore", "BSEK/BIEK Karachi", "BISE Sukkur", "BISE Hyderabad", "BISE Larkana", 
            "BISE Mirpurkhas", "Aga Khan Board", "BISE Peshawar", "BISE Swat", "BISE Kohat", 
            "BISE Malakand", "BISE Abbottabad", "BISE Bannu", "BISE Mardan", "BISE Dera Ismail Khan", 
            "BISE Quetta", "BISE Turbat", "BISE Zhob", "BISE AJK", "Other"
        ]

        # Seed universities
        for university in universities:
            University.objects.create(name=university, type='university')
            self.stdout.write(self.style.SUCCESS(f"Created: {university}"))

        # Seed boards
        for board in boards:
            University.objects.create(name=board, type='board')
            self.stdout.write(self.style.SUCCESS(f"Created: {board}"))

        self.stdout.write(self.style.SUCCESS("Universities and Boards seeded successfully!"))
