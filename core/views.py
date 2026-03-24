from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Sum, F
from django.utils import timezone
from .models import Employee
from .serializers import EmployeeSerializer

class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer
    search_fields = ['user__username', 'position']
    filterset_fields = ['role']

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    """Simple dashboard stats with feature gating"""
    from sales.models import Sale
    from products.models import Product
    from customers.models import Customer
    
    tenant = request.user.tenant
    if not tenant:
        return Response({'error': 'No tenant associated'}, status=status.HTTP_400_BAD_REQUEST)
        
    subscription = getattr(tenant, 'subscription', None)
    has_reports = subscription.tariff.has_reports if subscription else False
    has_debt = subscription.tariff.has_debt_control if subscription else False
    
    today = timezone.now().date()
    start_of_today = timezone.make_aware(timezone.datetime.combine(today, timezone.datetime.min.time()))
    
    sales_qs = Sale.objects.all()
    products_qs = Product.objects.all()
    customers_qs = Customer.objects.all()

    today_sales = sales_qs.filter(created_at__gte=start_of_today)
    today_total = today_sales.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    # Feature Gating: Debt
    total_debt = 0
    if has_debt:
        total_debt = customers_qs.aggregate(Sum('debt'))['debt__sum'] or 0
    
    low_stock = products_qs.filter(stock__lte=F('min_stock')).count()
    
    return Response({
        'today_sales': float(today_total),
        'today_count': today_sales.count(),
        'total_debt': float(total_debt),
        'low_stock_count': low_stock,
        'features': {
            'has_reports': has_reports,
            'has_debt': has_debt
        }
    })

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sales_report(request):
    """Simple sales report with feature gating"""
    from sales.models import Sale
    
    tenant = request.user.tenant
    subscription = getattr(tenant, 'subscription', None)
    if not (subscription and subscription.tariff.has_reports):
        return Response({
            'error': 'Sizning tarifingizda hisobotlar mavjud emas.',
            'upgrade_required': True
        }, status=status.HTTP_403_FORBIDDEN)
        
    sales = Sale.objects.all()
    total = sales.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    return Response({
        'total_sales': float(total),
        'count': sales.count()
    })

from .serializers import EmployeeSerializer, RegisterTenantSerializer

@api_view(['POST'])
@permission_classes([])
def register_tenant(request):
    """Register a new tenant and its owner"""
    serializer = RegisterTenantSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response({
            'message': 'Tenant and user created successfully.',
            'tenant': user.tenant.name,
            'subdomain': user.tenant.subdomain,
            'username': user.username
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    """Get current user's profile information with tenant context"""
    user = request.user
    role = 'super-admin'
    try:
        employee = user.employee_profile
        ROLE_MAPPING = {
            'super_admin': 'super-admin',
            'branch_admin': 'admin',
            'seller': 'seller',
            'warehouse_keeper': 'omborchi'
        }
        role = ROLE_MAPPING.get(employee.role, 'super-admin')
    except:
        pass
    
    subscription = getattr(user.tenant, 'subscription', None)
    is_trial = subscription.is_trial if subscription else False
    days_left = 0
    if subscription:
        delta = subscription.end_date - timezone.now()
        days_left = max(0, delta.days)

    return Response({
        'username': user.username,
        'full_name': f"{user.first_name} {user.last_name}".strip() or user.username,
        'role': role,
        'tenant_name': user.tenant.name if user.tenant else None,
        'subdomain': user.tenant.subdomain if user.tenant else None,
        'branch_name': 'Asosiy do\'kon',
        'is_trial': is_trial,
        'trial_days_left': days_left
    })

from rest_framework.authtoken.models import Token
from rest_framework import status

from rest_framework_simplejwt.tokens import RefreshToken

@api_view(['POST'])
@permission_classes([])
def pin_login(request):
    """Login using PIN code - Returns JWT"""
    pin = request.data.get('pin')
    
    if not pin:
        return Response({'error': 'PIN code required'}, status=status.HTTP_400_BAD_REQUEST)
        
    try:
        employee = Employee.objects.get(pin=pin)
        user = employee.user
        
        # Generate JWT
        refresh = RefreshToken.for_user(user)
        
        ROLE_MAPPING = {
            'super_admin': 'super-admin',
            'branch_admin': 'admin',
            'seller': 'seller',
            'warehouse_keeper': 'omborchi'
        }

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user_id': user.id,
            'role': ROLE_MAPPING.get(employee.role, 'super-admin'),
            'tenant': user.tenant.name if user.tenant else None
        })
    except Employee.DoesNotExist:
        return Response({'error': 'PIN kod noto\'g\'ri'}, status=status.HTTP_400_BAD_REQUEST)

