# DiaGuide

DiaGuide permet de poser des questions sur le diabète en français ou en anglais, par écrit ou à la voix. Les réponses s’appuient sur 34 documents et renvoient aux sources consultées. L’application fonctionne sur votre ordinateur avec Streamlit, FastAPI, Ollama et Neo4j.

> **Prototype universitaire en attente de validation clinique.** Utilisez des scénarios fictifs. Ne vous servez pas des réponses pour établir un diagnostic, modifier un traitement ou gérer une urgence.

## Démarrage rapide sous Windows

Installez [Docker Desktop](https://www.docker.com/products/docker-desktop/) et démarrez-le en mode conteneurs Linux. Prévoyez une connexion Internet et plusieurs gigaoctets d’espace libre pour le premier démarrage. Une carte graphique NVIDIA est facultative. Sur processeur, les réponses peuvent prendre plus d’une minute.

### 1. Télécharger le projet

Sur GitHub, choisissez **Code → Download ZIP**, puis extrayez toute l’archive dans un dossier. Si vous utilisez Git, vous pouvez aussi ouvrir PowerShell et exécuter cette commande.

```powershell
git clone --depth 1 https://github.com/kayzo001/DiaGuide.git
```

Le téléchargement ZIP et la commande ci-dessus récupèrent uniquement la version actuelle. Pour travailler avec tout l’historique, retirez `--depth 1`.

### 2. Lancer l’application

Au premier lancement, DiaGuide télécharge les deux voix Piper depuis Hugging Face (environ 126 Mo) et vérifie leurs empreintes SHA-256. Les lancements suivants réutilisent les fichiers valides. En cas d’interruption, relancez le programme.

1. Ouvrez le dossier qui contient `docker-compose.yml` et double-cliquez sur **Lancer_DiaGuide.cmd**.
2. À la demande du programme, choisissez un mot de passe administrateur de 10 caractères minimum. Le script crée le fichier local `.env`, prépare Neo4j et télécharge les modèles nécessaires.
3. Attendez le message de démarrage, puis ouvrez **[DiaGuide dans votre navigateur](http://localhost:8501)**.

Conservez le fichier `.env` sur votre ordinateur. Ne partagez ni ce fichier, ni vos conversations, ni vos enregistrements.

### 3. Poser une question

Essayez « Quels sont les symptômes du diabète de type 2 ? », puis « Et chez les adultes ? ». Consultez les sources sous la réponse. Pour utiliser la voix, autorisez l’accès au microphone et vérifiez la transcription avant l’envoi.

## Arrêter et relancer DiaGuide

Pour arrêter les services, ouvrez PowerShell dans le dossier du projet et exécutez la commande suivante.

```powershell
docker compose down
```

Pour relancer l’application, démarrez Docker Desktop et double-cliquez de nouveau sur **Lancer_DiaGuide.cmd**. Les modèles et la base locale sont conservés dans les volumes Docker.

Si la page ne s’ouvre pas, vérifiez [l’état des services](http://localhost:8000/ready) et consultez le [guide de démarrage](START.md), notamment en cas de conflit avec une autre installation d’Ollama. La [documentation de l’API](http://localhost:8000/docs) est disponible une fois les services démarrés.

## Données et conditions d’utilisation

Les documents ont des conditions de réutilisation différentes. Consultez [l’inventaire des sources](data/v3/sources_inventory.csv) avant toute redistribution.

## Structure du projet

| Dossier | Contenu |
|---|---|
| `diaguide/` et `ui/` | API, recherche, sécurité, synthèse vocale et interface Streamlit |
| `data/v3/` | 34 documents découpés en 1 047 passages, inventaire, relations et revue |
| `index-v3/` et `cypher/` | Index TurboVec, schéma Neo4j et règles initiales |
| `scripts/` et `requirements/` | Installation des voix, export du registre et dépendances |
| `tests/`, `testset/` et `eval/` | Tests automatisés, jeux de questions et évaluation |
| `docs/` | Guides techniques et suivi de la validation médicale |

Les voix et les résultats sont générés localement dans `voices/` et `results/`. Le [guide de démarrage](START.md) explique comment vérifier les voix ou les réinstaller.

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
