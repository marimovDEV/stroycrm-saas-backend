from rest_framework import serializers
from .models import Employee, AuditLog, StoreSettings, Tenant, User

class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ['id', 'name', 'subdomain', 'created_at', 'is_active']

class RegisterTenantSerializer(serializers.Serializer):
    # Tenant fields
    tenant_name = serializers.CharField(max_length=255)
    subdomain = serializers.SlugField()
    
    # User fields
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)

    def validate_subdomain(self, value):
        if Tenant.objects.filter(subdomain=value).exists():
            raise serializers.ValidationError("This subdomain is already taken.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def create(self, validated_data):
        from .models import Subscription, Tariff
        from django.utils import timezone
        from datetime import timedelta

        # 1. Create Tenant
        tenant = Tenant.objects.create(
            name=validated_data['tenant_name'],
            subdomain=validated_data['subdomain']
        )
        
        # 2. Create User as Tenant Owner
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            tenant=tenant
        )
        
        # 3. Create initial StoreSettings for the tenant
        StoreSettings.objects.create(
            tenant=tenant,
            name=validated_data['tenant_name']
        )
        
        # 4. Create Employee profile for the owner
        Employee.objects.create(
            user=user,
            tenant=tenant,
            role='super_admin',
            position='Owner'
        )

        # 5. Create 7-day PRO trial subscription
        try:
            pro_tariff = Tariff.objects.get(name="Pro")
            Subscription.objects.create(
                tenant=tenant,
                tariff=pro_tariff,
                end_date=timezone.now() + timedelta(days=7)
            )
        except Tariff.DoesNotExist:
            # Fallback if seed hadn't run for some reason
            pass
        
        return user

class StoreSettingsSerializer(serializers.ModelSerializer):
# ... (rest of the serializers)
    class Meta:
        model = StoreSettings
        fields = '__all__'

class EmployeeSerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    full_name = serializers.CharField(source='user.get_full_name', required=False)
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Employee
        fields = ['id', 'username', 'full_name', 'position', 'role', 'phone', 'salary', 'pin', 'password']

    def update(self, instance, validated_data):
        # Extract user data if it exists in the flattened mapping
        user_data = validated_data.pop('user', {})
        password = validated_data.pop('password', None)
        
        # In DRF, when source='user.get_full_name' is used in a field called 'full_name'
        # it might not work automatically for writing.
        # However, if we receive 'full_name' in request, it will be in validated_data if defined.
        full_name = validated_data.pop('full_name', None)

        user = instance.user
        if full_name:
            parts = full_name.split(' ', 1)
            user.first_name = parts[0]
            user.last_name = parts[1] if len(parts) > 1 else ""
        
        if password:
            user.set_password(password)
        
        user.save()

        # Update remaining Employee fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        return instance

class UserWithEmployeeSerializer(serializers.ModelSerializer):
    employee = EmployeeSerializer(source='employee_profile', read_only=True)
    password = serializers.CharField(write_only=True, required=False)
    role = serializers.CharField(source='employee_profile.role', required=False)
    position = serializers.CharField(source='employee_profile.position', required=False)
    phone = serializers.CharField(source='employee_profile.phone', required=False)
    full_name = serializers.CharField(required=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'full_name', 'password', 'employee', 'role', 'position', 'phone']

    def validate(self, data):
        request = self.context.get('request')
        if request and request.method == 'POST':
            tenant = request.tenant
            if not tenant.can_add_user():
                raise serializers.ValidationError("User limit reached for your current subscription.")
        return data

    def create(self, validated_data):
        tenant = self.context['request'].tenant
        employee_data = validated_data.pop('employee_profile', {})
        password = validated_data.pop('password', '12345')
        full_name = validated_data.pop('full_name', '')
        
        if full_name:
            parts = full_name.split(' ', 1)
            validated_data['first_name'] = parts[0]
            if len(parts) > 1:
                validated_data['last_name'] = parts[1]

        user = User.objects.create_user(tenant=tenant, **validated_data)
        user.set_password(password)
        user.save()
        
        Employee.objects.create(user=user, tenant=tenant, **employee_data)
        return user

    def update(self, instance, validated_data):
        employee_data = validated_data.pop('employee_profile', {})
        password = validated_data.pop('password', None)
        full_name = validated_data.pop('full_name', None)

        if full_name:
            parts = full_name.split(' ', 1)
            instance.first_name = parts[0]
            if len(parts) > 1:
                instance.last_name = parts[1]
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()

        employee = instance.employee_profile
        for attr, value in employee_data.items():
            setattr(employee, attr, value)
        employee.save()
        
        return instance

class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'user', 'username', 'action_type', 'description', 'timestamp', 'metadata']
