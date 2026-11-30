# Kaay Job — corrections appliquées

Cette archive contient le code du projet, sans la base de données locale ni les fichiers téléversés (CV et autres médias) afin de ne pas partager de données personnelles.

## Corrections
- Le tableau de bord entreprise n'affiche désormais dans « À traiter » que les candidatures en attente ou en cours d'étude.
- Le formulaire de contact compte aussi les tentatives invalides dans la limite anti-spam horaire, au lieu de compter seulement les messages envoyés avec succès.
- L'export CSV neutralise les cellules commençant par des caractères pouvant déclencher une formule dans un tableur.

## Démarrage sur Windows
1. Installer Python (version compatible Django) et ouvrir PowerShell dans le dossier du projet.
2. `python -m venv .venv`
3. ` .\.venv\Scripts\Activate.ps1` (ou ` .\.venv\Scripts\activate` selon le shell)
4. `pip install -r requirements.txt`
5. `python manage.py migrate`
6. `python manage.py createsuperuser`
7. `python manage.py runserver`
8. Ouvrir `http://127.0.0.1:8000/`

## Rapport d'audit

### Erreurs trouvées
- Aucun problème bloquant n'était détecté par `python manage.py check`.
- La fermeture d'une offre était accessible depuis une vue qui acceptait aussi les requêtes GET.
- L'espace entreprise ne proposait pas de suppression directe de ses propres offres.
- Plusieurs anciennes copies CSS, JavaScript, SVG et pages de ressources sans aucune référence avaient été conservées.

### Erreurs corrigées
- La clôture d'une offre est maintenant limitée aux requêtes POST.
- Une entreprise peut supprimer ses offres uniquement si elles lui appartiennent.
- La suppression est confirmée côté interface et couverte par un test automatisé.

### Pages améliorées
- Tableau de bord entreprise : ajout d'une action de suppression confirmée à côté des actions existantes.

### Fichiers modifiés
- `offres/views.py` : protection POST de la clôture et ajout de la suppression propriétaire.
- `offres/urls.py` : ajout de la route de suppression d'une offre.
- `offres/templates/offres/tableau_bord_entreprise.html` : ajout du bouton de suppression.
- `offres/tests.py` : test de suppression et protection de propriété.
- `CORRECTIONS_APPLIQUEES.md` : bilan des corrections.

### Fichiers supprimés et raison
- `offres/static/offres/kayjoop.css` : ancienne feuille de style sans aucune référence.
- `offres/static/offres/logo-kayjoop.svg` : ancien logo sans aucune référence.
- `offres/partials/offres/kayjoop.css` : copie non utilisée de l'ancien style.
- `offres/partials/offres/kayjoop.js` : copie non utilisée de l'ancien JavaScript.
- `offres/partials/offres/logo-kayjoop.svg` : ancienne copie du logo sans référence.
- `offres/partials/offres/hero-recrutement.svg` : ancienne illustration hors du dossier statique actif et sans référence.

### Fonctionnalités conservées
- Publication immédiate des offres.
- Recherche, filtres, détails et candidatures.
- Profils candidat et entreprise.
- Notifications et courriels.
- Téléchargement sécurisé des CV.
- Administration intégrée, historique et gestion des comptes.
- Protection des accès par rôle et propriété.

### Fonctionnalités améliorées
- Fermeture sécurisée des offres par POST.
- Suppression contrôlée des offres avec confirmation utilisateur.
- Nettoyage des actifs obsolètes vérifiés comme sans référence.

### Tests effectués
- `python manage.py check` : aucune erreur détectée.
- Suite Django complète : 115 tests exécutés, tous réussis.
- Tests ciblés de l'espace entreprise : 7 tests exécutés, tous réussis.

### Problèmes restant à résoudre
- L'infrastructure e-mail de production doit être configurée avec un serveur SMTP réel.
- Les fichiers utilisateurs doivent être stockés sur un stockage privé persistant en production.
- PostgreSQL est conseillé pour un vrai déploiement multi-utilisateurs.

### Recommandations
- Configurer les variables `DJANGO_EMAIL_BACKEND`, `DJANGO_FROM_EMAIL` et `DJANGO_CONTACT_EMAIL`.
- Utiliser HTTPS, une clé secrète unique et des sauvegardes régulières.
- Conserver les tests lors des prochaines évolutions et ajouter des tests visuels si l'interface évolue fortement.
