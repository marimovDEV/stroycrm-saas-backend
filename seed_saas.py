import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Tenant, User, Tariff, Subscription, StoreSettings, Employee
from django.utils import timezone
from datetime import timedelta

def seed_saas():
    print("Seeding SaaS initial data...")
    
    # 1. Create Tariffs
    standard_tariff, _ = Tariff.objects.get_or_create(
        name="Standard",
        defaults={
            'price': 99000,
            'max_users': 2,
            'max_products': 500,
            'max_branches': 1,
            'has_debt_control': False,
            'has_reports': False,
            'has_excel_export': False
        }
    )
    
    plus_tariff, _ = Tariff.objects.get_or_create(
        name="Plus",
        defaults={
            'price': 249000,
            'max_users': 7,
            'max_products': 5000,
            'max_branches': 2,
            'has_debt_control': True,
            'has_reports': True,
            'has_excel_export': True
        }
    )

    pro_tariff, _ = Tariff.objects.get_or_create(
        name="Pro",
        defaults={
            'price': 499000,
            'max_users': 100,
            'max_products': 100000,
            'max_branches': 10,
            'has_debt_control': True,
            'has_reports': True,
            'has_excel_export': True
        }
    )

    print(f"Created tariffs: {standard_tariff}, {plus_tariff}, {pro_tariff}")

    # 2. Check if a test tenant exists
    if not Tenant.objects.exists():
        print("Creating test tenant...")
        tenant = Tenant.objects.create(name="Test Store", subdomain="test")
        
        # Create subscription
        Subscription.objects.create(
            tenant=tenant,
            tariff=free_tariff,
            end_date=timezone.now() + timedelta(days=30)
        )
        
        # Create Owner
        user = User.objects.create_superuser(
            username="admin", 
            email="admin@test.com", 
            password="admin",
            tenant=tenant
        )
        
        # Create Employee profile
        Employee.objects.create(
            user=user,
            tenant=tenant,
            role='super_admin',
            position='Owner',
            pin='1111'
        )
        
        print(f"Created tenant '{tenant.name}' with owner 'admin' (pin: 1111)")

if __name__ == "__main__":
    seed_saas()
