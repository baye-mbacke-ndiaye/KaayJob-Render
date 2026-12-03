
"""
Django settings for config project.
Configuration locale et production pour Kaay Job.
"""

import os
from pathlib import Path
import dj_database_url

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent


# ============================================================
# SÉCURITÉ ET ENVIRONNEMENT
# ============================================================

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "cle-de-developpement-uniquement-a-remplacer-en-production",
)

_debug_env = os.environ.get("DJANGO_DEBUG")

if _debug_env is not None:
    DEBUG = _debug_env.lower() in ("1", "true", "yes")
else:
    DEBUG = "DJANGO_SECRET_KEY" not in os.environ


ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1"
    ).split(",")
    if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]


# ============================================================
# APPLICATIONS
# ============================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "offres",
    "django.contrib.sitemaps",
]


# ============================================================
# MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ============================================================
# URLS ET TEMPLATES
# ============================================================

ROOT_URLCONF = "config.urls"

LOGIN_URL = "connexion"

WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "offres.context_processors.notifications",
            ],
        },
    },
]


# ============================================================
# BASE DE DONNÉES
# PostgreSQL sur Render / SQLite en local
# ============================================================

if os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# ============================================================
# VALIDATION DES MOTS DE PASSE
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ============================================================
# LANGUE ET FUSEAU HORAIRE
# ============================================================

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Dakar"

USE_I18N = True
USE_TZ = True


# ============================================================
# FICHIERS STATIQUES
# ============================================================

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"


# ============================================================
# FICHIERS MÉDIAS ET CV
# ============================================================

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# ============================================================
# IDENTIFIANTS PAR DÉFAUT
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ============================================================
# CONFIGURATION DES E-MAILS
# ============================================================

EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
)

EMAIL_NOTIFICATIONS = os.environ.get(
    "DJANGO_EMAIL_NOTIFICATIONS", "1"
).lower() in ("1", "true", "yes")

CONTACT_EMAIL = os.environ.get(
    "DJANGO_CONTACT_EMAIL",
    "contact@kaayjob.example"
)

DEFAULT_FROM_EMAIL = os.environ.get(
    "DJANGO_FROM_EMAIL",
    "noreply@kaayjob.example"
)


# ============================================================
# SÉCURITÉ EN PRODUCTION
# ============================================================

if not DEBUG:

    if SECRET_KEY == "cle-de-developpement-uniquement-a-remplacer-en-production":
        raise RuntimeError(
            "Définissez DJANGO_SECRET_KEY avant le déploiement."
        )

    if not ALLOWED_HOSTS:
        raise RuntimeError(
            "Définissez DJANGO_ALLOWED_HOSTS avant le déploiement."
        )

    SECURE_SSL_REDIRECT = True

    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

    # Stockage des fichiers statiques avec WhiteNoise.
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage"
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        },
    }


# ============================================================
# PROTECTION HTTP
# ============================================================

SECURE_CONTENT_TYPE_NOSNIFF = True

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"

SECURE_REFERRER_POLICY = "same-origin"

X_FRAME_OPTIONS = "DENY"


# ============================================================
# LIMITATION DES TENTATIVES DE CONNEXION
# ============================================================

LOGIN_MAX_TENTATIVES = int(
    os.environ.get("DJANGO_LOGIN_MAX_TENTATIVES", "5")
)

LOGIN_DELAI_SECONDES = int(
    os.environ.get("DJANGO_LOGIN_DELAI_SECONDES", "300")
)
