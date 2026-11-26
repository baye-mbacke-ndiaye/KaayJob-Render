"""Limitation simple des tentatives (connexion, formulaire de contact).

Utilise le cache Django (mémoire locale par défaut). Pour plusieurs
serveurs, configurer un cache partagé (Redis, Memcached) dans settings.py.
"""

from django.core.cache import cache


def _cle(prefixe, request, identifiant=""):
    ip = request.META.get("REMOTE_ADDR", "?")
    return f"kj:{prefixe}:{ip}:{str(identifiant).strip().lower()[:80]}"


def trop_de_tentatives(request, prefixe, maximum, identifiant=""):
    """Vrai si le nombre d'échecs enregistrés atteint le maximum."""
    return cache.get(_cle(prefixe, request, identifiant), 0) >= maximum


def enregistrer_tentative(request, prefixe, delai, identifiant=""):
    """Compte une tentative (échec) pendant `delai` secondes."""
    cle = _cle(prefixe, request, identifiant)
    if cache.add(cle, 1, delai):
        return 1
    try:
        return cache.incr(cle)
    except ValueError:
        cache.set(cle, 1, delai)
        return 1


def reinitialiser(request, prefixe, identifiant=""):
    cache.delete(_cle(prefixe, request, identifiant))
