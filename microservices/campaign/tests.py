import jwt
from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from microservices.application.views import _resolve_admission_fee_structure
from microservices.campaign.models import AdmissionFeeStructure, Campaign
from microservices.degree.models import Program
from microservices.quota.models import Quota


class QuotaAdmissionFeeStructureTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        token = jwt.encode(
            {"sub": "1", "email": "admin@pcsir.gov.pk", "name": "Admin"},
            settings.AUTH_SECRET_KEY,
            algorithm="HS256",
        )
        if isinstance(token, bytes):
            token = token.decode("utf-8")
        self.auth_header = f"Bearer {token}"

        now = timezone.now()
        self.campaign = Campaign.objects.create(
            name="Fall 2026",
            start_date=now,
            end_date=now + timezone.timedelta(days=30),
            status=1,
        )
        self.program = Program.objects.create(name="BS Chemistry")
        self.open_merit = Quota.objects.create(name="Open Merit")
        self.self_finance = Quota.objects.create(name="Self Finance")
        self.reserved = Quota.objects.create(name="Reserved")

    def test_create_separate_fee_structures_per_quota_and_reject_duplicate(self):
        res_om = self.client.post(
            "/api/admissions/campaign/add_fee_structure",
            {
                "campaign_id": self.campaign.id,
                "program_id": self.program.id,
                "quota_id": self.open_merit.id,
                "total_fee": 25000,
            },
            format="json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_om.status_code, 201)

        res_sf = self.client.post(
            "/api/admissions/campaign/add_fee_structure",
            {
                "campaign_id": self.campaign.id,
                "program_id": self.program.id,
                "quota_id": self.self_finance.id,
                "total_fee": 75000,
            },
            format="json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_sf.status_code, 201)

        # Duplicate for the same (campaign, program, quota) should fail
        res_dup = self.client.post(
            "/api/admissions/campaign/add_fee_structure",
            {
                "campaign_id": self.campaign.id,
                "program_id": self.program.id,
                "quota_id": self.open_merit.id,
                "total_fee": 30000,
            },
            format="json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertIn("message", res_dup.data)

        # GET returns both structures annotated with quota_name
        res_list = self.client.get(
            f"/api/admissions/campaign/get_fee_structure/{self.campaign.id}",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_list.status_code, 200)
        items = list(res_list.data["fee_structures"])
        self.assertEqual(len(items), 2)
        fees_by_quota = {item["quota_name"]: item["total_fee"] for item in items}
        self.assertEqual(fees_by_quota, {"Open Merit": 25000, "Self Finance": 75000})

    def test_update_fee_structure_quota_and_duplicate_guard(self):
        fs_om = AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=self.program,
            quota=self.open_merit,
            total_fee=25000,
        )
        fs_sf = AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=self.program,
            quota=self.self_finance,
            total_fee=75000,
        )

        # Updating Self Finance into Reserved should succeed
        res_ok = self.client.post(
            "/api/admissions/campaign/update_fee_structure",
            {
                "id": fs_sf.id,
                "campaign_id": self.campaign.id,
                "program_id": self.program.id,
                "quota_id": self.reserved.id,
                "total_fee": 40000,
            },
            format="json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_ok.status_code, 200)
        fs_sf.refresh_from_db()
        self.assertEqual(fs_sf.quota_id, self.reserved.id)
        self.assertEqual(fs_sf.total_fee, 40000)

        # Updating fs_sf to collide with fs_om's (campaign, program, open_merit) fails
        res_dup = self.client.post(
            "/api/admissions/campaign/update_fee_structure",
            {
                "id": fs_sf.id,
                "campaign_id": self.campaign.id,
                "program_id": self.program.id,
                "quota_id": self.open_merit.id,
                "total_fee": 40000,
            },
            format="json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertEqual(fs_om.total_fee, 25000)

    def test_resolve_admission_fee_structure_quota_isolation_and_legacy_fallback(self):
        # 1. Quota-specific resolution & no cross-quota leakage
        AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=self.program,
            quota=self.open_merit,
            total_fee=25000,
        )
        AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=self.program,
            quota=self.self_finance,
            total_fee=75000,
        )

        resolved_om = _resolve_admission_fee_structure(
            self.campaign.id, self.program.id, self.open_merit.id
        )
        resolved_sf = _resolve_admission_fee_structure(
            self.campaign.id, self.program.id, self.self_finance.id
        )
        # Reserved has no row and there is no legacy quota=None fallback: must be None!
        resolved_reserved = _resolve_admission_fee_structure(
            self.campaign.id, self.program.id, self.reserved.id
        )

        self.assertIsNotNone(resolved_om)
        self.assertEqual(resolved_om.total_fee, 25000)
        self.assertIsNotNone(resolved_sf)
        self.assertEqual(resolved_sf.total_fee, 75000)
        self.assertIsNone(resolved_reserved)

        # 2. Legacy quota=None row acts as default fallback only when quota-specific missing
        legacy_program = Program.objects.create(name="BS Physics")
        AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=legacy_program,
            quota=None,
            total_fee=20000,
        )
        AdmissionFeeStructure.objects.create(
            campaign=self.campaign,
            program=legacy_program,
            quota=self.self_finance,
            total_fee=60000,
        )

        # Self Finance gets quota-specific override (60000)
        self.assertEqual(
            _resolve_admission_fee_structure(
                self.campaign.id, legacy_program.id, self.self_finance.id
            ).total_fee,
            60000,
        )
        # Open Merit has no quota-specific row yet, so it falls back to legacy default (20000)
        self.assertEqual(
            _resolve_admission_fee_structure(
                self.campaign.id, legacy_program.id, self.open_merit.id
            ).total_fee,
            20000,
        )
        # No quota_id specified resolves legacy quota=None row (20000)
        self.assertEqual(
            _resolve_admission_fee_structure(
                self.campaign.id, legacy_program.id, None
            ).total_fee,
            20000,
        )
