#!/bin/bash
echo "Building project..."
python3 -m pip install -r requirements.txt
echo "Make migrations..."
python3 manage.py migrate --noinput
echo "Collect static..."
python3 manage.py collectstatic --noinput

echo "Creating default superuser..."
python3 manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(is_superuser=True).exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Superuser created: admin / admin123')
else:
    print('Superuser already exists.')
"
