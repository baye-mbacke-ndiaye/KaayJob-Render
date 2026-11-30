
# Importe path pour définir les adresses des pages.
from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

# Importe les fonctions de l'application.
from . import views, views_gestion


# Déclare les adresses des pages de Kaay Job.
urlpatterns = [
    # Administration intégrée au site (réservée au personnel).
    path('gestion/', views_gestion.tableau_bord, name='gestion_tableau_bord'),
    path('gestion/offres/', views_gestion.offres, name='gestion_offres'),
    path('gestion/offres/<int:offre_id>/<str:action>/', views_gestion.offre_action, name='gestion_offre_action'),
    path('gestion/utilisateurs/', views_gestion.utilisateurs, name='gestion_utilisateurs'),
    path('gestion/utilisateurs/<int:utilisateur_id>/activer/', views_gestion.utilisateur_activer, name='gestion_utilisateur_activer'),
    path('gestion/utilisateurs/<int:utilisateur_id>/mot-de-passe/', views_gestion.utilisateur_mot_de_passe, name='gestion_utilisateur_mot_de_passe'),
    path('gestion/candidatures/', views_gestion.candidatures, name='gestion_candidatures'),
    path('gestion/historique/', views_gestion.historique, name='gestion_historique'),

    # Recherche des offres.
    path('', views.rechercher_offres, name='rechercher_offres'),

    # Pages d'information.
    path('contact/', views.contact, name='contact'),

    # Inscription et connexion des étudiants.
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),

    # Déconnexion.
    path('deconnexion/', views.deconnexion, name='deconnexion'),

    # Détails d'une offre.
    path(
        'offre/<int:offre_id>/',
        views.detail_offre,
        name='detail_offre'
    ),

    # Candidature à une offre.
    path(
        'offre/<int:offre_id>/postuler/',
        views.postuler,
        name='postuler'
    ),

    # Liste des candidatures de l'étudiant.
    path(
        'mes-candidatures/',
        views.mes_candidatures,
        name='mes_candidatures'
    ),

    # Inscription des entreprises.
    path(
        'inscription-entreprise/',
        views.inscription_entreprise,
        name='inscription_entreprise'
    ),
    
        # Permet aux entreprises connectées d'accéder à la publication d'une offre.
    path(
        'publier-offre/',
        views.publier_offre,
        name='publier_offre'
    ),
    
    path(
    "tableau-bord-entreprise/",
    views.tableau_bord_entreprise,
    name="tableau_bord_entreprise"
),
    
    
path(
    "entreprise/offre/<int:offre_id>/modifier/",
    views.modifier_offre,
    name="modifier_offre"
),

path(
    "entreprise/offre/<int:offre_id>/cloturer/",
    views.cloturer_offre,
    name="cloturer_offre"
),

path(
    "entreprise/offre/<int:offre_id>/supprimer/",
    views.supprimer_offre,
    name="supprimer_offre"
),

path(
    "entreprise/candidatures/<int:offre_id>/",
    views.candidatures_offre,
    name="candidatures_offre"
),

path(
    "entreprise/candidatures/<int:offre_id>/export/",
    views.exporter_candidatures,
    name="exporter_candidatures"
),

path(
    "entreprise/candidature/<int:candidature_id>/modifier/",
    views.modifier_statut_candidature,
    name="modifier_statut_candidature"
),
path(
    "candidature/<int:candidature_id>/cv/",
    views.telecharger_cv_candidature,
    name="telecharger_cv_candidature"
),


path(
    "notification/<int:notification_id>/lue/",
    views.marquer_notification_lue,
    name="marquer_notification_lue"
),

path(
    "entreprise/notification/<int:notification_id>/lue/",
    views.marquer_notification_entreprise_lue,
    name="marquer_notification_entreprise_lue"
),


path(
    "mon-profil/modifier/",
    views.modifier_profil_etudiant,
    name="modifier_profil_etudiant"
),


path(
    "entreprise/candidatures/",
    views.candidatures_entreprise,
    name="candidatures_entreprise"
),

path(
    "entreprise/offre/<int:offre_id>/rouvrir/",
    views.rouvrir_offre,
    name="rouvrir_offre"
),

path(
    "entreprise/profil/",
    views.modifier_profil_entreprise,
    name="modifier_profil_entreprise"
),

path(
    "notifications/tout-lire/",
    views.notifications_tout_lire,
    name="notifications_tout_lire"
),

    # Réinitialisation du mot de passe par courriel.
    path('mot-de-passe-oublie/', auth_views.PasswordResetView.as_view(
        template_name='offres/mdp/oublie.html',
        email_template_name='offres/mdp/courriel.txt',
        subject_template_name='offres/mdp/sujet.txt',
        success_url=reverse_lazy('mot_de_passe_envoye')), name='mot_de_passe_oublie'),
    path('mot-de-passe-oublie/envoye/', auth_views.PasswordResetDoneView.as_view(
        template_name='offres/mdp/envoye.html'), name='mot_de_passe_envoye'),
    path('mot-de-passe/reinitialiser/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='offres/mdp/nouveau.html',
        success_url=reverse_lazy('mot_de_passe_termine')), name='password_reset_confirm'),
    path('mot-de-passe/termine/', auth_views.PasswordResetCompleteView.as_view(
        template_name='offres/mdp/termine.html'), name='mot_de_passe_termine'),
]
