# ============================================================
# IMPORTATION DES OUTILS
# ============================================================

from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from . import courriels
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.http import Http404, FileResponse, HttpResponse
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import IntegrityError, transaction
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import securite

# Importer les formulaires utilisés dans les vues.
from .forms import (
    ContactForm,
    InscriptionEtudiantForm,
    InscriptionEntrepriseForm,
    CandidatureForm,
    LOCALITES_PAR_REGION,
    OffreForm,
    ProfilEtudiantForm,
    ProfilEntrepriseForm,
)

# Importer les modèles utilisés dans les vues.
from .models import (
    Offre,
    Candidature,
    ProfilEtudiant,
    ProfilEntreprise,
    NotificationCandidature,
    NotificationEntreprise,
)


def robots_txt(request):
    contenu = """User-agent: *
Allow: /
Disallow: /admin/
Disallow: /connexion/
Disallow: /inscription/
Disallow: /inscription-entreprise/
Disallow: /deconnexion/
Disallow: /gestion/
Disallow: /mes-candidatures/
Disallow: /mon-profil/
Disallow: /tableau-bord-entreprise/
Disallow: /publier-offre/
Disallow: /entreprise/
Disallow: /candidature/
Disallow: /notification/
Disallow: /notifications/
Disallow: /offre/*/postuler/
Disallow: /mot-de-passe-oublie/
Disallow: /mot-de-passe/reinitialiser/
Disallow: /mot-de-passe/termine/

Sitemap: https://kaayjob-render.onrender.com/sitemap.xml
"""
    return HttpResponse(contenu, content_type="text/plain; charset=utf-8")


# ============================================================
# PARTIE 1 : RECHERCHE D'EMPLOI ET DE STAGE
# ============================================================

def rechercher_offres(request):

    mot_cle = request.GET.get('q', '').strip()
    type_contrat = request.GET.get('type', '').strip()
    localisation = request.GET.get('lieu', '').strip()
    secteur = request.GET.get('secteur', '').strip()
    avant = request.GET.get('avant', '').strip()
    voir_tout = request.GET.get('tous') == '1'

    # Offres publiées (ouvertes) et non expirées : ce sont les seules visibles.
    offres_publiques = Offre.objects.filter(
        statut='ouverte',
        date_limite__gte=timezone.localdate(),
    ).select_related('profil_entreprise')

    offres = offres_publiques

    # Rechercher dans le titre, l'entreprise, la description et le lieu.
    if mot_cle:
     offres = offres.filter(
        Q(titre__icontains=mot_cle)
        | Q(entreprise__icontains=mot_cle)
        | Q(description__icontains=mot_cle)
        | Q(localisation__icontains=mot_cle)
    )

    # Filtrer par type de contrat (emploi, stage, alternance).
    types_valides = dict(Offre.TYPE_CHOIX)
    if type_contrat not in types_valides:
        type_contrat = ''
    if type_contrat:
        offres = offres.filter(type_contrat=type_contrat)

    # Filtrer par localisation.
    if localisation:
        offres = offres.filter(localisation__iexact=localisation)

    # Filtrer par secteur d'activité de l'entreprise.
    secteurs_valides = dict(ProfilEntreprise.SECTEURS_ACTIVITE)
    if secteur not in secteurs_valides:
        secteur = ''
    if secteur:
        offres = offres.filter(profil_entreprise__secteur=secteur)

    # Filtrer par date limite : offres qui se terminent au plus tard à cette date.
    date_avant = parse_date(avant) if avant else None
    if date_avant:
        offres = offres.filter(date_limite__lte=date_avant)
    else:
        avant = ''

    filtre_actif = bool(mot_cle or type_contrat or localisation or secteur or avant)

    offres = offres.order_by('-date_creation')
    total_offres = offres.count()

    # Sans filtre, on montre les offres les plus récentes (liste complète sur demande).
    limite = 8
    liste_reduite = not filtre_actif and not voir_tout and total_offres > limite
    page_obj = None
    if liste_reduite:
        offres = offres[:limite]
    else:
        # Liste complète ou filtrée : 12 offres par page.
        page_obj = Paginator(offres, 12).get_page(request.GET.get('page'))
        offres = page_obj.object_list

    localisations = (
        offres_publiques
        .exclude(localisation='')
        .order_by('localisation')
        .values_list('localisation', flat=True)
        .distinct()
    )

    # Secteurs ayant des offres publiées : raccourcis affichés dans l'accueil.
    libelles_secteurs = dict(ProfilEntreprise.SECTEURS_ACTIVITE)
    secteurs_populaires = [
        {
            'valeur': ligne['profil_entreprise__secteur'],
            'libelle': libelles_secteurs[ligne['profil_entreprise__secteur']],
            'nb': ligne['nb'],
        }
        for ligne in (
            offres_publiques
            .filter(profil_entreprise__secteur__in=list(libelles_secteurs))
            .values('profil_entreprise__secteur')
            .annotate(nb=Count('id'))
            .order_by('-nb', 'profil_entreprise__secteur')[:8]
        )
    ]

    return render(
        request,
        'offres/recherche.html',
        {
            'offres': offres,
            'page_obj': page_obj,
            'secteurs_populaires': secteurs_populaires,
            'contact_form': ContactForm(),
            'contact_email': settings.CONTACT_EMAIL,
            'mot_cle': mot_cle,
            'type_contrat': type_contrat,
            'localisation': localisation,
            'secteur': secteur,
            'secteurs': ProfilEntreprise.SECTEURS_ACTIVITE,
            'avant': avant,
            'types_contrat': Offre.TYPE_CHOIX,
            'localisations': localisations,
            'filtre_actif': filtre_actif,
            'liste_reduite': liste_reduite,
            'total_offres': total_offres,
            # Chiffres réels de la plateforme affichés dans l'accueil.
            'stat_offres': offres_publiques.count(),
            'stat_entreprises': ProfilEntreprise.objects.count(),
            'stat_candidats': ProfilEtudiant.objects.count(),
        }
    )


