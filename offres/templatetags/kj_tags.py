from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_page(context, numero):
    """Adresse de la page courante avec le numéro de page remplacé (filtres conservés)."""
    parametres = context["request"].GET.copy()
    parametres["page"] = numero
    return "?" + parametres.urlencode()


@register.filter
def depuis(date):
    """« À l'instant » ou « Il y a 5 minutes » (une seule unité)."""
    from datetime import timedelta
    from django.utils import timezone
    from django.utils.timesince import timesince

    if timezone.now() - date < timedelta(minutes=1):
        return "À l'instant"
    return "Il y a " + timesince(date).split(",")[0].replace("\xa0", " ")


@register.filter
def teinte_nom(texte):
    """Teinte stable (0-359) calculée à partir d'un nom, pour colorer les pastilles."""
    valeur = 7
    for c in str(texte):
        valeur = (valeur * 31 + ord(c)) % 100003
    return (valeur * 137) % 360


@register.filter
def teinte_nom(nom):
    """Teinte (0-359) stable à partir d'un nom, pour la pastille colorée."""
    valeur = 7
    for c in str(nom):
        valeur = (valeur * 31 + ord(c)) % 100003
    return (valeur * 137) % 360


@register.filter
def initiales_nom(nom):
    """Deux initiales d'un nom complet (ex. « Fatou Ndiaye » -> « FN »)."""
    morceaux = str(nom).split()
    return "".join(m[0] for m in morceaux[:2]).upper() or "?"
