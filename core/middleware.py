from django.utils.deprecation import MiddlewareMixin
from django.db.models import Q

class TenantMiddleware(MiddlewareMixin):
    def process_request(self, request):
        """
        Attaches the current tenant to the request based on the logged-in user.
        """
        request.tenant = None
        request.subscription = None
        
        if request.user.is_authenticated:
            request.tenant = getattr(request.user, 'tenant', None)
            if request.tenant:
                try:
                    subscription = request.tenant.subscription
                    request.subscription = subscription
                    # We can add a flag to request if subscription is valid
                    request.is_subscribed = subscription.is_active and not subscription.is_expired
                except:
                    request.is_subscribed = False
        
        return None
