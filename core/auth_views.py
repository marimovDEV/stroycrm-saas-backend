import random
import string
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken

from .models import PhoneOTP, Tenant, Tariff, Subscription, User, StoreSettings, Employee
from .serializers import RegisterTenantSerializer

@api_view(['POST'])
@permission_classes([])
def send_otp(request):
    """Send 6-digit OTP to the provided phone number"""
    phone = request.data.get('phone')
    if not phone:
        return Response({'error': 'Telefon raqami talab qilinadi'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Generate 6-digit code
    code = ''.join(random.choices(string.digits, k=6))
    
    # Save to DB
    PhoneOTP.objects.filter(phone=phone).delete() # Remove old codes
    PhoneOTP.objects.create(phone=phone, code=code)
    
    # SIMULATION: In production, call Eskiz/PlayMobile API here
    print(f"DEBUG: SMS sent to {phone}. Code: {code}")
    
    return Response({
        'status': 'success', 
        'message': 'OTP kodi yuborildi',
        'code_debug': code  # Remove in production
    })

@api_view(['POST'])
@permission_classes([])
def verify_otp(request):
    """Verify OTP and complete registration or login"""
    phone = request.data.get('phone')
    code = request.data.get('code')
    tenant_name = request.data.get('tenant_name')
    subdomain = request.data.get('subdomain')
    
    if not phone or not code:
        return Response({'error': 'Telefon va kod talab qilinadi'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        otp_record = PhoneOTP.objects.get(phone=phone, code=code, is_verified=False)
        
        # Check if code is expired (e.g., 5 mins)
        if timezone.now() > otp_record.created_at + timedelta(minutes=5):
            return Response({'error': 'Kod muddati tugagan'}, status=status.HTTP_400_BAD_REQUEST)
            
        otp_record.is_verified = True
        otp_record.save()
        
        # Registration logic
        with transaction.atomic():
            # Check if tenant already exists for this phone
            existing_tenant = Tenant.objects.filter(phone=phone).first()
            
            if existing_tenant:
                # Login existing user
                user = User.objects.filter(tenant=existing_tenant).first()
                refresh = RefreshToken.for_user(user)
                return Response({
                    'status': 'login',
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'user': user.username,
                    'tenant': existing_tenant.name
                })
            
            # Create NEW Tenant (Trial Flow)
            if not tenant_name or not subdomain:
                return Response({
                    'status': 'verified',
                    'message': 'Kod tasdiqlandi. Endi do\'koningiz ma\'lumotlarini kiriting.'
                })

            # Proceed to create everything (Simplified)
            tenant = Tenant.objects.create(
                name=tenant_name,
                subdomain=subdomain,
                phone=phone,
                had_trial=True
            )
            
            # Create Owner User
            username = phone.replace('+', '')
            user = User.objects.create_user(
                username=username,
                password=code, # Initial password is the OTP
                tenant=tenant
            )
            
            # Create 7-day PRO trial
            try:
                pro_tariff = Tariff.objects.get(name="Pro")
            except Tariff.DoesNotExist:
                pro_tariff = Tariff.objects.create(name="Pro", price=499000, max_users=100, max_products=100000)
                
            Subscription.objects.create(
                tenant=tenant,
                tariff=pro_tariff,
                end_date=timezone.now() + timedelta(days=7),
                is_trial=True
            )
            
            # Initial Settings
            StoreSettings.objects.create(tenant=tenant, name=tenant_name)
            
            # Initial Employee
            Employee.objects.create(
                user=user,
                tenant=tenant,
                role='super_admin',
                position='Ega'
            )
            
            # Growth Hack: Seed sample data for the "Wow" effect
            seed_trial_data(tenant)
            
            refresh = RefreshToken.for_user(user)
            return Response({
                'status': 'registered',
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': user.username,
                'tenant': tenant.name,
                'is_trial': True
            })

    except PhoneOTP.DoesNotExist:
        return Response({'error': 'Kod noto\'g\'ri'}, status=status.HTTP_400_BAD_REQUEST)

def seed_trial_data(tenant):
    """Seed sample data for new trial tenants to show value immediately"""
    from products.models import Product, Category
    from sales.models import Sale, SaleItem
    from customers.models import Customer
    from decimal import Decimal
    
    # 1. Categories
    cat_tools, _ = Category.objects.get_or_create(tenant=tenant, name="Asbob-uskunalar")
    cat_materials, _ = Category.objects.get_or_create(tenant=tenant, name="Qurilish mollari")
    
    # 2. Products
    p1 = Product.objects.create(
        tenant=tenant, category=cat_tools, name="Bolg'a (Hammer) 500g",
        buy_price=45000, sell_price=65000, stock=20, min_stock=5
    )
    p2 = Product.objects.create(
        tenant=tenant, category=cat_materials, name="Sement M-400 (50kg)",
        buy_price=38000, sell_price=45000, stock=50, min_stock=10
    )
    
    # 3. Customer
    customer = Customer.objects.create(
        tenant=tenant, name="Abdurahmon aka (Trial Customer)",
        phone="+99890XXXXXXX", debt=120000
    )
    
    # 4. A Sample Sale
    sale = Sale.objects.create(
        tenant=tenant, customer=customer, total_amount=130000,
        payment_method='cash', payment_status='paid'
    )
    SaleItem.objects.create(
        tenant=tenant, sale=sale, product=p1, quantity=2, price=65000
    )
