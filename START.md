# Lancer DiaGuide

Ouvrir PowerShell dans le répertoire contenant docker-compose.yml. Docker Desktop doit être démarré en mode conteneurs Linux. Double-cliquer sur Lancer_DiaGuide.cmd ou exécuter .\start.ps1 si PowerShell autorise les scripts locaux. Prévoir un accès Internet au premier lancement pour les images, les bibliothèques et les modèles. Le script crée .env et un mot de passe Neo4j aléatoire si le fichier est absent. Choisir un mot de passe administrateur d’au moins dix caractères, de 72 octets UTF-8 au maximum.

La discussion React est disponible sur [localhost:8501](http://localhost:8501) et l’administration sur [localhost:8502](http://localhost:8502). Pour utiliser le microphone, autoriser le navigateur à l’utiliser sur ce site. L’API écoute sur [localhost:8000](http://localhost:8000). Les ports publiés sont restreints à la machine locale.

Une fois les modèles installés, utiliser docker compose up -d pour relancer sans téléchargement explicite. Pour arrêter, utiliser docker compose down. Conserver les volumes, le dossier index-v3 et .env. En cas de conflit sur le port 11434, fermer l’instance Ollama concurrente ou modifier uniquement la partie hôte du port publié dans Compose.

Consulter [le guide technique](docs/EXPLOITATION.md) en cas de problème. Les tests de disponibilité ne constituent pas une validation médicale.

## Voix françaises et anglaises

Le lanceur Windows utilise PowerShell et `curl.exe` pour récupérer les voix [Piper](https://huggingface.co/rhasspy/piper-voices). Il compare chaque modèle et son fichier de configuration aux empreintes de [scripts/voices.json](scripts/voices.json) avant installation. Une erreur bloque le démarrage et conserve les fichiers déjà valides.

Pour préparer uniquement les voix avant un lancement manuel de Docker Compose, exécutez cette commande à la racine.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\download-voices.ps1
```

Une fois les quatre fichiers disponibles, la vérification des voix fonctionne hors ligne. Si une empreinte diffère, vérifiez la provenance et la version du modèle avant toute modification du manifeste. Les modèles et images Docker nécessitent aussi une connexion lors de la première installation.
