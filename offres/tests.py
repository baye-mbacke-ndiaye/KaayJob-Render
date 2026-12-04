from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest import mock

from django.core.cache import cache
from django.core import mail
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils.formats import date_format
from django.utils import timezone

from .forms import (
    CandidatureForm,
    OffreForm,
    ProfilEtudiantForm,
    REGIONS_SENEGAL,
)
from .models import (
    ActionAdmin,
    Candidature,
    NotificationCandidature,
    NotificationEntreprise,
    Offre,
    ProfilEntreprise,
    ProfilEtudiant,
)


User = get_user_model()


class RobotsTxtTests(TestCase):
    def test_robots_txt_est_du_texte_et_cible_les_espaces_prives(self):
        response = self.client.get("/robots.txt")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        contenu = response.content.decode()
        self.assertIn("Allow: /", contenu)
        self.assertIn("Disallow: /admin/", contenu)
        self.assertIn("Disallow: /connexion/", contenu)
        self.assertIn("Disallow: /inscription/", contenu)
        self.assertIn("Disallow: /gestion/", contenu)
        self.assertIn("Disallow: /mes-candidatures/", contenu)
        self.assertIn("Disallow: /offre/*/postuler/", contenu)
        self.assertNotIn("Disallow: /offre/\n", contenu)
        self.assertIn(
            "Sitemap: https://kaayjob-render.onrender.com/sitemap.xml",
            contenu,
        )
        self.assertNotIn("<html", contenu.lower())

    def test_sitemap_existant_reste_accessible(self):
        response = self.client.get("/sitemap.xml")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/xml"))