# ============================================================
# PARTIE 2 : DÉTAILS D'UNE OFFRE
# ============================================================

def detail_offre(request, offre_id):

    # Une offre non publiée ne doit pas être accessible par son URL publique.
    # Son entreprise propriétaire et le personnel peuvent toutefois la consulter.
    offre = get_object_or_404(Offre, id=offre_id)
    est_proprietaire = (
        request.user.is_authenticated
        and offre.profil_entreprise_id is not None
        and hasattr(request.user, "profil_entreprise")
        and request.user.profil_entreprise.pk == offre.profil_entreprise_id
    )
    if not offre.est_publique() and not (request.user.is_staff or est_proprietaire):
        raise Http404("Cette offre n'est pas disponible.")

    # Vérifier si l'offre est encore disponible.
    offre_active = (
        offre.statut == 'ouverte'
        and offre.date_limite >= timezone.localdate()
    )

    profil_etudiant = None
    deja_postule = False

    # Vérifier si l'utilisateur est connecté.
    if request.user.is_authenticated:

        try:
            profil_etudiant = request.user.profil_etudiant

        except ProfilEtudiant.DoesNotExist:
            pass

        # Vérifier si l'étudiant a déjà postulé.
        if profil_etudiant:
            deja_postule = Candidature.objects.filter(
                etudiant=profil_etudiant,
                offre=offre,
            ).exists()

    # Autres offres publiées : même entreprise ou même type de contrat.
    similaires = list(
        Offre.objects.filter(
            statut='ouverte',
            date_limite__gte=timezone.localdate(),
        )
        .exclude(pk=offre.pk)
        .filter(Q(profil_entreprise_id=offre.profil_entreprise_id) | Q(type_contrat=offre.type_contrat))
        .select_related('profil_entreprise')
        .order_by('-date_creation')[:3]
    )

    return render(
        request,
        'offres/detail_offre.html',
        {
            'similaires': similaires,
            'offre': offre,
            'offre_active': offre_active,
            'deja_postule': deja_postule,
            'peut_postuler': (
                offre_active
                and profil_etudiant is not None
                and not deja_postule
            ),
        }
    )


# ============================================================
# PARTIE 3 : INSCRIPTION DES ÉTUDIANTS
# ============================================================

def inscription(request):

    # Traiter les informations lorsque le formulaire est envoyé.
    if request.method == 'POST':

        form = InscriptionEtudiantForm(request.POST)

        if form.is_valid():

            # Créer le compte étudiant.
            utilisateur = form.save()

            messages.success(
                request,
                "Votre compte étudiant a été créé avec succès."
            )

            # Connecter automatiquement l'étudiant.
            login(request, utilisateur)

            return redirect('rechercher_offres')

    else:
        # Afficher un formulaire vide.
        form = InscriptionEtudiantForm()

    return render(
        request,
        'offres/inscription.html',
        {'form': form}
    )


# ============================================================
# PARTIE 4 : MODIFICATION DU PROFIL ÉTUDIANT
# ============================================================

@login_required
def modifier_profil_etudiant(request):

    # Récupérer le profil de l'étudiant connecté.
    try:
        profil = request.user.profil_etudiant

    except ProfilEtudiant.DoesNotExist:

        messages.error(
            request,
            "Cette page est réservée aux étudiants."
        )

        return redirect("rechercher_offres")

    # Traiter les informations envoyées par le formulaire.
    if request.method == "POST":

        form = ProfilEtudiantForm(
            request.POST,
            request.FILES,
            instance=profil
        )

        # Vérifier les données avant l'enregistrement.
        if form.is_valid():

            # Enregistrer les modifications du profil.
            profil = form.save()

            # Synchroniser l'adresse e-mail du compte utilisateur.
            utilisateur = request.user
            utilisateur.email = profil.email
            utilisateur.save(update_fields=["email"])

            messages.success(
                request,
                "Votre profil a été modifié avec succès."
            )

            return redirect("modifier_profil_etudiant")

    else:
        # Afficher le formulaire avec les informations actuelles.
        form = ProfilEtudiantForm(instance=profil)

    # Afficher la page de modification du profil.
    return render(
        request,
        "offres/profil_etudiant.html",
        {
            "form": form,
            "profil": profil,
        }
    )


