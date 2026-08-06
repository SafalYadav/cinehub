import logging
from django.http import JsonResponse
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)


class ExceptionHandlingMiddleware:
    """
    Middleware to handle exceptions globally and return appropriate responses.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        return self.get_response(request)
    
    def process_exception(self, request, exception):
        # Log the exception
        logger.error(f"Exception occurred: {str(exception)}", exc_info=True)
        
        # Handle different types of exceptions
        if isinstance(exception, PermissionDenied):
            return JsonResponse({
                'error': 'Permission denied',
                'detail': str(exception)
            }, status=403)
        
        elif isinstance(exception, ValidationError):
            return JsonResponse({
                'error': 'Validation error',
                'detail': str(exception)
            }, status=400)
        
        elif isinstance(exception, DatabaseError):
            return JsonResponse({
                'error': 'Database error',
                'detail': 'An error occurred while processing your request'
            }, status=500)
        
        elif isinstance(exception, APIException):
            return JsonResponse({
                'error': 'API error',
                'detail': str(exception.detail)
            }, status=exception.status_code)
        
        # Default to 500 error
        return JsonResponse({
            'error': 'Internal server error',
            'detail': 'An unexpected error occurred'
        }, status=500)


class RateLimitMiddleware:
    """
    Simple rate limiting middleware to prevent abuse.
    Note: In production, use django-ratelimit or similar.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.request_counts = {}
    
    def __call__(self, request):
        # Only apply to API endpoints
        if request.path.startswith('/api/'):
            client_ip = self.get_client_ip(request)
            
            # Simple rate limiting: 100 requests per minute per IP
            current_time = __import__('time').time()
            minute = int(current_time // 60)
            
            key = f"{client_ip}_{minute}"
            
            if key not in self.request_counts:
                self.request_counts[key] = 0
            
            self.request_counts[key] += 1
            
            if self.request_counts[key] > 100:
                return JsonResponse({
                    'error': 'Rate limit exceeded',
                    'detail': 'Too many requests. Please try again later.'
                }, status=429)
        
        return self.get_response(request)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class SecurityHeadersMiddleware:
    """
    Add security headers to responses.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Add security headers
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        response['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        
        return response