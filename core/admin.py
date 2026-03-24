from django.contrib import admin
from .models import User, Tenant, Tariff, Subscription, Employee, StoreSettings, AuditLog, PrintJob
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin


class EmployeeInline(admin.StackedInline):
    model = Employee
    can_delete = False
    verbose_name_plural = 'Xodim ma\'lumotlari'
    fields = ('role', 'position', 'phone', 'pin', 'salary')
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'tenant', 'is_staff', 'is_active')
    list_filter = ('tenant', 'is_staff', 'is_superuser', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Tenant Info', {'fields': ('tenant', 'phone')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Tenant Info', {'fields': ('tenant', 'phone')}),
    )

@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ('name', 'subdomain', 'created_at', 'is_active')

@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'max_users', 'max_products', 'max_branches')

@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('tenant', 'tariff', 'start_date', 'end_date', 'is_active')

admin.site.site_header = "STROY CRM Admin"
admin.site.site_title = "STROY CRM"
admin.site.index_title = "Boshqaruv Paneli"
