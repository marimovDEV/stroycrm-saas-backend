from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser
import uuid

class Tenant(models.Model):
    name = models.CharField(max_length=255)
    subdomain = models.SlugField(unique=True)
    phone = models.CharField(max_length=20, null=True, blank=True)
    had_trial = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class PhoneOTP(models.Model):
    phone = models.CharField(max_length=20)
    code = models.CharField(max_length=6)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.phone} - {self.code}"

    def has_active_subscription(self):
        try:
            return self.subscription.is_active and not self.subscription.is_expired
        except:
            return False

    def can_add_user(self):
        if not self.has_active_subscription(): return False
        return self.users.count() < self.subscription.tariff.max_users

    def can_add_product(self):
        if not self.has_active_subscription(): return False
        from products.models import Product
        return Product.objects.filter(tenant=self).count() < self.subscription.tariff.max_products

    def can_add_branch(self):
        if not self.has_active_subscription(): return False
        return self.storesettings_set.count() < self.subscription.tariff.max_branches

class Tariff(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=12, decimal_places=2, help_text="Monthly price in UZS")
    
    # Resource Limits
    max_users = models.IntegerField(default=5)
    max_products = models.IntegerField(default=100)
    max_branches = models.IntegerField(default=1)
    
    # Feature Gating
    has_debt_control = models.BooleanField(default=False)
    has_reports = models.BooleanField(default=False)
    has_excel_export = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.name} ({self.price} UZS)"

class Subscription(models.Model):
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name='subscription')
    tariff = models.ForeignKey(Tariff, on_delete=models.PROTECT)
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    is_trial = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.tenant.name} - {self.tariff.name}"

    @property
    def is_expired(self):
        from django.utils import timezone
        return timezone.now() > self.end_date

class User(AbstractUser):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, null=True, blank=True, related_name='users')
    phone = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.username} ({self.tenant.name if self.tenant else 'No Tenant'})"

class TenantManager(models.Manager):
    def for_tenant(self, tenant):
        return self.get_queryset().filter(tenant=tenant)

class BaseTenantModel(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    objects = TenantManager()
    
    class Meta:
        abstract = True

class StoreSettings(BaseTenantModel):
    name = models.CharField(max_length=255, default="Stroy Material Dukoni")
    address = models.CharField(max_length=255, blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    receipt_header = models.TextField(blank=True, null=True)
    receipt_footer = models.TextField(blank=True, null=True, default="Rahmat xaridingiz uchun!")

    def __str__(self):
        return self.name

class Employee(BaseTenantModel):
    ROLE_CHOICES = [
        ('super_admin', 'Super Admin'),
        ('branch_admin', 'Dukon Admini'),
        ('seller', 'Sotuvchi'),
        ('warehouse_keeper', 'Omborchi'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='employee_profile')
    position = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='seller')
    phone = models.CharField(max_length=20, blank=True, null=True)
    pin = models.CharField(max_length=10, null=True, blank=True, help_text="POS login PIN")
    salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    class Meta:
        unique_together = ('tenant', 'pin')

    def __str__(self):
        return f"{self.user.username} - {self.position} ({self.get_role_display()})"

class AuditLog(BaseTenantModel):
    ACTION_CHOICES = [
        ('sale', 'Savdo'),
        ('product_add', 'Mahsulot qo\'shildi'),
        ('product_edit', 'Mahsulot o\'zgartirildi'),
        ('price_change', 'Narx o\'zgartirildi'),
        ('stock_move', 'Ombor harakati'),
        ('debt_payment', 'Qarz to\'lovi'),
        ('setting_change', 'Sozlama o\'zgartirildi'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(null=True, blank=True) # For storing old/new values

    def __str__(self):
        return f"{self.timestamp} - {self.user} - {self.action_type}"

class PrintJob(BaseTenantModel):
    STATUS_CHOICES = [
        ('pending', 'Kutilmoqda'),
        ('processing', 'Jarayonda'),
        ('printed', 'Chop etildi'),
        ('failed', 'Xatolik'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(
        'sales.Sale', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='print_jobs'
    )
    data = models.JSONField(help_text="Chek ma'lumotlari (items, total, etc.)")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    printed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"PrintJob {self.id} — {self.get_status_display()}"
