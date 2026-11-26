"""Données communes à toutes les pages : cloche de notifications."""

from .models import NotificationCandidature, NotificationEntreprise


def notifications(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {}

    profil = getattr(utilisateur, "profil_entreprise", None) if hasattr(utilisateur, "profil_entreprise") else None
    if profil is not None:
        liste = NotificationEntreprise.objects.filter(entreprise=profil)
        espace = "entreprise"
    else:
        profil = getattr(utilisateur, "profil_etudiant", None) if hasattr(utilisateur, "profil_etudiant") else None
        if profil is None:
            return {}
        liste = NotificationCandidature.objects.filter(etudiant=profil)
        espace = "etudiant"

    recentes = list(liste.select_related("candidature", "candidature__offre")[:5])
    return {
        "cloche": {
            "espace": espace,
            "non_lues": liste.filter(lu=False).count(),
            "recentes": recentes,
        }
    }
