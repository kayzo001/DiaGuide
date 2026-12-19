# DiaGuide · Prototype universitaire

DiaGuide cherche des informations sur le diabète dans un corpus bilingue. La version actuelle utilise **Streamlit**, FastAPI, Ollama et Neo4j. Les règles d’urgence, les réponses et les relations médicales attendent une validation humaine. Utiliser uniquement des scénarios fictifs pour les essais.

## Installation pour les contributeurs

1. Acceptez l’invitation GitHub puis installez Git et Docker Desktop avec les conteneurs Linux.
2. Ouvrez PowerShell dans un dossier de travail et lancez ces commandes.

```powershell
git clone https://github.com/kayzo001/DiaGuide.git
cd DiaGuide
.\Lancer_DiaGuide.cmd
```

3. Choisissez votre propre mot de passe administrateur (10 caractères minimum). Les images Docker et les modèles Ollama et Whisper nécessitent plusieurs Go et une connexion Internet au premier démarrage.
4. Ouvrez [DiaGuide](http://localhost:8501) puis essayez « Quels sont les symptômes du diabète de type 2 ? ». Consultez [le guide de démarrage](START.md) en cas de conflit de ports.

Le dépôt contient les 34 documents traités, les index et les voix locales. Chaque poste reconstruit sa propre base Neo4j. Les avis cliniques restent en attente. Réservez les documents à l’équipe universitaire et vérifiez les conditions de chaque source dans [l’inventaire](data/v3/sources_inventory.csv) avant toute redistribution.

Pour contribuer, créez une branche avec `git switch -c ma-modification`, vérifiez les fichiers avec `git status`, puis ouvrez une pull request. Gardez les identifiants, conversations, enregistrements et sauvegardes hors du dépôt.

## Démarrage

Sous Windows, démarrer Docker Desktop et double-cliquer sur **Lancer_DiaGuide.cmd**. On peut aussi utiliser PowerShell depuis la racine du projet

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\start.ps1
~~~

Le premier démarrage prépare les modèles et demande un mot de passe administrateur. Conserver le fichier local .env. Les démarrages suivants réutilisent les volumes. L’interface est disponible sur [localhost:8501](http://localhost:8501). Consulter [la disponibilité technique](http://localhost:8000/ready) et [le contrat de l’API](http://localhost:8000/docs). Arrêter avec la commande suivante.

~~~powershell
docker compose down
~~~

## État des données

| Élément actif | Rôle |
|---|---|
| data/v2/step2_clean | Textes nettoyés de 34 documents |
| data/bge-m3-tokenizer.json | Tokenizer local BAAI/bge-m3 |
| data/v3/chunks.jsonl | 1 047 passages avec identifiants liés au contenu |
| data/v3/sources_inventory.csv | Métadonnées et nombres de passages |
| data/v3/candidates.json | Relations proposées et passages à examiner |
| index-v3 | Embeddings et index TurboVec associés au corpus v3 |
| graph_v3 | Volume Neo4j créé par Compose, alimenté par diaguide.graph |
| results/v3 | Expériences identifiées par un manifeste |

Les données v2, le dossier index, le fichier sources_inventory.csv à la racine, backup/neo4j.dump et les résultats initiaux sont conservés pour la traçabilité. Ne pas restaurer cette ancienne base dans graph_v3. Le rapport historique correspond à un autre corpus et à un protocole différent.

## Documentation de référence

- [Révision du plan et décisions](docs/PLAN_1_2.md)
- [Analyse, architecture et UML](docs/CONCEPTION.md)
- [Plan d’assurance qualité](docs/PAQ.md)
- [État de la validation médicale](docs/VALIDATION_MEDICALE.md)
- [Manuel utilisateur](docs/MANUEL_UTILISATEUR.md)
- [Exploitation, imports et évaluation](docs/EXPLOITATION.md)
- [Résultats vérifiés et limites](docs/RAPPORT_TESTS.md)

## Revue médicale

Dans Streamlit, ouvrir **admin → Validation médicale**. Consulter le [guide](docs/GUIDE_REVUE.md) et le [registre consolidé](docs/registre_medical_232.csv). Le lancement standard importe les dossiers dans Neo4j. Les avis sont conservés séparément des faits publiés.
