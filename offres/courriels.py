"""Courriels de notification de Kaay Job.

Les envois ne doivent jamais bloquer l'application : en cas d'erreur du
serveur de messagerie, l'erreur est ignorée (les notifications du site
restent la source de vérité). Désactivable avec DJANGO_EMAIL_NOTIFICATIONS=0.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def envoyer(destinataire, sujet, corps):
    """Envoie un courriel simple. Retourne True si l'envoi a été tenté avec succès."""
    if not getattr(settings, "EMAIL_NOTIFICATIONS", True) or not destinataire:
        return False
    try:
        send_mail(
            subject=f"[Kaay Job] {sujet}",
            message=f"{corps}\n\n— L'équipe Kaay Job",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destinataire],
            fail_silently=False,
        )
        return True
    except Exception:  # noqa: BLE001 - la messagerie ne doit jamais casser une action
        logger.exception("Envoi de courriel impossible")
        return False


def statut_candidature(candidature, libelle):
    envoyer(
        candidature.etudiant.email,
        f"Votre candidature : {libelle}",
        f"Bonjour {candidature.etudiant.nom_complet},\n\n"
        f"Votre candidature pour l'offre « {candidature.offre.titre} » "
        f"est maintenant : {libelle}.\n"
        "Connectez-vous à Kaay Job pour suivre son évolution.",
    )


def nouvelle_candidature(candidature):
    entreprise = candidature.offre.profil_entreprise
    if entreprise is None:
        return
    envoyer(
        entreprise.email,
        "Nouvelle candidature reçue",
        f"Bonjour,\n\n{candidature.etudiant.nom_complet} a postulé à votre offre "
        f"« {candidature.offre.titre} ».\n"
        "Consultez la candidature depuis votre espace entreprise.",
    )
