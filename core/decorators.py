from rest_framework import status
from rest_framework.response import Response
from functools import wraps

def require_active_subscription(view_func):
    """
    Decorator to check if the tenant has an active (non-expired) subscription.
    Can be used on viewset methods (like create, update).
    """
    @wraps(view_func)
    def _wrapped_view(viewset, request, *args, **kwargs):
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=status.HTTP_400_BAD_REQUEST)
        
        subscription = getattr(tenant, 'subscription', None)
        if not subscription or not subscription.is_active or subscription.is_expired:
            return Response({
                'error': 'Sizning sinov muddatingiz yoki tarifingiz tugagan.',
                'upgrade_required': True,
                'is_trial': getattr(subscription, 'is_trial', False)
            }, status=status.HTTP_403_FORBIDDEN)
            
        return view_func(viewset, request, *args, **kwargs)
    return _wrapped_view