# ============================================================
# PARTIE 5 : INSCRIPTION DES ENTREPRISES
# ============================================================

def inscription_entreprise(request):

    # Traiter les données lorsque le formulaire est envoyé.
    if request.method == 'POST':

        form = InscriptionEntrepriseForm(request.POST)

        if form.is_valid():

            # Créer le compte utilisateur et le profil entreprise.
            utilisateur = form.save()

            # Connecter automatiquement l'entreprise.
            login(request, utilisateur)

            messages.success(
                request,
                "Votre compte entreprise a été créé avec succès."
            )

            return redirect('tableau_bord_entreprise')

    else:
        # Afficher un formulaire vide.
        form = InscriptionEntrepriseForm()

    return render(
        request,
        'offres/inscription_entreprise.html',
        {'form': form}
    )


# ============================================================
# PARTIE 6 : CONNEXION DES UTILISATEURS
# ============================================================

def _page_suivante(request):
    """Adresse « next » demandée, si elle est sûre (même site), sinon chaîne vide."""
    suivant = request.POST.get("next") or request.GET.get("next") or ""
    if suivant and url_has_allowed_host_and_scheme(
        suivant,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return suivant
    return ""


def connexion(request):

    suivant = _page_suivante(request)

    # Traiter les informations lorsque le formulaire est envoyé.
    if request.method == 'POST':

        identifiant = request.POST.get('username', '')

        # Trop d'échecs récents : on bloque temporairement les nouvelles tentatives.
        if securite.trop_de_tentatives(
            request, 'login', settings.LOGIN_MAX_TENTATIVES, identifiant
        ):
            messages.error(
                request,
                "Trop de tentatives de connexion. Patientez quelques minutes avant de réessayer."
            )
            return render(
                request,
                'offres/connexion.html',
                {'form': AuthenticationForm(request), 'next': suivant},
                status=429,
            )

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            # Récupérer et connecter l'utilisateur.
            utilisateur = form.get_user()
            login(request, utilisateur)
            securite.reinitialiser(request, 'login', identifiant)

            # Retourner à la page demandée avant la connexion, si elle est sûre.
            if suivant:
                messages.success(request, "Connexion réussie.")
                return redirect(suivant)

            # Rediriger les entreprises vers leur tableau de bord.
            if hasattr(utilisateur, 'profil_entreprise'):

                messages.success(
                    request,
                    "Connexion réussie. Bienvenue dans votre espace entreprise."
                )

                return redirect('tableau_bord_entreprise')

            # Rediriger les étudiants vers la recherche des offres.
            if hasattr(utilisateur, 'profil_etudiant'):

                messages.success(
                    request,
                    "Connexion réussie. Bienvenue sur votre espace candidat."
                )

                return redirect('rechercher_offres')

            # Rediriger le personnel vers l'administration du site.
            if utilisateur.is_staff:

                messages.success(
                    request,
                    "Connexion réussie. Bienvenue dans l'administration."
                )

                return redirect('gestion_tableau_bord')

            messages.warning(
                request,
                "Aucun profil Kaay Job n'est associé à ce compte."
            )

            return redirect('rechercher_offres')

        securite.enregistrer_tentative(
            request, 'login', settings.LOGIN_DELAI_SECONDES, identifiant
        )

    else:
        form = AuthenticationForm(request)

    return render(
        request,
        'offres/connexion.html',
        {'form': form, 'next': suivant}
    )


# ============================================================
# PARTIE 7 : DÉCONNEXION
# ============================================================

@require_POST
def deconnexion(request):

    # Autoriser la déconnexion uniquement par une requête POST.
    if request.method == 'POST':

        logout(request)

        messages.success(
            request,
            "Vous avez été déconnecté de votre compte en toute sécurité."
        )

        return redirect('connexion')

    return redirect('rechercher_offres')


# ============================================================
# PARTIE 8 : CANDIDATURE DES ÉTUDIANTS
# ============================================================

@login_required
def postuler(request, offre_id):

    # Récupérer une offre ouverte et non expirée.
    offre = get_object_or_404(
        Offre,
        id=offre_id,
        statut='ouverte',
        date_limite__gte=timezone.localdate(),
    )

    # Récupérer le profil étudiant.
    try:
        profil = request.user.profil_etudiant

    except ProfilEtudiant.DoesNotExist:

        messages.error(
            request,
            "Aucun profil étudiant n'est associé à ce compte."
        )

        return redirect('detail_offre', offre_id=offre.id)

    # Empêcher les candidatures en double.
    deja_postule = profil.a_postule(offre)

    if deja_postule:

        messages.warning(
            request,
            "Vous avez déjà postulé à cette offre. Une seule candidature est autorisée par offre."
        )

        return redirect('detail_offre', offre_id=offre.id)

    # Traiter le formulaire et le fichier CV.
    if request.method == 'POST':

        form = CandidatureForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            # Préparer la candidature avant son enregistrement.
            candidature = form.save(commit=False)

            # Associer la candidature à l'étudiant et à l'offre.
            candidature.etudiant = profil
            candidature.offre = offre

            # Enregistrer la candidature. Un double clic (deux envois simultanés)
            # est arrêté par la contrainte d'unicité de la base de données.
            try:
                with transaction.atomic():
                    candidature.save()
            except IntegrityError:
                messages.warning(
                    request,
                    "Vous avez déjà postulé à cette offre. Une seule candidature est autorisée par offre."
                )
                return redirect('detail_offre', offre_id=offre.id)

            if offre.profil_entreprise_id:
                NotificationEntreprise.objects.create(
                    entreprise=offre.profil_entreprise,
                    candidature=candidature,
                    message=(
                        f"{profil.nom_complet} a postulé à l'offre "
                        f"« {offre.titre} »."
                    ),
                )
                courriels.nouvelle_candidature(candidature)

            messages.success(
                request,
                "Votre candidature a été envoyée avec succès !"
            )

            return redirect('detail_offre', offre_id=offre.id)

    else:
        form = CandidatureForm()

    return render(
        request,
        'offres/postuler.html',
        {
            'form': form,
            'offre': offre,
        }
    )


# ============================================================
# PARTIE 9 : MES CANDIDATURES
# ============================================================

@login_required
def mes_candidatures(request):

    # Récupérer le profil de l'étudiant connecté.
    try:
        profil = request.user.profil_etudiant

    except ProfilEtudiant.DoesNotExist:

        messages.error(
            request,
            "Aucun profil étudiant n'est associé à ce compte."
        )

        return redirect('rechercher_offres')

    # Récupérer toutes les candidatures de l'étudiant.
    candidatures = Candidature.objects.filter(
        etudiant=profil
    ).select_related('offre').order_by('-date_candidature')

    # Récupérer les notifications de l'étudiant.
    toutes_notifications = NotificationCandidature.objects.filter(etudiant=profil)

    # Compter les notifications non lues, puis garder les 20 plus récentes.
    notifications_non_lues = toutes_notifications.filter(lu=False).count()
    notifications = toutes_notifications.select_related(
        'candidature', 'candidature__offre'
    )[:20]

    # Calculer les statistiques des candidatures.
    total_candidatures = candidatures.count()

    # Candidatures encore sans décision : soumises ou en cours d'étude.
    candidatures_attente = candidatures.filter(
        statut__in=['en_attente', 'en_cours']
    ).count()

    candidatures_acceptees = candidatures.filter(
        statut='acceptee'
    ).count()

    candidatures_refusees = candidatures.filter(
        statut='refusee'
    ).count()

    return render(
        request,
        'offres/mes_candidatures.html',
        {
            'candidatures': candidatures,
            'notifications': notifications,
            'notifications_non_lues': notifications_non_lues,
            'total_candidatures': total_candidatures,
            'candidatures_attente': candidatures_attente,
            'candidatures_acceptees': candidatures_acceptees,
            'candidatures_refusees': candidatures_refusees,
        }
    )


# ============================================================
# PARTIE 10 : PUBLICATION D'UNE OFFRE
# ============================================================

@login_required
def publier_offre(request):

    # Vérifier que l'utilisateur connecté possède un profil entreprise.
    try:
        profil = request.user.profil_entreprise

    except ProfilEntreprise.DoesNotExist:

        messages.error(
            request,
            "Cette fonctionnalité est réservée aux comptes entreprise."
        )

        return redirect("rechercher_offres")

    # Traiter le formulaire lorsque l'entreprise l'envoie.
    if request.method == "POST":

        form = OffreForm(request.POST)

        if form.is_valid():

            # Préparer l'offre sans l'enregistrer immédiatement.
            offre = form.save(commit=False)

            # Enregistrer le nom de l'entreprise.
            offre.entreprise = profil.nom

            # Relier l'offre au profil de l'entreprise connectée.
            offre.profil_entreprise = profil

            # Publier immédiatement l'offre sur la plateforme.
            offre.statut = "ouverte"

            # Enregistrer l'offre dans la base de données.
            offre.save()

            messages.success(
                request,
                "Votre offre a été publiée avec succès."
            )

            return redirect("tableau_bord_entreprise")

    else:
        form = OffreForm()

    return render(
        request,
        "offres/publier_offre.html",
        {
            "form": form,
            "localites_par_region": LOCALITES_PAR_REGION,
        }
    )


# ============================================================
# PARTIE 11 : TABLEAU DE BORD ENTREPRISE
# ============================================================

@login_required
def tableau_bord_entreprise(request):

    # Récupérer le profil de l'entreprise connectée.
    try:
        profil = request.user.profil_entreprise

    except ProfilEntreprise.DoesNotExist:

        messages.error(
            request,
            "Cet espace est réservé aux comptes entreprise."
        )

        return redirect("rechercher_offres")

    # Récupérer uniquement les offres liées à cette entreprise.
    offres = Offre.objects.filter(
        profil_entreprise=profil
    ).annotate(
        nombre_candidatures=Count("candidatures"),
        nombre_a_traiter=Count("candidatures", filter=Q(candidatures__statut="en_attente")),
    ).order_by("-date_creation")

    # Compter toutes les candidatures reçues par cette entreprise.
    candidatures_entreprise = Candidature.objects.filter(
        offre__profil_entreprise=profil
    )
    # Un seul calcul groupé pour tous les compteurs.
    chiffres = candidatures_entreprise.aggregate(
        total=Count("id"),
        en_attente=Count("id", filter=Q(statut="en_attente")),
        en_cours=Count("id", filter=Q(statut="en_cours")),
        acceptees=Count("id", filter=Q(statut="acceptee")),
        refusees=Count("id", filter=Q(statut="refusee")),
    )
    nombre_candidatures = chiffres["total"]
    candidatures_en_attente = chiffres["en_attente"]
    candidatures_en_cours = chiffres["en_cours"]
    candidatures_acceptees = chiffres["acceptees"]
    candidatures_refusees = chiffres["refusees"]
    # Candidatures nécessitant encore un suivi (en attente ou en cours).
    a_traiter = candidatures_entreprise.filter(
        statut__in=("en_attente", "en_cours")
    ).select_related(
        "etudiant", "offre"
    ).order_by("-date_candidature")[:8]
    total = nombre_candidatures or 1
    pipeline = [
        {"cle": "en_attente", "libelle": "Soumises", "n": candidatures_en_attente},
        {"cle": "en_cours", "libelle": "En cours d'étude", "n": candidatures_en_cours},
        {"cle": "acceptee", "libelle": "Acceptées", "n": candidatures_acceptees},
        {"cle": "refusee", "libelle": "Refusées", "n": candidatures_refusees},
    ]
    for etape in pipeline:
        etape["pct"] = round(etape["n"] * 100 / total)
    date_jour = timezone.localdate()
    offres_actives = sum(
        1 for o in offres if o.statut == "ouverte" and o.date_limite >= date_jour
    )
    taux_acceptation = round(candidatures_acceptees * 100 / total) if nombre_candidatures else 0
    toutes_notifications = NotificationEntreprise.objects.filter(entreprise=profil)
    notifications_non_lues = toutes_notifications.filter(lu=False).count()
    # Seules les 20 plus récentes sont affichées.
    notifications = toutes_notifications.select_related(
        "candidature",
        "candidature__offre",
        "candidature__etudiant",
    )[:20]

    # Afficher le tableau de bord.
    return render(
        request,
        "offres/tableau_bord_entreprise.html",
        {
            "profil": profil,
            "offres": offres,
            "nombre_candidatures": nombre_candidatures,
            "candidatures_en_attente": candidatures_en_attente,
            "candidatures_en_cours": candidatures_en_cours,
            "candidatures_acceptees": candidatures_acceptees,
            "candidatures_refusees": candidatures_refusees,
            "notifications": notifications,
            "notifications_non_lues": notifications_non_lues,
            "date_aujourdhui": timezone.localdate(),
            "a_traiter": a_traiter,
            "decisions": [
                ("acceptee", "Accepter", "bi-check-lg", "ed-dec-ok"),
                ("en_cours", "À l'étude", "bi-search", "ed-dec-study"),
                ("refusee", "Refuser", "bi-x-lg", "ed-dec-no"),
            ],
            "pipeline": pipeline,
            "offres_actives": offres_actives,
            "taux_acceptation": taux_acceptation,
        }
    )


# ============================================================
# PARTIE 11 BIS : MODIFIER OU CLÔTURER UNE OFFRE
# ============================================================

def _profil_entreprise_ou_redirection(request):
    """Retourne le profil entreprise de l'utilisateur, ou None s'il n'en a pas."""
    try:
        return request.user.profil_entreprise
    except ProfilEntreprise.DoesNotExist:
        messages.error(
            request,
            "Cet espace est réservé aux comptes entreprise."
        )
        return None


@login_required
def modifier_offre(request, offre_id):

    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    # Une entreprise ne peut modifier que ses propres offres.
    offre = get_object_or_404(
        Offre,
        id=offre_id,
        profil_entreprise=profil
    )

    if request.method == "POST":

        form = OffreForm(request.POST, instance=offre)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "L'offre a été modifiée avec succès."
            )

            return redirect("tableau_bord_entreprise")

    else:
        form = OffreForm(instance=offre)

    return render(
        request,
        "offres/publier_offre.html",
        {
            "form": form,
            "offre": offre,
            "mode_edition": True,
            "localites_par_region": LOCALITES_PAR_REGION,
        }
    )


