"""
Test settings for CineHub project.

This file contains test-specific configuration overrides.
Import this instead of settings.py when running tests.

Usage:
    python manage.py test --settings=config.test_settings
"""

from .settings import *

# Override Celery configuration for tests to run synchronously
# This prevents tests from requiring Redis or a running Celery worker
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Use memory email backend for tests
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

# Disable ticket generation in tests to avoid file system operations
TICKET_GENERATION_ENABLED = False

# Disable rate limiting in tests
RATELIMIT_ENABLE = False

# Faster password hashing for tests
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]