class OffrePagesTests(TestCase):
    def setUp(self):
        self.entreprise_user = User.objects.create_user(
            username="entreprise",
            password="motdepasse-securise",
        )
        self.entreprise = ProfilEntreprise.objects.create(
            utilisateur=self.entreprise_user,
            nom="Entreprise A",
            secteur="Informatique",
            email="contact@entreprise-a.test",
            telephone="770000001",
        )
        self.etudiant_user = User.objects.create_user(
            username="etudiant",
            password="motdepasse-securise",
        )
        self.etudiant = ProfilEtudiant.objects.create(
            utilisateur=self.etudiant_user,
            nom_complet="Étudiant Test",
            email="etudiant@test.example",
            telephone="770000002",
        )
        self.offre_active = self.creer_offre(
            "Offre active",
            date_limite=timezone.localdate(),
        )
        self.offre_expiree = self.creer_offre(
            "Offre expirée",
            date_limite=timezone.localdate() - timedelta(days=1),
        )
        self.offre_fermee = self.creer_offre(
            "Offre fermée",
            statut="fermee",
        )

    def creer_offre(self, titre, date_limite=None, statut="ouverte"):
        return Offre.objects.create(
            titre=titre,
            entreprise=self.entreprise.nom,
            profil_entreprise=self.entreprise,
            description="Description de test",
            type_contrat="emploi",
            localisation="Dakar",
            date_limite=date_limite or timezone.localdate() + timedelta(days=7),
            statut=statut,
        )

    def test_recherche_ne_montre_que_les_offres_ouvertes_non_expirees(self):
        response = self.client.get(reverse("rechercher_offres"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["offres"]),
            [self.offre_active],
        )

    def test_date_limite_est_affichee_en_francais_complet(self):
        response = self.client.get(reverse("rechercher_offres"))

        self.assertContains(
            response,
            f'Date limite : <strong class="offer-date-value">{date_format(self.offre_active.date_limite, "j F Y")}</strong>',
            html=False,
        )
        self.assertContains(response, 'bi-calendar-event offer-date-icon', html=False)
        self.assertContains(response, 'bi-geo-alt offer-location-icon', html=False)
        self.assertContains(response, 'class="avatar company-avatar"', html=False)
        self.assertContains(response, "Dernier jour")
        self.assertContains(response, "Publiée aujourd&#x27;hui")

    def test_detail_public_refuse_une_offre_fermee(self):
        response = self.client.get(
            reverse("detail_offre", args=[self.offre_fermee.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_entreprise_proprietaire_peut_consulter_son_offre_fermee(self):
        self.client.force_login(self.entreprise_user)
        response = self.client.get(
            reverse("detail_offre", args=[self.offre_fermee.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["offre_active"])
        self.assertFalse(response.context["peut_postuler"])

    def test_detail_public_refuse_une_offre_en_attente(self):
        offre = self.creer_offre("Offre en attente", statut="en_attente")
        response = self.client.get(reverse("detail_offre", args=[offre.pk]))
        self.assertEqual(response.status_code, 404)

    def test_candidature_impossible_pour_une_offre_expiree(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.get(
            reverse("postuler", args=[self.offre_expiree.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_entreprise_est_notifiee_quand_un_etudiant_postule(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.post(
            reverse("postuler", args=[self.offre_active.pk]),
            {
                "cv": SimpleUploadedFile(
                    "cv-etudiant.pdf",
                    b"%PDF-1.4 test",
                    content_type="application/pdf",
                ),
                "lettre_motivation": "Ma motivation",
            },
        )

        self.assertRedirects(
            response,
            reverse("detail_offre", args=[self.offre_active.pk]),
        )
        candidature = Candidature.objects.get(
            etudiant=self.etudiant,
            offre=self.offre_active,
        )
        notification = NotificationEntreprise.objects.get(
            entreprise=self.entreprise,
            candidature=candidature,
        )
        self.assertFalse(notification.lu)
        self.assertIn(self.etudiant.nom_complet, notification.message)
        self.assertIn(self.offre_active.titre, notification.message)

        self.client.force_login(self.entreprise_user)
        dashboard = self.client.get(reverse("tableau_bord_entreprise"))
        self.assertContains(dashboard, "Nouvelle candidature")
        self.assertContains(dashboard, self.etudiant.nom_complet)
        self.assertContains(dashboard, self.offre_active.titre)
        self.assertEqual(dashboard.context["notifications_non_lues"], 1)

        self.client.post(
            reverse(
                "marquer_notification_entreprise_lue",
                args=[notification.pk],
            )
        )
        notification.refresh_from_db()
        self.assertTrue(notification.lu)

    def test_formulaire_de_candidature_active_saffiche(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.get(
            reverse("postuler", args=[self.offre_active.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Déposer ma candidature")
        self.assertNotContains(response, ">\\")

    def test_formulaire_candidature_permet_d_annuler_le_choix_du_cv(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.get(
            reverse("postuler", args=[self.offre_active.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="file"')
        self.assertContains(response, "data-clear-file")

    def test_profil_etudiant_permet_d_annuler_le_choix_du_cv(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.get(reverse("modifier_profil_etudiant"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="file"')
        self.assertContains(response, "data-clear-file")

    def test_detail_indique_une_candidature_deja_envoyee(self):
        Candidature.objects.create(
            etudiant=self.etudiant,
            offre=self.offre_active,
        )
        self.client.force_login(self.etudiant_user)

        response = self.client.get(
            reverse("detail_offre", args=[self.offre_active.pk])
        )

        self.assertTrue(response.context["deja_postule"])
        self.assertFalse(response.context["peut_postuler"])

    def test_tableau_entreprise_compte_seulement_ses_candidatures(self):
        Candidature.objects.create(
            etudiant=self.etudiant,
            offre=self.offre_active,
        )
        self.client.force_login(self.entreprise_user)

        response = self.client.get(reverse("tableau_bord_entreprise"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["nombre_candidatures"], 1)
        self.assertEqual(
            response.context["offres"].get(
                pk=self.offre_active.pk
            ).nombre_candidatures,
            1,
        )

    def test_page_entreprise_anonyme_redirige_vers_la_connexion_du_site(self):
        response = self.client.get(reverse("tableau_bord_entreprise"))

        self.assertRedirects(
            response,
            f"{reverse('connexion')}?next={reverse('tableau_bord_entreprise')}",
        )

    def test_date_limite_passee_refusee_a_la_publication(self):
        form = OffreForm(
            data={
                "titre": "Offre passée",
                "description": "Description de test",
                "type_contrat": "emploi",
                "region": "Dakar",
                "date_limite": (
                    timezone.localdate() - timedelta(days=1)
                ).isoformat(),
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("date_limite", form.errors)

    def test_page_publication_affiche_region_et_saisie_de_commune(self):
        self.client.force_login(self.entreprise_user)

        response = self.client.get(reverse("publier_offre"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("tableau_bord_entreprise"))
        self.assertContains(response, reverse("rechercher_offres"))
        self.assertContains(response, reverse("deconnexion"))
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, "Commune ou localité")
        self.assertContains(response, 'list="communes-suggestions"')
        self.assertContains(response, '"Mbour"')
        self.assertContains(
            response,
            f'min="{timezone.localdate().isoformat()}"',
        )
        self.assertContains(
            response,
            f'action="{reverse("deconnexion")}"',
        )
        for region in REGIONS_SENEGAL:
            self.assertContains(response, f'<option value="{region}">')
        self.assertContains(response, "Les candidatures seront acceptées jusqu’à cette date incluse.")

    def test_formulaire_offre_enregistre_region_et_commune(self):
        offre = self.creer_offre("Offre à Dakar")
        form = OffreForm(
            data={
                "titre": offre.titre,
                "description": "Description de test",
                "type_contrat": "emploi",
                "region": "Thiès",
                "commune": "Mbour",
                "date_limite": (
                    timezone.localdate() + timedelta(days=1)
                ).isoformat(),
            },
            instance=offre,
        )

        self.assertTrue(form.is_valid(), form.errors)
        offre = form.save()
        self.assertEqual(offre.localisation, "Thiès — Mbour")

    def test_formulaire_offre_accepte_une_commune_sans_region(self):
        form = OffreForm(
            data={
                "titre": "Offre à Mbour",
                "description": "Description de test",
                "type_contrat": "emploi",
                "region": "",
                "commune": "Mbour",
                "date_limite": (
                    timezone.localdate() + timedelta(days=1)
                ).isoformat(),
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["localisation"], "Mbour")

    def test_un_etudiant_ne_peut_pas_acceder_a_la_publication(self):
        self.client.force_login(self.etudiant_user)

        response = self.client.get(reverse("publier_offre"))

        self.assertRedirects(response, reverse("rechercher_offres"))


class GestionOffresEntrepriseTests(TestCase):
    """Publication immédiate, modification et clôture des offres."""

    def setUp(self):
        def creer_entreprise(nom, suffixe):
            user = User.objects.create_user(
                username=f"ent{suffixe}", password="motdepasse-securise"
            )
            profil = ProfilEntreprise.objects.create(
                utilisateur=user, nom=nom, secteur="IT",
                email=f"c{suffixe}@test.example", telephone=f"77000010{suffixe}",
            )
            return user, profil

        self.user_a, self.profil_a = creer_entreprise("Entreprise A", 1)
        self.user_b, self.profil_b = creer_entreprise("Entreprise B", 2)
        self.offre = Offre.objects.create(
            titre="Offre A", entreprise="Entreprise A",
            profil_entreprise=self.profil_a, description="Desc",
            type_contrat="stage", localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=5),
        )

    def donnees_offre(self, titre="Nouvelle offre"):
        return {
            "titre": titre, "description": "Description",
            "type_contrat": "emploi", "region": "Dakar",
            "commune": "",
            "date_limite": (timezone.localdate() + timedelta(days=10)).isoformat(),
        }

    def test_nouvelle_offre_est_publiee_et_visible(self):
        self.client.force_login(self.user_a)
        self.client.post(reverse("publier_offre"), self.donnees_offre())

        nouvelle = Offre.objects.get(titre="Nouvelle offre")
        self.assertEqual(nouvelle.statut, "ouverte")

        reponse = self.client.get(reverse("rechercher_offres"))
        self.assertIn(nouvelle, list(reponse.context["offres"]))

    def test_modifier_offre(self):
        self.client.force_login(self.user_a)
        reponse = self.client.post(
            reverse("modifier_offre", args=[self.offre.pk]),
            self.donnees_offre("Titre modifié"),
        )
        self.assertRedirects(reponse, reverse("tableau_bord_entreprise"))
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.titre, "Titre modifié")
        self.assertEqual(self.offre.statut, "ouverte")

    def test_cloturer_offre_par_post_uniquement(self):
        self.client.force_login(self.user_a)
        self.client.get(reverse("cloturer_offre", args=[self.offre.pk]))
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, "ouverte")

        self.client.post(reverse("cloturer_offre", args=[self.offre.pk]))
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, "fermee")

    def test_entreprise_supprime_ses_offres_en_post(self):
        self.client.force_login(self.user_a)
        reponse = self.client.post(reverse("supprimer_offre", args=[self.offre.pk]))
        self.assertRedirects(reponse, reverse("tableau_bord_entreprise"))
        self.assertFalse(Offre.objects.filter(pk=self.offre.pk).exists())

        autre_offre = Offre.objects.create(
            titre="Offre protégée",
            entreprise=self.profil_b.nom,
            profil_entreprise=self.profil_b,
            description="Description",
            type_contrat="emploi",
            localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=5),
        )
        self.assertEqual(
            self.client.post(reverse("supprimer_offre", args=[autre_offre.pk])).status_code,
            404,
        )

    def test_une_autre_entreprise_ne_peut_ni_modifier_ni_cloturer(self):
        self.client.force_login(self.user_b)
        self.assertEqual(
            self.client.get(reverse("modifier_offre", args=[self.offre.pk])).status_code, 404
        )
        self.assertEqual(
            self.client.post(reverse("cloturer_offre", args=[self.offre.pk])).status_code, 404
        )

    def test_tableau_affiche_etat_et_actions(self):
        self.client.force_login(self.user_a)
        reponse = self.client.get(reverse("tableau_bord_entreprise"))
        self.assertContains(reponse, "Publiée")
        self.assertContains(reponse, "Modifier")
        self.assertContains(reponse, "Clôturer")

    def test_filtre_par_type_sur_l_accueil(self):
        reponse = self.client.get(reverse("rechercher_offres"), {"type": "emploi"})
        self.assertEqual(list(reponse.context["offres"]), [])
        reponse = self.client.get(reverse("rechercher_offres"), {"type": "stage"})
        self.assertEqual(list(reponse.context["offres"]), [self.offre])


class AdministrationIntegreeTests(TestCase):
    """Administration du site réservée au personnel."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="gestionnaire", password="motdepasse-securise", is_staff=True
        )
        self.super = User.objects.create_user(
            username="chef", password="motdepasse-securise",
            is_staff=True, is_superuser=True,
        )
        self.membre = User.objects.create_user(
            username="membre", password="ancien-mot-de-passe"
        )
        self.offre = Offre.objects.create(
            titre="À valider", entreprise="Société", description="Desc",
            type_contrat="emploi", localisation="Dakar", statut="en_attente",
            date_limite=timezone.localdate() + timedelta(days=5),
        )

    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(reverse("gestion_tableau_bord"))
        self.assertRedirects(reponse, reverse("connexion"))

    def test_compte_non_staff_refuse(self):
        self.client.force_login(self.membre)
        for nom in ("gestion_tableau_bord", "gestion_offres",
                    "gestion_utilisateurs", "gestion_candidatures"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 403)

    def test_pages_accessibles_au_personnel(self):
        self.client.force_login(self.admin)
        for nom in ("gestion_tableau_bord", "gestion_offres",
                    "gestion_utilisateurs", "gestion_candidatures"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200)

    def test_valider_une_offre(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("gestion_offre_action", args=[self.offre.pk, "valider"]))
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, "ouverte")

    def test_action_refusee_en_get_et_non_staff(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse("gestion_offre_action", args=[self.offre.pk, "valider"]))
        self.assertEqual(reponse.status_code, 405)

        self.client.force_login(self.membre)
        self.client.post(reverse("gestion_offre_action", args=[self.offre.pk, "supprimer"]))
        self.assertTrue(Offre.objects.filter(pk=self.offre.pk).exists())

    def test_supprimer_une_offre(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("gestion_offre_action", args=[self.offre.pk, "supprimer"]))
        self.assertFalse(Offre.objects.filter(pk=self.offre.pk).exists())

    def test_nouveau_mot_de_passe_temporaire(self):
        self.client.force_login(self.admin)
        reponse = self.client.post(
            reverse("gestion_utilisateur_mot_de_passe", args=[self.membre.pk])
        )
        temporaire = reponse.context["mot_de_passe"]
        self.assertContains(reponse, temporaire)
        self.membre.refresh_from_db()
        self.assertTrue(self.membre.check_password(temporaire))
        self.assertFalse(self.membre.check_password("ancien-mot-de-passe"))

    def test_pas_d_action_sur_soi_ni_sur_le_personnel(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.post(reverse("gestion_utilisateur_mot_de_passe", args=[self.admin.pk])).status_code, 403
        )
        self.assertEqual(
            self.client.post(reverse("gestion_utilisateur_mot_de_passe", args=[self.super.pk])).status_code, 403
        )
        self.client.force_login(self.super)
        self.assertEqual(
            self.client.post(reverse("gestion_utilisateur_mot_de_passe", args=[self.admin.pk])).status_code, 200
        )

    def test_desactiver_un_compte(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("gestion_utilisateur_activer", args=[self.membre.pk]))
        self.membre.refresh_from_db()
        self.assertFalse(self.membre.is_active)

    def test_connexion_du_personnel_vers_l_administration(self):
        reponse = self.client.post(
            reverse("connexion"),
            {"username": "gestionnaire", "password": "motdepasse-securise"},
        )
        self.assertRedirects(reponse, reverse("gestion_tableau_bord"))


class HeritageEtMethodesMetierTests(TestCase):
    """Teste la POO : héritage, polymorphisme et méthodes des modèles."""

    def setUp(self):
        self.user_e = User.objects.create_user("ent", password="motdepasse-securise")
        self.user_s = User.objects.create_user("etu", password="motdepasse-securise")
        self.entreprise = ProfilEntreprise.objects.create(
            utilisateur=self.user_e, nom="Baobab SA", secteur="informatique",
            email="contact@baobab.test", telephone="771000001",
        )
        self.etudiant = ProfilEtudiant.objects.create(
            utilisateur=self.user_s, nom_complet="Awa Diop",
            email="awa@test.example", telephone="771000002",
        )
        self.offre = Offre.objects.create(
            titre="Stage Python", entreprise="Baobab SA",
            profil_entreprise=self.entreprise, description="Stage",
            type_contrat="stage", localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=5),
            statut="en_attente",
        )

    def test_heritage_des_profils(self):
        from .models import ProfilBase

        self.assertTrue(ProfilBase._meta.abstract)
        self.assertTrue(issubclass(ProfilEtudiant, ProfilBase))
        self.assertTrue(issubclass(ProfilEntreprise, ProfilBase))
        # Les champs communs viennent de la classe de base.
        self.assertTrue(hasattr(ProfilEtudiant, "email"))
        self.assertTrue(hasattr(ProfilEntreprise, "telephone"))

    def test_polymorphisme_role_et_nom_affiche(self):
        for profil, role, nom in [
            (self.etudiant, "etudiant", "Awa Diop"),
            (self.entreprise, "entreprise", "Baobab SA"),
        ]:
            self.assertEqual(profil.role, role)
            self.assertEqual(profil.nom_affiche(), nom)
            self.assertEqual(str(profil), nom)

    def test_offre_publier_et_cloturer(self):
        self.assertFalse(self.offre.est_publique())
        self.assertTrue(self.offre.publier())
        self.assertTrue(self.offre.est_publique())
        self.assertFalse(self.offre.publier())  # déjà publiée
        self.assertTrue(self.offre.cloturer())
        self.assertFalse(self.offre.est_publique())
        self.assertFalse(self.offre.cloturer())  # déjà clôturée
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, "fermee")

    def test_offre_expiree_n_est_pas_publique(self):
        self.offre.statut = "ouverte"
        self.offre.date_limite = timezone.localdate() - timedelta(days=1)
        self.assertFalse(self.offre.est_publique())

    def test_peut_postuler_une_seule_fois(self):
        self.offre.publier()
        self.assertTrue(self.etudiant.peut_postuler(self.offre))
        Candidature.objects.create(etudiant=self.etudiant, offre=self.offre)
        self.assertTrue(self.etudiant.a_postule(self.offre))
        self.assertFalse(self.etudiant.peut_postuler(self.offre))

    def test_quatre_statuts_de_candidature(self):
        statuts = [valeur for valeur, _ in Candidature.STATUT_CHOIX]
        self.assertEqual(statuts, ["en_attente", "en_cours", "acceptee", "refusee"])
        self.assertEqual(dict(Candidature.STATUT_CHOIX)["en_cours"], "En cours d'étude")

    def test_changer_statut_notifie_l_etudiant(self):
        from .models import NotificationCandidature

        c = Candidature.objects.create(etudiant=self.etudiant, offre=self.offre)
        self.assertTrue(c.changer_statut("en_cours"))
        self.assertFalse(c.changer_statut("en_cours"))  # inchangé : pas de doublon
        self.assertTrue(c.changer_statut("acceptee"))
        self.assertEqual(NotificationCandidature.objects.filter(candidature=c).count(), 2)
        self.assertIn("Acceptée", NotificationCandidature.objects.first().message)
        with self.assertRaises(ValueError):
            c.changer_statut("inconnu")

    def test_entreprise_met_une_candidature_en_cours_d_etude(self):
        c = Candidature.objects.create(etudiant=self.etudiant, offre=self.offre)
        self.client.force_login(self.user_e)
        self.client.post(
            reverse("modifier_statut_candidature", args=[c.id]), {"statut": "en_cours"}
        )
        c.refresh_from_db()
        self.assertEqual(c.statut, "en_cours")


class RechercheSecteurEtDateTests(TestCase):
    def setUp(self):
        def entreprise(nom, secteur, i):
            u = User.objects.create_user(f"u{i}", password="motdepasse-securise")
            return ProfilEntreprise.objects.create(
                utilisateur=u, nom=nom, secteur=secteur,
                email=f"{nom.lower()}@test.example", telephone=f"77200000{i}",
            )

        self.it = entreprise("Techno", "informatique", 1)
        self.banque = entreprise("Banco", "banque", 2)
        aujourdhui = timezone.localdate()
        self.o_it = self.offre("Dev web", self.it, aujourdhui + timedelta(days=3))
        self.o_banque = self.offre("Analyste", self.banque, aujourdhui + timedelta(days=20))

    def offre(self, titre, profil, date_limite):
        return Offre.objects.create(
            titre=titre, entreprise=profil.nom, profil_entreprise=profil,
            description="Description", type_contrat="emploi", localisation="Dakar",
            date_limite=date_limite, statut="ouverte",
        )

    def test_filtre_par_secteur(self):
        r = self.client.get(reverse("rechercher_offres"), {"secteur": "banque"})
        offres = list(r.context["offres"])
        self.assertEqual(offres, [self.o_banque])

    def test_accueil_propose_les_secteurs_avec_offres(self):
        r = self.client.get(reverse("rechercher_offres"))
        secteurs = {ligne["valeur"]: ligne["nb"] for ligne in r.context["secteurs_populaires"]}
        self.assertEqual(secteurs, {"informatique": 1, "banque": 1})
        self.assertContains(r, "Parcourir les offres par secteur")
        self.assertContains(r, "secteur=banque")

    def test_secteurs_masques_pendant_une_recherche(self):
        r = self.client.get(reverse("rechercher_offres"), {"q": "Dev"})
        self.assertNotContains(r, "Parcourir les offres par secteur")

    def test_offre_clôturée_ne_compte_pas_dans_les_secteurs(self):
        self.o_banque.cloturer()
        r = self.client.get(reverse("rechercher_offres"))
        self.assertEqual([l["valeur"] for l in r.context["secteurs_populaires"]], ["informatique"])

    def test_secteur_invalide_est_ignore(self):
        r = self.client.get(reverse("rechercher_offres"), {"secteur": "nimporte"})
        self.assertEqual(len(r.context["offres"]), 2)

    def test_filtre_par_date_limite(self):
        limite = (timezone.localdate() + timedelta(days=10)).isoformat()
        r = self.client.get(reverse("rechercher_offres"), {"avant": limite})
        self.assertEqual(list(r.context["offres"]), [self.o_it])

    def test_date_invalide_est_ignoree(self):
        r = self.client.get(reverse("rechercher_offres"), {"avant": "pas-une-date"})
        self.assertEqual(len(r.context["offres"]), 2)

    def test_la_page_affiche_les_nouveaux_filtres(self):
        r = self.client.get(reverse("rechercher_offres"))
        self.assertContains(r, 'name="secteur"')
        self.assertContains(r, 'name="avant"')


class TelechargementCvPriveTests(TestCase):
    """Les CV de candidature ne sont accessibles qu'aux personnes autorisées."""

    def setUp(self):
        self.entreprise_user = User.objects.create_user(
            username="recruteur_cv", password="motdepasse-securise"
        )
        self.entreprise = ProfilEntreprise.objects.create(
            utilisateur=self.entreprise_user,
            nom="Entreprise CV",
            secteur="informatique",
            email="cv-entreprise@test.example",
            telephone="770000101",
        )
        self.etudiant_user = User.objects.create_user(
            username="candidat_cv", password="motdepasse-securise"
        )
        self.etudiant = ProfilEtudiant.objects.create(
            utilisateur=self.etudiant_user,
            nom_complet="Candidat CV",
            email="cv-etudiant@test.example",
            telephone="770000102",
        )
        self.autre_user = User.objects.create_user(
            username="autre_cv", password="motdepasse-securise"
        )
        self.offre = Offre.objects.create(
            titre="Stage de test",
            entreprise=self.entreprise.nom,
            profil_entreprise=self.entreprise,
            description="Description",
            type_contrat="stage",
            localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=10),
        )
        self.candidature = Candidature.objects.create(
            etudiant=self.etudiant,
            offre=self.offre,
            cv=SimpleUploadedFile(
                "cv-candidat.pdf",
                b"%PDF-1.4 document de test",
                content_type="application/pdf",
            ),
        )

    def test_un_autre_compte_ne_peut_pas_telecharger_le_cv(self):
        self.client.force_login(self.autre_user)
        response = self.client.get(
            reverse("telecharger_cv_candidature", args=[self.candidature.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_l_entreprise_concernee_peut_telecharger_le_cv(self):
        self.client.force_login(self.entreprise_user)
        response = self.client.get(
            reverse("telecharger_cv_candidature", args=[self.candidature.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

    def test_l_etudiant_peut_telecharger_son_propre_cv_de_candidature(self):
        self.client.force_login(self.etudiant_user)
        response = self.client.get(
            reverse("telecharger_cv_candidature", args=[self.candidature.pk])
        )
        self.assertEqual(response.status_code, 200)


class AccueilUnePageTests(TestCase):
    def setUp(self):
        self.etudiant = User.objects.create_user(username="etu", password="MotDePasse123!x")
        ProfilEtudiant.objects.create(
            utilisateur=self.etudiant, nom_complet="Étu Test",
            email="etu@example.com", telephone="770000009",
        )

    def test_l_accueil_contient_les_sections_de_la_page_unique(self):
        reponse = self.client.get(reverse("rechercher_offres"))
        self.assertEqual(reponse.status_code, 200)
        for ancre in ('id="accueil"', 'id="offres"', 'id="apropos"', 'id="faq"', 'id="contact"'):
            self.assertContains(reponse, ancre)

    def test_le_visiteur_ne_voit_pas_les_statistiques(self):
        reponse = self.client.get(reverse("rechercher_offres"))
        self.assertNotContains(reponse, "Candidats inscrits")
        self.assertNotContains(reponse, "Entreprises partenaires")
        self.assertNotContains(reponse, "data-count")

    def test_l_utilisateur_connecte_voit_les_statistiques(self):
        self.client.force_login(self.etudiant)
        reponse = self.client.get(reverse("rechercher_offres"))
        self.assertContains(reponse, "data-count")
        self.assertContains(reponse, "Candidat")

    def test_contact_en_get_renvoie_vers_l_accueil(self):
        reponse = self.client.get(reverse("contact"))
        self.assertRedirects(reponse, reverse("rechercher_offres") + "#contact", fetch_redirect_response=False)

    def test_message_valide_envoye_par_email(self):
        from django.core import mail

        reponse = self.client.post(reverse("contact"), {
            "nom": "Awa Diop", "email": "awa@example.com", "sujet": "question",
            "message": "Bonjour, comment publier une offre ?",
        })
        self.assertRedirects(reponse, reverse("rechercher_offres") + "#contact", fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Awa Diop", mail.outbox[0].body)

    def test_message_invalide_n_envoie_rien(self):
        from django.core import mail

        reponse = self.client.post(reverse("contact"), {
            "nom": "", "email": "pas-un-email", "sujet": "question", "message": "court",
        })
        self.assertRedirects(reponse, reverse("rechercher_offres") + "#contact", fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 0)


class BarreDeNavigationTests(TestCase):
    def test_le_visiteur_voit_un_seul_bouton_de_connexion(self):
        reponse = self.client.get(reverse("rechercher_offres"))
        self.assertContains(reponse, "Connexion / Inscription")
        self.assertNotContains(reponse, ">Entreprises</a>")
        self.assertNotContains(reponse, ">Créer un compte</a>")



# ============================================================
# REFONTE 2026 : nouveaux comportements
# ============================================================

class BaseRefonte(TestCase):
    def setUp(self):
        cache.clear()
        self.mdp = "motdepasse-securise"

        def entreprise(nom, n):
            u = User.objects.create_user(username=f"ent{n}", password=self.mdp)
            p = ProfilEntreprise.objects.create(
                utilisateur=u, nom=nom, secteur="informatique",
                email=f"e{n}@test.example", telephone=f"7700020{n}",
            )
            return u, p

        def etudiant(nom, n):
            u = User.objects.create_user(username=f"etu{n}", password=self.mdp)
            p = ProfilEtudiant.objects.create(
                utilisateur=u, nom_complet=nom,
                email=f"s{n}@test.example", telephone=f"7700030{n}",
            )
            return u, p

        self.user_a, self.ent_a = entreprise("Alpha", 1)
        self.user_b, self.ent_b = entreprise("Beta", 2)
        self.user_e1, self.etu1 = etudiant("Awa Sow", 1)
        self.user_e2, self.etu2 = etudiant("Moussa Fall", 2)
        self.staff = User.objects.create_user(
            username="admin1", password=self.mdp, is_staff=True
        )
        self.offre_a = self.offre(self.ent_a, "Offre Alpha")
        self.offre_a2 = self.offre(self.ent_a, "Offre Alpha 2")
        self.offre_b = self.offre(self.ent_b, "Offre Beta")

    def offre(self, ent, titre, **kw):
        defauts = dict(
            titre=titre, entreprise=ent.nom, profil_entreprise=ent,
            description="Description", type_contrat="stage", localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=10),
        )
        defauts.update(kw)
        return Offre.objects.create(**defauts)

    def candidature(self, etu, offre, statut="en_attente"):
        return Candidature.objects.create(etudiant=etu, offre=offre, statut=statut)


class HeaderAccountButtonTests(BaseRefonte):
    def test_bouton_compte_affiche_le_nom_du_profil_connecte(self):
        utilisateurs = (
            (self.user_a, "Alpha"),
            (self.user_e1, "Awa Sow"),
            (self.staff, "admin1"),
        )
        for utilisateur, nom in utilisateurs:
            with self.subTest(nom=nom):
                self.client.force_login(utilisateur)
                response = self.client.get(reverse("rechercher_offres"))
                self.assertContains(response, 'class="account-toggle"')
                self.assertContains(response, f'<span class="account-name">{nom}</span>', html=True)
                self.assertContains(response, 'aria-controls="account-menu"')
                self.assertContains(response, '<button type="submit">Déconnexion</button>', html=True)
                self.assertContains(response, 'class="account"')


class ConnexionSecuriteTests(BaseRefonte):
    def test_next_sur_est_respecte_apres_connexion(self):
        url = reverse("connexion") + "?next=" + reverse("candidatures_entreprise")
        r = self.client.post(url, {"username": "ent1", "password": self.mdp})
        self.assertRedirects(r, reverse("candidatures_entreprise"))

    def test_next_externe_est_ignore(self):
        r = self.client.post(
            reverse("connexion") + "?next=https://pirate.example/x",
            {"username": "ent1", "password": self.mdp},
        )
        self.assertRedirects(r, reverse("tableau_bord_entreprise"))

    def test_blocage_apres_trop_d_echecs(self):
        for _ in range(5):
            self.client.post(reverse("connexion"), {"username": "ent1", "password": "faux"})
        r = self.client.post(reverse("connexion"), {"username": "ent1", "password": self.mdp})
        self.assertEqual(r.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_page_404_personnalisee(self):
        r = self.client.get("/page-qui-n-existe-pas/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "Page introuvable", status_code=404)

    def test_lien_d_evitement_present(self):
        r = self.client.get(reverse("rechercher_offres"))
        self.assertContains(r, 'href="#contenu"')
        self.assertContains(r, 'id="contenu"')

    def test_urls_non_dupliquees(self):
        self.assertEqual(self.client.get("/offres/").status_code, 404)


class ContactAntiSpamTests(BaseRefonte):
    donnees = {"nom": "Test", "email": "t@test.example", "sujet": "question",
               "message": "Un message assez long."}

    def test_champ_piege_bloque_l_envoi(self):
        self.client.post(reverse("contact"), {**self.donnees, "site_web": "http://spam"})
        self.assertEqual(len(mail.outbox), 0)

    def test_limitation_a_cinq_messages(self):
        for _ in range(7):
            self.client.post(reverse("contact"), self.donnees)
        self.assertEqual(len(mail.outbox), 5)


class DoubleCandidatureTests(BaseRefonte):
    def test_double_envoi_ne_provoque_pas_d_erreur_500(self):
        self.client.force_login(self.user_e1)
        pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        with mock.patch.object(Candidature, "save", side_effect=IntegrityError):
            r = self.client.post(
                reverse("postuler", args=[self.offre_a.id]),
                {"lettre_motivation": "Bonjour", "cv": pdf},
            )
        self.assertRedirects(r, reverse("detail_offre", args=[self.offre_a.id]))
        self.assertEqual(Candidature.objects.count(), 0)


class CandidaturesEntrepriseTests(BaseRefonte):
    def setUp(self):
        super().setUp()
        self.c1 = self.candidature(self.etu1, self.offre_a)
        self.c2 = self.candidature(self.etu2, self.offre_a2, "acceptee")
        self.c3 = self.candidature(self.etu1, self.offre_b)

    def test_liste_globale_limitee_aux_offres_de_l_entreprise(self):
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("candidatures_entreprise"))
        ids = {c.id for c in r.context["candidatures"]}
        self.assertEqual(ids, {self.c1.id, self.c2.id})
        self.assertEqual(r.context["chiffres"]["total"], 2)

    def test_filtre_par_statut_et_par_offre(self):
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("candidatures_entreprise"), {"statut": "acceptee"})
        self.assertEqual([c.id for c in r.context["candidatures"]], [self.c2.id])
        r = self.client.get(reverse("candidatures_entreprise"), {"offre": self.offre_a.id})
        self.assertEqual([c.id for c in r.context["candidatures"]], [self.c1.id])

    def test_filtre_sur_l_offre_d_une_autre_entreprise_est_ignore(self):
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("candidatures_entreprise"), {"offre": self.offre_b.id})
        self.assertEqual(len(r.context["candidatures"]), 2)

    def test_etudiant_n_a_pas_acces(self):
        self.client.force_login(self.user_e1)
        r = self.client.get(reverse("candidatures_entreprise"))
        self.assertRedirects(r, reverse("rechercher_offres"))

    def test_boutons_de_decision_presents_meme_pour_une_candidature_soumise(self):
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("candidatures_entreprise"))
        for mot in ("Accepter", "En cours d'étude", "Refuser"):
            self.assertContains(r, mot)

    def test_changement_de_statut_retourne_a_la_liste_globale(self):
        self.client.force_login(self.user_a)
        retour = reverse("candidatures_entreprise")
        r = self.client.post(
            reverse("modifier_statut_candidature", args=[self.c1.id]),
            {"statut": "en_cours", "retour": retour},
        )
        self.assertRedirects(r, retour, fetch_redirect_response=False)
        self.c1.refresh_from_db()
        self.assertEqual(self.c1.statut, "en_cours")
        self.assertEqual(NotificationCandidature.objects.filter(etudiant=self.etu1).count(), 1)

    def test_retour_externe_est_ignore(self):
        self.client.force_login(self.user_a)
        r = self.client.post(
            reverse("modifier_statut_candidature", args=[self.c1.id]),
            {"statut": "refusee", "retour": "https://pirate.example/"},
        )
        self.assertRedirects(
            r, reverse("candidatures_offre", args=[self.offre_a.id]),
            fetch_redirect_response=False,
        )

    def test_autre_entreprise_ne_peut_pas_decider(self):
        self.client.force_login(self.user_b)
        r = self.client.post(
            reverse("modifier_statut_candidature", args=[self.c1.id]),
            {"statut": "acceptee"},
        )
        self.assertEqual(r.status_code, 404)

    def test_pagination_a_15_par_page(self):
        for i in range(16):
            etu_user = User.objects.create_user(username=f"x{i}", password=self.mdp)
            etu = ProfilEtudiant.objects.create(
                utilisateur=etu_user, nom_complet=f"X{i}",
                email=f"x{i}@t.example", telephone=f"78{i:07d}",
            )
            self.candidature(etu, self.offre_a)
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("candidatures_entreprise"))
        self.assertEqual(len(r.context["candidatures"]), 15)
        r = self.client.get(reverse("candidatures_entreprise"), {"page": 2})
        self.assertEqual(len(r.context["candidatures"]), 3)


class RouvrirOffreTests(BaseRefonte):
    def test_rouvrir_une_offre_cloturee(self):
        self.offre_a.cloturer()
        self.client.force_login(self.user_a)
        self.client.post(reverse("rouvrir_offre", args=[self.offre_a.id]))
        self.offre_a.refresh_from_db()
        self.assertEqual(self.offre_a.statut, "ouverte")

    def test_offre_expiree_ne_peut_pas_etre_rouverte(self):
        self.offre_a.date_limite = timezone.localdate() - timedelta(days=2)
        self.offre_a.statut = "fermee"
        self.offre_a.save()
        self.client.force_login(self.user_a)
        r = self.client.post(reverse("rouvrir_offre", args=[self.offre_a.id]))
        self.assertRedirects(r, reverse("modifier_offre", args=[self.offre_a.id]))
        self.offre_a.refresh_from_db()
        self.assertEqual(self.offre_a.statut, "fermee")

    def test_autre_entreprise_et_get_refuses(self):
        self.offre_a.cloturer()
        self.client.force_login(self.user_b)
        self.assertEqual(
            self.client.post(reverse("rouvrir_offre", args=[self.offre_a.id])).status_code, 404
        )
        self.client.force_login(self.user_a)
        self.assertEqual(
            self.client.get(reverse("rouvrir_offre", args=[self.offre_a.id])).status_code, 405
        )


class ProfilEntrepriseTests(BaseRefonte):
    def donnees(self, **kw):
        d = {"nom": "Alpha Group", "secteur": "banque", "description": "Nouvelle description",
             "email": "e1@test.example", "telephone": "770002001"}
        d.update(kw)
        return d

    def test_le_nom_est_propage_aux_offres(self):
        self.client.force_login(self.user_a)
        r = self.client.post(reverse("modifier_profil_entreprise"), self.donnees())
        self.assertRedirects(r, reverse("modifier_profil_entreprise"))
        self.offre_a.refresh_from_db()
        self.assertEqual(self.offre_a.entreprise, "Alpha Group")
        self.offre_b.refresh_from_db()
        self.assertEqual(self.offre_b.entreprise, "Beta")

    def test_email_deja_pris_est_refuse(self):
        self.client.force_login(self.user_a)
        r = self.client.post(reverse("modifier_profil_entreprise"), self.donnees(email="e2@test.example"))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["form"].errors.get("email"))

    def test_etudiant_n_a_pas_acces(self):
        self.client.force_login(self.user_e1)
        r = self.client.get(reverse("modifier_profil_entreprise"))
        self.assertRedirects(r, reverse("rechercher_offres"))


class NotificationsCloche(BaseRefonte):
    def test_clic_sur_notification_la_marque_lue_et_ouvre_la_candidature(self):
        candidature = self.candidature(self.etu1, self.offre_a)
        notification_etudiant = NotificationCandidature.objects.create(
            etudiant=self.etu1,
            candidature=candidature,
            message="Votre candidature a été acceptée.",
        )
        notification_entreprise = NotificationEntreprise.objects.create(
            entreprise=self.ent_a,
            candidature=candidature,
            message="Nouvelle candidature.",
        )

        self.client.force_login(self.user_e1)
        response = self.client.get(reverse("rechercher_offres"))
        self.assertContains(
            response,
            reverse("marquer_notification_lue", args=[notification_etudiant.pk]),
        )
        response = self.client.post(
            reverse("marquer_notification_lue", args=[notification_etudiant.pk])
        )
        self.assertRedirects(
            response,
            f"{reverse('mes_candidatures')}#c{candidature.pk}",
            fetch_redirect_response=False,
        )
        notification_etudiant.refresh_from_db()
        self.assertTrue(notification_etudiant.lu)

        self.client.force_login(self.user_a)
        response = self.client.get(reverse("rechercher_offres"))
        self.assertContains(
            response,
            reverse(
                "marquer_notification_entreprise_lue",
                args=[notification_entreprise.pk],
            ),
        )
        response = self.client.post(
            reverse(
                "marquer_notification_entreprise_lue",
                args=[notification_entreprise.pk],
            )
        )
        self.assertRedirects(
            response,
            f"{reverse('candidatures_offre', args=[self.offre_a.pk])}#c{candidature.pk}",
            fetch_redirect_response=False,
        )
        notification_entreprise.refresh_from_db()
        self.assertTrue(notification_entreprise.lu)

    def test_compteur_et_tout_lire_cote_etudiant(self):
        c = self.candidature(self.etu1, self.offre_a)
        c.changer_statut("acceptee")
        c.changer_statut("refusee")
        self.client.force_login(self.user_e1)
        r = self.client.get(reverse("rechercher_offres"))
        self.assertEqual(r.context["cloche"]["non_lues"], 2)
        self.assertContains(r, "bell-count")
        self.client.post(reverse("notifications_tout_lire"))
        r = self.client.get(reverse("rechercher_offres"))
        self.assertEqual(r.context["cloche"]["non_lues"], 0)

    def test_cloche_cote_entreprise_et_isolation(self):
        c = self.candidature(self.etu1, self.offre_a)
        NotificationEntreprise.objects.create(entreprise=self.ent_a, candidature=c, message="Nouvelle")
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse("rechercher_offres")).context["cloche"]["non_lues"], 1)
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(reverse("rechercher_offres")).context["cloche"]["non_lues"], 0)
        self.client.post(reverse("notifications_tout_lire"))
        self.assertTrue(NotificationEntreprise.objects.get(candidature=c).lu is False)

    def test_visiteur_sans_cloche(self):
        r = self.client.get(reverse("rechercher_offres"))
        self.assertNotContains(r, "bell-btn")

    def test_tout_lire_exige_post(self):
        self.client.force_login(self.user_e1)
        self.assertEqual(self.client.get(reverse("notifications_tout_lire")).status_code, 405)


class JournalAdministrationTests(BaseRefonte):
    def test_actions_sont_journalisees(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("gestion_offre_action", args=[self.offre_a.id, "cloturer"]))
        self.client.post(reverse("gestion_utilisateur_activer", args=[self.user_e1.id]))
        actions = list(ActionAdmin.objects.values_list("action", flat=True))
        self.assertIn("Offre clôturée", actions)
        self.assertIn("Compte désactivé", actions)
        r = self.client.get(reverse("gestion_historique"))
        self.assertContains(r, "Offre clôturée")

    def test_historique_reserve_au_personnel(self):
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse("gestion_historique")).status_code, 403)


class PaginationEtCartesTests(BaseRefonte):
    def test_pagination_de_la_recherche(self):
        for i in range(14):
            self.offre(self.ent_a, f"Offre numéro {i}")
        r = self.client.get(reverse("rechercher_offres"), {"tous": "1"})
        self.assertEqual(len(r.context["offres"]), 12)
        r = self.client.get(reverse("rechercher_offres"), {"tous": "1", "page": 2})
        self.assertEqual(len(r.context["offres"]), 5)

    def test_aides_d_affichage_des_offres(self):
        o = self.offre(self.ent_a, "Test", date_limite=timezone.localdate() + timedelta(days=3))
        self.assertEqual(o.jours_restants(), 3)
        self.assertTrue(o.delai_urgent())
        self.assertEqual(o.anciennete(), "aujourd'hui")
        self.assertEqual(o.initiales(), "AL")
        self.assertTrue(0 <= o.teinte() < 360)

    def test_carte_affiche_delai_et_anciennete(self):
        r = self.client.get(reverse("rechercher_offres"))
        self.assertContains(r, "J-10")
        self.assertContains(r, "Publiée aujourd")


class IconesNotificationsTests(BaseRefonte):
    def test_type_titre_et_icone_selon_le_message(self):
        c = self.candidature(self.etu1, self.offre_a)
        c.changer_statut("acceptee")
        c.changer_statut("refusee")
        c.changer_statut("en_cours")
        par_cat = {n.categorie(): n for n in NotificationCandidature.objects.all()}
        self.assertEqual(par_cat["acceptee"].icone(), "bi-check-circle-fill")
        self.assertEqual(par_cat["acceptee"].couleur(), "ok")
        self.assertEqual(par_cat["refusee"].titre(), "Candidature refusée")
        self.assertEqual(par_cat["en_cours"].icone(), "bi-hourglass-split")

    def test_nouvelle_candidature_cote_entreprise(self):
        c = self.candidature(self.etu1, self.offre_a)
        n = NotificationEntreprise.objects.create(
            entreprise=self.ent_a, candidature=c, message="Awa Sow a postulé à l'offre « X »."
        )
        self.assertEqual(n.categorie(), "nouvelle")
        self.assertEqual(n.icone(), "bi-person-plus-fill")

    def test_icones_affichees_dans_la_cloche_et_la_page_candidatures(self):
        c = self.candidature(self.etu1, self.offre_a)
        c.changer_statut("acceptee")
        self.client.force_login(self.user_e1)
        r = self.client.get(reverse("mes_candidatures"))
        self.assertContains(r, "bi-check-circle-fill")
        self.assertContains(r, "Candidature acceptée")
        self.assertContains(r, "unread-dot")


class PagesProfessionnellesTests(BaseRefonte):
    def test_detail_offre_affiche_entreprise_et_offres_similaires(self):
        r = self.client.get(reverse("detail_offre", args=[self.offre_a.id]))
        self.assertContains(r, "L'entreprise")
        self.assertContains(r, "Offres similaires")
        self.assertIn(self.offre_a2, r.context["similaires"])
        self.assertNotIn(self.offre_a, r.context["similaires"])

    def test_visiteur_revient_sur_l_offre_apres_connexion(self):
        r = self.client.get(reverse("detail_offre", args=[self.offre_a.id]))
        self.assertContains(r, "connexion/?next=" + reverse("detail_offre", args=[self.offre_a.id]))

    def test_tableau_de_bord_admin_affiche_les_dernieres_actions(self):
        ActionAdmin.enregistrer(self.staff, "Offre validée", "Test")
        self.client.force_login(self.staff)
        r = self.client.get(reverse("gestion_tableau_bord"))
        self.assertContains(r, "Dernières actions")
        self.assertContains(r, "Offre validée")

    def test_offre_publiee_sans_validation_dans_le_texte(self):
        self.client.force_login(self.user_a)
        r = self.client.get(reverse("publier_offre"))
        self.assertContains(r, "visible immédiatement")


class MenuEntrepriseTests(BaseRefonte):
    def test_publier_une_offre_n_est_plus_dans_la_barre_de_navigation(self):
        import re
        self.client.force_login(self.user_a)
        html = self.client.get(reverse("tableau_bord_entreprise")).content.decode()
        entete = re.search(r"<header.*?</header>", html, re.S).group(0)
        self.assertNotIn("Publier une offre", entete)
        # Le bouton reste accessible dans l'espace entreprise.
        self.assertIn(reverse("publier_offre"), html)


class AmeliorationsTests(TestCase):
    """Courriels de notification, réinitialisation du mot de passe et export CSV."""

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user_e = User.objects.create_user("ent_x", "ent_x@example.com", "Motdepasse123!")
        self.ent = ProfilEntreprise.objects.create(
            utilisateur=self.user_e, nom="Entreprise X", email="ent_x@example.com",
            telephone="770000010", secteur="informatique")
        self.user_s = User.objects.create_user("etu_x", "etu_x@example.com", "Motdepasse123!")
        self.etu = ProfilEtudiant.objects.create(
            utilisateur=self.user_s, nom_complet="Étudiant X", email="etu_x@example.com",
            telephone="770000011")
        self.offre = Offre.objects.create(
            titre="Offre X", description="Desc", type_contrat="stage", localisation="Dakar",
            date_limite=timezone.localdate() + timedelta(days=10), statut="ouverte",
            profil_entreprise=self.ent)

    def test_courriel_etudiant_quand_le_statut_change(self):
        c = Candidature.objects.create(etudiant=self.etu, offre=self.offre)
        mail.outbox.clear()
        c.changer_statut("acceptee")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["etu_x@example.com"])
        self.assertIn("Acceptée", mail.outbox[0].body)

    def test_pas_de_courriel_si_statut_inchange(self):
        c = Candidature.objects.create(etudiant=self.etu, offre=self.offre)
        mail.outbox.clear()
        c.changer_statut("en_attente")
        self.assertEqual(len(mail.outbox), 0)

    def test_courriel_entreprise_quand_un_etudiant_postule(self):
        from offres import courriels
        c = Candidature.objects.create(etudiant=self.etu, offre=self.offre)
        mail.outbox.clear()
        courriels.nouvelle_candidature(c)
        self.assertEqual(mail.outbox[0].to, ["ent_x@example.com"])

    def test_une_panne_de_messagerie_ne_bloque_pas_le_changement_de_statut(self):
        c = Candidature.objects.create(etudiant=self.etu, offre=self.offre)
        with mock.patch("offres.courriels.send_mail", side_effect=OSError("SMTP indisponible")):
            self.assertTrue(c.changer_statut("refusee"))
        c.refresh_from_db()
        self.assertEqual(c.statut, "refusee")

    def test_mot_de_passe_oublie_envoie_un_lien(self):
        mail.outbox.clear()
        r = self.client.post(reverse("mot_de_passe_oublie"), {"email": "etu_x@example.com"})
        self.assertRedirects(r, reverse("mot_de_passe_envoye"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/mot-de-passe/reinitialiser/", mail.outbox[0].body)

    def test_mot_de_passe_oublie_ne_revele_pas_si_le_compte_existe(self):
        mail.outbox.clear()
        r = self.client.post(reverse("mot_de_passe_oublie"), {"email": "inconnu@example.com"})
        self.assertRedirects(r, reverse("mot_de_passe_envoye"))
        self.assertEqual(len(mail.outbox), 0)

    def test_lien_connexion_vers_mot_de_passe_oublie(self):
        self.assertContains(self.client.get(reverse("connexion")), reverse("mot_de_passe_oublie"))

    def test_section_equipe_affiche_les_cinq_membres(self):
        response = self.client.get(reverse("rechercher_offres"))
        self.assertContains(response, "L'équipe Kaay Job")
        self.assertContains(response, "Cheikhouna Ndiaye")
        self.assertContains(response, "Mbacke Ndiaye")
        self.assertContains(response, "Ngoné Faye")
        self.assertContains(response, "Moussa Ndiaye")
        self.assertContains(response, "Mariétou Sy")
        self.assertContains(response, "Membre de l'équipe projet")
        self.assertContains(response, 'class="team-list"', html=False)

    def test_candidature_refuse_un_fichier_non_pdf(self):
        fichier = SimpleUploadedFile(
            "cv.pdf",
            b"ceci n'est pas un PDF",
            content_type="application/pdf",
        )
        form = CandidatureForm(data={"lettre_motivation": "Motivation"}, files={"cv": fichier})
        self.assertFalse(form.is_valid())
        self.assertIn("cv", form.errors)

    def test_numero_etudiant_ne_peut_pas_appartenir_a_une_entreprise(self):
        form = ProfilEtudiantForm(
            data={
                "nom_complet": "Étudiant Modifié",
                "email": "etu_x@example.com",
                "telephone": self.ent.telephone,
                "niveau_etudes": "licence",
                "filiere": "Informatique",
                "annee_etudes": "2e",
                "competences": "",
            },
            instance=self.etu,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("telephone", form.errors)

    def test_export_csv_reserve_au_proprietaire_de_l_offre(self):
        Candidature.objects.create(etudiant=self.etu, offre=self.offre)
        url = reverse("exporter_candidatures", args=[self.offre.id])
        self.client.force_login(self.user_e)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        corps = r.content.decode("utf-8-sig")
        self.assertIn("Étudiant X", corps)
        self.assertIn("etu_x@example.com", corps)
        self.client.force_login(self.user_s)
        self.assertNotEqual(self.client.get(url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