@login_required
@require_POST
def cloturer_offre(request, offre_id):

    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    offre = get_object_or_404(
        Offre,
        id=offre_id,
        profil_entreprise=profil
    )

    # La clôture se fait uniquement par un formulaire POST.
    if request.method == "POST":

        if not offre.cloturer():
            messages.info(request, "Cette offre est déjà clôturée.")
        else:
            messages.success(
                request,
                f"L'offre « {offre.titre} » a été clôturée."
            )

    return redirect("tableau_bord_entreprise")


@login_required
@require_POST
def supprimer_offre(request, offre_id):
    """Supprime définitivement une offre appartenant à l'entreprise connectée."""
    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    offre = get_object_or_404(
        Offre,
        id=offre_id,
        profil_entreprise=profil,
    )
    titre = offre.titre
    offre.delete()
    messages.success(request, f"L'offre « {titre} » a été supprimée.")
    return redirect("tableau_bord_entreprise")


# ============================================================
# PARTIE 12 : CANDIDATURES REÇUES PAR UNE ENTREPRISE
# ============================================================

@login_required
def candidatures_offre(request, offre_id):

    # Vérifier que l'utilisateur possède un profil entreprise.
    try:
        profil = request.user.profil_entreprise

    except ProfilEntreprise.DoesNotExist:

        messages.error(
            request,
            "Accès réservé aux entreprises."
        )

        return redirect("rechercher_offres")

    # Récupérer uniquement une offre appartenant à cette entreprise.
    offre = get_object_or_404(
        Offre,
        id=offre_id,
        profil_entreprise=profil
    )

    # Récupérer les candidatures reçues pour cette offre.
    candidatures = Candidature.objects.filter(
        offre=offre
    ).select_related("etudiant")

    return render(
        request,
        "offres/candidatures_offre.html",
        {
            "profil": profil,
            "offre": offre,
            "candidatures": candidatures,
            "statuts": Candidature.STATUT_CHOIX,
        }
    )


