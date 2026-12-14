from microservices.application.models import ApplicationFormTest


def application_has_campus_test(application):
    return ApplicationFormTest.objects.filter(
        application_form=application,
        type__iexact="Campus Test",
    ).exists()


def calculate_campus_test_fee(application, campaign):
    if not application_has_campus_test(application):
        return 0, 0

    return 1, float(campaign.price_per_test)
