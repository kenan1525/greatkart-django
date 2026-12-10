import os
from pathlib import Path
from decouple import config, UndefinedValueError
import sys

BASE_DIR = Path(__file__).resolve(strict=True).parent.parent

# -----------------------
# GÜVENLİ DEĞİŞKEN OKUMA FONKSİYONU
# -----------------------
def get_config(key, default=None, cast=str):
    try:
        if default is None and cast is str:
            # decouple would turn a missing key into the string 'None' (truthy!) - keep real None.
            return config(key, default=None, cast=lambda v: v)
        return config(key, default=default, cast=cast)
    except Exception as e:
        print(f"HATA: {key} okunamadı. Detay: {e}", file=sys.stderr)
        return default

# Loglarda durumu görmek için
print(f"--- UYGULAMA BAŞLATIILIYOR ---", file=sys.stderr)
print(f"DEBUG DURUMU: {get_config('DEBUG', default='True')}", file=sys.stderr)

# -----------------------
# SECURITY
# -----------------------
SECRET_KEY = get_config('SECRET_KEY', default='django-insecure-test-key-12345')
DEBUG = get_config('DEBUG', default=True, cast=bool)

ALLOWED_HOSTS = get_config(
    'ALLOWED_HOSTS',
    default='127.0.0.1,localhost,greatkart-django-3dhm.onrender.com,devturks.com,www.devturks.com',
    cast=lambda v: [s.strip() for s in v.split(',') if s.strip()]
)

CSRF_TRUSTED_ORIGINS = get_config(
    'CSRF_TRUSTED_ORIGINS',
    default='https://greatkart-django-3dhm.onrender.com,https://devturks.com,https://www.devturks.com',
    cast=lambda v: [s.strip() for s in v.split(',') if s.strip()]
)

# -----------------------
# INSTALLED APPS
# -----------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'category',
    'accounts',
    'store',
    'carts',
    'orders',
    'b2b',
]

# -----------------------
# MIDDLEWARE
# -----------------------
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'greatkart.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'category.context_processors.menu_links',
                'carts.context_processors.counter',
                'b2b.context_processors.b2b_lang',
            ],
        },
    },
]

WSGI_APPLICATION = 'greatkart.wsgi.application'
AUTH_USER_MODEL = 'accounts.Account'

# -----------------------
# DATABASE (NEON DB)
# -----------------------
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.postgresql',
#         'NAME': get_config('DB_NAME', default='neondb'),
#         'USER': get_config('DB_USER', default='neondb_owner'),
#         'PASSWORD': get_config('DB_PASSWORD', default=''),
#         'HOST': get_config('DB_HOST', default=''),
#         'PORT': get_config('DB_PORT', default=5432, cast=int),
#         'OPTIONS': {'sslmode': 'require'},
#     }
# }
# settings.py içindeki DATABASES kısmını tamamen sil ve bunu yapıştır
# settings.py içindeki veritabanı bölümünü bununla değiştir abi
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'neondb',
        'USER': 'neondb_owner',
        'PASSWORD': 'npg_mniq6JDNf7YH',
        'HOST': 'ep-wild-bird-agyp5w1u-pooler.c-2.eu-central-1.aws.neon.tech',
        'PORT': 5432,
        'OPTIONS': {
            'sslmode': 'require',
        },
    }
}
# -----------------------
# STATIC & MEDIA (AWS S3)
# -----------------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

AWS_ACCESS_KEY_ID = get_config('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = get_config('AWS_SECRET_ACCESS_KEY')
AWS_STORAGE_BUCKET_NAME = get_config('AWS_STORAGE_BUCKET_NAME')
AWS_S3_REGION_NAME = get_config('AWS_S3_REGION_NAME', default='eu-north-1')

MEDIA_ROOT = BASE_DIR / 'media'

# Django 5.1 ignores DEFAULT_FILE_STORAGE; STORAGES is the setting that counts.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
MEDIA_URL = '/media/'

TESTING = 'test' in sys.argv  # `manage.py test` must never write to a real bucket
USE_S3 = bool(AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY and AWS_STORAGE_BUCKET_NAME) and not TESTING
if USE_S3:
    AWS_S3_SIGNATURE_VERSION = 's3v4'
    # Regional endpoint: signed URLs must use the bucket's own regional host (global endpoint redirects break signatures).
    AWS_S3_ENDPOINT_URL = f'https://s3.{AWS_S3_REGION_NAME}.amazonaws.com'
    AWS_S3_ADDRESSING_STYLE = 'virtual'
    AWS_S3_FILE_OVERWRITE = False        # never overwrite an existing key
    AWS_DEFAULT_ACL = None               # no per-object ACLs (works with "ACLs disabled" buckets)
    AWS_QUERYSTRING_EXPIRE = 3600        # signed (private) links live 1 hour
    AWS_PRIVATE_PREFIXES = ('b2b/',)     # RFQ attachments + company documents stay private
    STORAGES['default'] = {'BACKEND': 'greatkart.storage.MediaS3Storage'}
    MEDIA_URL = f'https://{AWS_STORAGE_BUCKET_NAME}.s3.{AWS_S3_REGION_NAME}.amazonaws.com/'
elif not TESTING and any([AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_STORAGE_BUCKET_NAME]):
    print('WARNING: partial AWS S3 config (need AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and '
          'AWS_STORAGE_BUCKET_NAME) - using local file storage.', file=sys.stderr)

# -----------------------
# EMAIL SETTINGS
# -----------------------
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = get_config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = get_config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = get_config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_HOST_USER = get_config('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = get_config('EMAIL_HOST_PASSWORD')
EMAIL_TIMEOUT = get_config('EMAIL_TIMEOUT', default=10, cast=int)  # never hang a web request on SMTP
DEFAULT_FROM_EMAIL = get_config('DEFAULT_FROM_EMAIL', default=EMAIL_HOST_USER) or 'webmaster@localhost'
SERVER_EMAIL = DEFAULT_FROM_EMAIL  # sender used for admin mails (Django default root@localhost is rejected by SMTP)

# Admin notifications. ADMINS env: comma-separated addresses, e.g. "a@x.com,b@y.com".
_admin_emails = [e.strip() for e in (get_config('ADMINS', default='') or '').split(',') if e.strip()]
ADMINS = [('Admin', e) for e in _admin_emails]
# New-RFQ recipients: RFQ_NOTIFY_EMAILS env, else ADMINS, else the sending mailbox itself.
RFQ_NOTIFY_EMAILS = (
    [e.strip() for e in (get_config('RFQ_NOTIFY_EMAILS', default='') or '').split(',') if e.strip()]
    or _admin_emails
    or ([EMAIL_HOST_USER] if EMAIL_HOST_USER else [])
)

# -----------------------
# OTHER SETTINGS
# -----------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Europe/Istanbul'
USE_I18N = True
USE_L10N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_AGE = 86400
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