# ============================================================
# PARTIE 12 BIS : TOUTES LES CANDIDATURES, RÉOUVERTURE, PROFIL ENTREPRISE
# ============================================================

@login_required
def candidatures_entreprise(request):
    """Toutes les candidatures reçues par l'entreprise, filtrables et paginées."""
    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    statut = request.GET.get("statut", "")
    offre_id = request.GET.get("offre", "")

    de_lentreprise = Candidature.objects.filter(offre__profil_entreprise=profil)

    # Compteurs par statut (un seul calcul), avant application des filtres.
    chiffres = de_lentreprise.aggregate(
        total=Count("id"),
        en_attente=Count("id", filter=Q(statut="en_attente")),
        en_cours=Count("id", filter=Q(statut="en_cours")),
        acceptee=Count("id", filter=Q(statut="acceptee")),
        refusee=Count("id", filter=Q(statut="refusee")),
    )

    liste = de_lentreprise.select_related("etudiant", "offre")

    if statut in dict(Candidature.STATUT_CHOIX):
        liste = liste.filter(statut=statut)
    else:
        statut = ""

    mes_offres = Offre.objects.filter(profil_entreprise=profil).order_by("-date_creation")
    if offre_id.isdigit() and mes_offres.filter(pk=int(offre_id)).exists():
        liste = liste.filter(offre_id=int(offre_id))
    else:
        offre_id = ""

    recherche = request.GET.get("q", "").strip()[:80]
    if recherche:
        liste = liste.filter(
            Q(etudiant__nom_complet__icontains=recherche)
            | Q(etudiant__email__icontains=recherche)
            | Q(offre__titre__icontains=recherche)
        )

    tri = request.GET.get("tri", "recentes")
    liste = liste.order_by("date_candidature" if tri == "anciennes" else "-date_candidature")

    nb_resultats = liste.count()
    page = Paginator(liste, 15).get_page(request.GET.get("page"))

    return render(request, "offres/candidatures_entreprise.html", {
        "profil": profil,
        "q": recherche,
        "tri": tri,
        "nb_resultats": nb_resultats,
        "page_obj": page,
        "candidatures": page.object_list,
        "statut": statut,
        "offre_id": offre_id,
        "mes_offres": mes_offres,
        "chiffres": chiffres,
        "statuts": Candidature.STATUT_CHOIX,
    })


