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

Les fichiers uploadés et la base locale de l'archive originale n'ont pas été inclus. Les tests Django n'ont pas pu être exécutés dans l'environnement de correction car Django n'était pas installé et l'installation réseau était indisponible. Le contrôle de compilation Python a réussi.
