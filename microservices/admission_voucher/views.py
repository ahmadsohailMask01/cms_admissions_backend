from django.contrib.auth.models import User
from rest_framework.decorators import api_view,authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from django.db.models import F
from django.db.models import Q
from microservices.admission_voucher.models import Admission_Voucher,Payment_Gateway
from microservices.authentication.models import Organization,Additional_User_information
from microservices.campaign.models import Campaign
from datetime import datetime
from admissionSystem.utils.decorators import jwt_authentication_required
from django.utils.timezone import now

# Create your views here.
@api_view(['GET'])
@jwt_authentication_required
def getAdmissionVouchers(request):
    if(request.method == 'GET'):
        user = request.user
        user_id = request.user_id
        admission_vouchers = Admission_Voucher.objects.filter(organization_id=1).annotate(campaign_name=F('campaign__name'),campus_name=F('campaign__campus__name'),form_id=F('campaign__form__id'),price=F('campaign__cash_price'))
        context = {
            'admission_vouchers': admission_vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def addAdmissionVoucher(request):
    if(request.method == 'POST'):
        user = request.user
        user_id = request.user_id
        username = user[0].get('name')
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        campaign_id = request.data.get('campaign_id')
        campaign = Campaign.objects.filter(id=campaign_id).first()
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        email = request.data.get('email')
        mobile_number = request.data.get('mobile_number')
        landline_number = request.data.get('landline_number')
        email = request.data.get('email')
        country = request.data.get('country')
        sale_type = request.data.get('sale_type')
        free_sale = request.data.get('free_sale')
        bank_draft = request.data.get('bank_draft')
        current_date_and_time = datetime.now()
        voucher_no = int(current_date_and_time.timestamp())
        form_no = current_date_and_time.strftime("%Y%m%d%H%M%S")
        expiry_date = campaign.end_date
        price = campaign.cash_price
        admission_voucher = Admission_Voucher.objects.create(organization_id=organization_id,campaign=campaign,first_name=first_name,last_name=last_name,email=email,mobile_number=mobile_number,landline_number=landline_number,country=country,sale_type=sale_type,free_sale=free_sale,bank_draft=bank_draft,voucher_no=voucher_no,form_no=form_no,expiry_date=expiry_date,price=price,pos_user=username)
        admission_voucher.save()
        context = {
            'success': 'Admission Voucher added successfully',
            'voucher_no': voucher_no,
            'form_no': form_no,
            'expiry_date':campaign.end_date,
            'logo_url':organization.logo_url,
            'price':campaign.cash_price
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['Get'])
@jwt_authentication_required
def deleteVoucher(request,voucher_id):
    if(request.method == 'GET'):
        voucher = Admission_Voucher.objects.filter(id=voucher_id).first()
        voucher.delete()
        context = {
            'success': 'Voucher deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def validateVoucher(request):
    voucher_no = request.data.get('voucher_no')
    form_no = request.data.get('form_no')

    if not voucher_no or not form_no:
        return Response(
            {'error': 'Voucher number and form number are required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    voucher = Admission_Voucher.objects.filter(voucher_no=voucher_no, form_no=form_no).first()

    if not voucher:
        return Response(
            {'error': 'Voucher not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    # Check if voucher is already used (as an integer)
    if voucher.is_used == 1:  # Check if it's already used
        return Response(
            {'error': 'Voucher already used'},
            status=status.HTTP_400_BAD_REQUEST
        )
    # Mark the voucher as used and save (set to 1 as an integer)
    voucher.is_used = 1  # Mark as used
    voucher.save()

    return Response(
        {'success': 'Voucher validated successfully'},
        status=status.HTTP_200_OK
    )

@api_view(['POST'])
@jwt_authentication_required
def getVouchersByCampaigns(request):
    if request.method == 'POST':
        vouchers = []
        campaign_ids = request.data.get('campaign_ids')

        if campaign_ids is None:
            return Response({'error': 'campaign_ids is required'}, status=status.HTTP_400_BAD_REQUEST)

        for campaign_id in campaign_ids:
            campaign = Campaign.objects.filter(id=campaign_id).first()

            if campaign is not None:
                campaign_vouchers = Admission_Voucher.objects.filter(campaign=campaign).annotate(campaign_name=F('campaign__name'))
                vouchers.extend(campaign_vouchers.values())
        context = {
            'vouchers': vouchers
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def getVouchersByFormNo(request):
    if request.method == 'POST':
        form_no = request.data.get('form_no')
        vouchers = Admission_Voucher.objects.filter(form_no=form_no).annotate(campaign_name=F('campaign__name'))
        context = {
            'vouchers': vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def getVouchersByVoucherNo(request):
    if request.method == 'POST':
        voucher_no = request.data.get('voucher_no')
        vouchers = Admission_Voucher.objects.filter(voucher_no=voucher_no).annotate(campaign_name=F('campaign__name'))
        context = {
            'vouchers': vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
@api_view(['POST'])
@jwt_authentication_required
def getVoucherByMobileNumber(request):
    if request.method == 'POST':
        mobile_number = request.data.get('mobile_number')
        vouchers = Admission_Voucher.objects.filter(mobile_number=mobile_number).annotate(campaign_name=F('campaign__name'))
        context = {
            'vouchers': vouchers.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
@api_view(['POST'])
@jwt_authentication_required
def getFilteredVouchers(request):
    if request.method == 'POST':
        form_no = request.data.get('form_no')
        voucher_no = request.data.get('voucher_no')
        mobile_number = request.data.get('mobile_number')

        # Create a query with OR conditions for nullable parameters
        query = Admission_Voucher.objects.all()

        if form_no:
            query = query.filter(form_no=form_no)

        if voucher_no:
            query = query.filter(voucher_no=voucher_no)

        if mobile_number:
            query = query.filter(mobile_number=mobile_number)

        # Annotate and retrieve data
        vouchers = query.annotate(campaign_name=F('campaign__name'))

        context = {
            'vouchers': vouchers.values()
        }

        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
    
################################# Payemnt Gateway Crud ###########################################
@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getPaymentGateways(request):
    if request.method == 'GET':
        payment_gateways = Payment_Gateway.objects.all()
        context = {
            'payment_gateways': payment_gateways.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def createPaymentGateway(request):
    if request.method == 'POST':
        user = request.user
        organization_id = 1
        organization = Organization.objects.filter(id=organization_id).first()
        name = request.data.get('name')
        auth_url = request.data.get('authorization_url')
        create_order_url = request.data.get('create_order_url')
        client_id = request.data.get('client_id')
        client_secret = request.data.get('client_secret')
        merchant_id = request.data.get('merchant_id')
        payment_gateway = Payment_Gateway.objects.create(name=name, auth_url=auth_url, create_order_url=create_order_url, client_id=client_id, client_secret=client_secret, merchant_id=merchant_id, organization=organization)
        payment_gateway.save()
        context = {
            'success': 'Payment gateway created successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def updatePaymentGateway(request, payment_gateway_id):
    if request.method == 'POST':
        payment_gateway = Payment_Gateway.objects.filter(id=payment_gateway_id).first()
        name = request.data.get('name')
        auth_url = request.data.get('authorization_url')
        create_order_url = request.data.get('create_order_url')
        client_id = request.data.get('client_id')
        client_secret = request.data.get('client_secret')
        merchant_id = request.data.get('merchant_id')
        payment_gateway.name = name
        payment_gateway.auth_url = auth_url
        payment_gateway.create_order_url = create_order_url
        payment_gateway.client_id = client_id
        payment_gateway.client_secret = client_secret
        payment_gateway.merchant_id = merchant_id
        payment_gateway.save()
        context = {
            'success': 'Payment gateway updated successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def getPaymentGateway(request, payment_gateway_id):
    if request.method == 'GET':
        payment_gateway = Payment_Gateway.objects.filter(id=payment_gateway_id)
        context = {
            'payment_gateway': payment_gateway.values()
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def deletePaymentGateway(request, payment_gateway_id):
    if request.method == 'GET':
        payment_gateway = Payment_Gateway.objects.filter(id=payment_gateway_id).first()
        payment_gateway.delete()
        context = {
            'success': 'Payment gateway deleted successfully'
        }
        return Response(context)
    else:
        return Response(status=status.HTTP_400_BAD_REQUEST)