@login_required
@require_POST
def rouvrir_offre(request, offre_id):
    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    offre = get_object_or_404(Offre, id=offre_id, profil_entreprise=profil)

    if offre.date_limite < timezone.localdate():
        messages.error(
            request,
            "La date limite de cette offre est dépassée. Modifiez la date limite pour la rouvrir."
        )
        return redirect("modifier_offre", offre_id=offre.id)

    if offre.rouvrir():
        messages.success(request, f"L'offre « {offre.titre} » est de nouveau publiée.")
    else:
        messages.info(request, "Cette offre est déjà publiée.")

    return redirect("tableau_bord_entreprise")


@login_required
def modifier_profil_entreprise(request):
    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")

    if request.method == "POST":
        form = ProfilEntrepriseForm(request.POST, instance=profil)
        if form.is_valid():
            with transaction.atomic():
                profil = form.save()
                # Garder le nom affiché sur les offres et l'e-mail du compte à jour.
                Offre.objects.filter(profil_entreprise=profil).update(entreprise=profil.nom)
                request.user.email = profil.email
                request.user.save(update_fields=["email"])
            messages.success(request, "Le profil de l'entreprise a été mis à jour.")
            return redirect("modifier_profil_entreprise")
    else:
        form = ProfilEntrepriseForm(instance=profil)

    return render(request, "offres/profil_entreprise.html", {"form": form, "profil": profil})


# ============================================================
# PARTIE 13 : MODIFICATION DU STATUT D'UNE CANDIDATURE
# ============================================================

@login_required
@require_POST
def modifier_statut_candidature(request, candidature_id):
    # Retour à la page d'origine (liste globale ou liste d'une offre) si l'adresse est sûre.
    retour = request.POST.get("retour", "")
    if not (retour and url_has_allowed_host_and_scheme(
        retour, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )):
        retour = ""


    # Vérifier que l'utilisateur possède un profil entreprise.
    try:
        profil = request.user.profil_entreprise

    except ProfilEntreprise.DoesNotExist:

        messages.error(
            request,
            "Accès réservé aux entreprises."
        )

        return redirect("rechercher_offres")

    # Vérifier que la candidature concerne une offre de cette entreprise.
    candidature = get_object_or_404(
        Candidature,
        id=candidature_id,
        offre__profil_entreprise=profil
    )

    # Autoriser uniquement les modifications envoyées par formulaire POST.
    if request.method == "POST":

        nouveau_statut = request.POST.get("statut")
        statuts_valides = dict(Candidature.STATUT_CHOIX)

        if nouveau_statut not in statuts_valides:

            messages.error(
                request,
                "Statut invalide."
            )

            return redirect(retour or reverse("candidatures_offre", args=[candidature.offre.id]))

        # La méthode du modèle change le statut et notifie l'étudiant.
        if candidature.changer_statut(nouveau_statut):

            messages.success(
                request,
                "Le statut a été modifié et l'étudiant a été notifié dans son espace."
            )

        else:

            messages.info(
                request,
                "Le statut n'a pas changé."
            )

    return redirect(retour or reverse("candidatures_offre", args=[candidature.offre.id]))


# ============================================================
# PARTIE 14 : MARQUER UNE NOTIFICATION COMME LUE
# ============================================================

@login_required
@require_POST
def marquer_notification_lue(request, notification_id):

    # Vérifier que l'utilisateur possède un profil étudiant.
    try:
        profil = request.user.profil_etudiant

    except ProfilEtudiant.DoesNotExist:

        messages.error(
            request,
            "Accès réservé aux étudiants."
        )

        return redirect("rechercher_offres")

    # Récupérer uniquement une notification appartenant à cet étudiant.
    notification = get_object_or_404(
        NotificationCandidature,
        id=notification_id,
        etudiant=profil
    )

    # Marquer la notification comme lue.
    notification.lu = True
    notification.save(update_fields=["lu"])

    messages.success(
        request,
        "Notification marquée comme lue."
    )

    return redirect(
        f"{reverse('mes_candidatures')}#c{notification.candidature_id}"
    )


@login_required
@require_POST
def marquer_notification_entreprise_lue(request, notification_id):
    try:
        profil = request.user.profil_entreprise
    except ProfilEntreprise.DoesNotExist:
        messages.error(request, "Accès réservé aux entreprises.")
        return redirect("rechercher_offres")

    notification = get_object_or_404(
        NotificationEntreprise,
        id=notification_id,
        entreprise=profil,
    )
    notification.lu = True
    notification.save(update_fields=["lu"])

    return redirect(
        f"{reverse('candidatures_offre', args=[notification.candidature.offre_id])}"
        f"#c{notification.candidature_id}"
    )

@login_required
@require_POST
def notifications_tout_lire(request):
    """Marque toutes les notifications de l'utilisateur comme lues."""
    if hasattr(request.user, "profil_entreprise"):
        NotificationEntreprise.objects.filter(
            entreprise=request.user.profil_entreprise, lu=False
        ).update(lu=True)
        destination = "tableau_bord_entreprise"
    elif hasattr(request.user, "profil_etudiant"):
        NotificationCandidature.objects.filter(
            etudiant=request.user.profil_etudiant, lu=False
        ).update(lu=True)
        destination = "mes_candidatures"
    else:
        return redirect("rechercher_offres")

    messages.success(request, "Toutes les notifications sont marquées comme lues.")
    return redirect(destination)


# ============================================================
# TÉLÉCHARGEMENT SÉCURISÉ DES CV
# ============================================================

@login_required
def telecharger_cv_candidature(request, candidature_id):
    # Le CV est réservé au candidat concerné, à son entreprise et au personnel.
    candidature = get_object_or_404(
        Candidature.objects.select_related(
            "etudiant", "offre", "offre__profil_entreprise"
        ),
        pk=candidature_id,
    )

    autorise = request.user.is_staff

    try:
        profil_etudiant = request.user.profil_etudiant
    except ProfilEtudiant.DoesNotExist:
        profil_etudiant = None

    try:
        profil_entreprise = request.user.profil_entreprise
    except ProfilEntreprise.DoesNotExist:
        profil_entreprise = None

    if profil_etudiant and candidature.etudiant_id == profil_etudiant.pk:
        autorise = True

    if profil_entreprise and candidature.offre.profil_entreprise_id == profil_entreprise.pk:
        autorise = True

    if not autorise:
        raise Http404("Ce document n'est pas accessible avec ce compte.")

    if not candidature.cv:
        raise Http404("Aucun CV n'est associé à cette candidature.")

    nom_fichier = Path(candidature.cv.name).name
    return FileResponse(
        candidature.cv.open("rb"),
        as_attachment=True,
        filename=nom_fichier,
        content_type="application/pdf",
    )



# ============================================================
# PAGES D'INFORMATION : À PROPOS ET CONTACT
# ============================================================

def contact(request):
    """Reçoit le formulaire de contact de l'accueil et le transmet par e-mail."""
    retour = f"{reverse('rechercher_offres')}#contact"
    if request.method != "POST":
        return redirect(retour)

    # Champ piège invisible : seuls les robots le remplissent.
    if request.POST.get("site_web"):
        messages.success(request, "Merci ! Votre message a bien été envoyé. Nous vous répondrons rapidement.")
        return redirect(retour)

    # Limitation : 5 messages par heure et par adresse IP.
    if securite.trop_de_tentatives(request, "contact", 5):
        messages.error(request, "Trop de messages envoyés. Réessayez dans une heure.")
        return redirect(retour)

    form = ContactForm(request.POST)
    # Compter aussi les tentatives invalides afin qu'elles ne puissent pas
    # contourner la limite en envoyant des formulaires mal remplis.
    securite.enregistrer_tentative(request, "contact", 3600)

    if not form.is_valid():
        messages.error(
            request,
            "Message non envoyé : renseignez votre nom, une adresse e-mail valide "
            "et un message d'au moins 10 caractères.",
        )
        return redirect(retour)

    donnees = form.cleaned_data
    sujet = dict(ContactForm.SUJETS)[donnees["sujet"]]
    corps = (
        f"Message de {donnees['nom']} <{donnees['email']}>\n"
        f"Sujet : {sujet}\n\n{donnees['message']}"
    )
    try:
        send_mail(
            subject=f"[Kaay Job] {sujet}",
            message=corps,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.CONTACT_EMAIL],
        )
    except Exception:
        messages.error(request, "Le message n'a pas pu être envoyé. Réessayez dans quelques instants.")
    else:
        messages.success(request, "Merci ! Votre message a bien été envoyé. Nous vous répondrons rapidement.")
    return redirect(retour)


# ============================================================
# PAGES D'ERREUR PERSONNALISÉES
# ============================================================

def erreur_404(request, exception=None):
    return render(request, "404.html", status=404)


def erreur_500(request):
    return render(request, "500.html", status=500)


@login_required
def exporter_candidatures(request, offre_id):
    """Exporte en CSV (ouvrable dans Excel) les candidatures d'une offre de l'entreprise."""
    import csv

    profil = _profil_entreprise_ou_redirection(request)
    if profil is None:
        return redirect("rechercher_offres")
    offre = get_object_or_404(Offre, id=offre_id, profil_entreprise=profil)

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="candidatures_offre_{offre.id}.csv"'
    reponse.write("\ufeff")  # BOM pour qu'Excel lise bien les accents
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(["Nom", "E-mail", "Téléphone", "Statut", "Date de candidature"])
    # Neutraliser les cellules susceptibles d'être interprétées comme des
    # formules par Excel/LibreOffice (CSV injection).
    def cellule_csv(valeur):
        texte = str(valeur or "")
        if texte.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "\t" + texte
        return texte

    for c in offre.candidatures.select_related("etudiant").order_by("-date_candidature"):
        ecrivain.writerow([
            cellule_csv(c.etudiant.nom_complet), cellule_csv(c.etudiant.email),
            cellule_csv(c.etudiant.telephone), cellule_csv(c.get_statut_display()),
            cellule_csv(c.date_candidature.strftime("%d/%m/%Y %H:%M")),
        ])
    return reponse
