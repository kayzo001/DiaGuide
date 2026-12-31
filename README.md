# DiaGuide

DiaGuide répond à des questions générales sur le diabète, en français ou en anglais, par écrit ou à la voix. Les réponses s’appuient sur 36 documents d’organismes de santé et affichent leurs sources. Tout fonctionne sur votre ordinateur, sans envoyer vos questions à un service externe.

> **Prototype universitaire en attente de validation médicale.** Utilisez des scénarios fictifs. DiaGuide ne remplace pas un médecin. Ne vous servez pas des réponses pour établir un diagnostic, modifier un traitement ou gérer une urgence. L’absence d’alerte ne permet pas d’écarter une urgence.

![Page d’accueil de DiaGuide](docs/accueil.png)

## Ce que fait DiaGuide

- **Réponses avec sources.** Chaque réponse documentaire renvoie aux passages utilisés. Si l’information manque, DiaGuide répond « Je ne sais pas ».
- **Alertes d’urgence.** Certains signes et certaines valeurs de glycémie affichent une alerte avant toute réponse. Des règles fixes agissent d’abord, puis le modèle d’IA relit le message.
- **Refus.** DiaGuide ne donne ni diagnostic, ni dose, ni changement de traitement.
- **Réponses fixes.** Vingt-huit questions fréquentes reçoivent un texte préparé à l’avance et lié à des citations exactes. Aucun médecin ne les a encore validées.
- **Voix.** La dictée et la lecture audio fonctionnent localement.
- **Espace médical.** Une interface séparée sert à relire les contenus et à consigner les avis.

## Installer et lancer (Windows)

Il faut [Docker Desktop](https://www.docker.com/products/docker-desktop/), une connexion Internet et plusieurs gigaoctets d’espace libre pour le premier démarrage. Une carte graphique NVIDIA est facultative. Sur processeur, certaines réponses prennent plus d’une minute.

1. Démarrez Docker Desktop en mode conteneurs Linux.
2. Téléchargez le projet : **Code → Download ZIP**, puis extrayez toute l’archive. Avec Git, utilisez cette commande.

   ```powershell
   git clone --depth 1 https://github.com/kayzo001/DiaGuide.git
   ```

3. Dans le dossier du projet, double-cliquez sur **Lancer_DiaGuide.cmd**.
4. Choisissez un mot de passe administrateur d’au moins 10 caractères. Le script crée le fichier `.env` et télécharge les modèles et les voix.
5. Ouvrez [DiaGuide](http://localhost:8501) et essayez « Quels sont les symptômes du diabète de type 2 ? ».

Ne partagez ni le fichier `.env`, ni vos conversations, ni vos enregistrements.

Pour arrêter DiaGuide, exécutez cette commande dans le dossier du projet.

```powershell
docker compose down
```

Pour le relancer, démarrez Docker Desktop, puis double-cliquez de nouveau sur **Lancer_DiaGuide.cmd**. En cas de problème, consultez le [guide de démarrage](START.md) et [l’état des services](http://localhost:8000/ready).

| Adresse locale | Contenu |
|---|---|
| [localhost:8501](http://localhost:8501) | Discussion |
| [localhost:8502](http://localhost:8502) | Espace médical et administration |
| [localhost:8000/docs](http://localhost:8000/docs) | Documentation de l’API |

## État du projet

Les contrôles automatiques réussissent et leurs résultats figurent dans le [rapport de tests](docs/RAPPORT_TESTS.md). Il reste ces étapes.

- Validation médicale, à partir du [dossier médecin](docs/dossier_medecin.docx) et de la [relecture des 20 références françaises](docs/relecture_references_fr.xlsx).
- Essais avec de vraies voix et installation sur un poste vierge.
- Nouvelle évaluation sur 100 questions, après les corrections du médecin. Celle du 31 décembre 2026 est dans le [rapport de tests](docs/RAPPORT_TESTS.md).

**Limites connues.** Les règles d’alerte n’ont pas été validées par un médecin et ne couvrent pas toutes les urgences. Les conseils sur la conservation de l’insuline et l’avion viennent de sources américaines : la notice du produit et la compagnie aérienne restent la référence.

## Structure du projet

| Dossier | Contenu |
|---|---|
| `frontend/` | Discussion et espace médical (React) |
| `diaguide/` | API, recherche, sécurité, voix et administration (Python, FastAPI) |
| `data/v3/` | 36 documents découpés en 1 051 passages, inventaire, relations et revue |
| `index-v3/`, `cypher/` | Index de recherche TurboVec, schéma Neo4j et règles initiales |
| `tests/`, `testset/`, `eval/` | Tests automatisés, jeux de questions et évaluation |
| `scripts/`, `requirements/` | Outils de préparation et dépendances |
| `docs/` | Documentation, rapport de tests et validation médicale |

Les dossiers `voices/` et `results/` sont créés localement et ne sont pas publiés.

## Documentation

**Utiliser** : [manuel d’utilisation](docs/MANUEL_UTILISATEUR.md) · [guide de démarrage](START.md)

**Valider** : [état de la validation médicale](docs/VALIDATION_MEDICALE.md) · [guide du médecin](docs/GUIDE_REVUE.md) · [registre des 232 dossiers](docs/registre_medical_232.csv) · [veille et publication](docs/VEILLE.md)

**Comprendre et développer** : [conception et architecture](docs/CONCEPTION.md) · [exploitation et évaluation](docs/EXPLOITATION.md) · [temps de réponse sur processeur](docs/PERFORMANCE_CPU.md)

**Suivre le projet** : [rapport de tests](docs/RAPPORT_TESTS.md) · [assurance qualité](docs/PAQ.md) · [révision du plan](docs/PLAN_1_2.md) · [suivi des lots](docs/suivi.csv) · [cahier des charges](docs/Cahier_des_charges_DiaGuide.docx) · [plan de développement](docs/DiaGuide_Plan_de_developpement.docx)

## Sources et conditions d’utilisation

Les textes du CDC et de la FDA sont gratuits sur leurs sites. Leur utilisation ne signifie pas que ces organismes ou le gouvernement américain soutiennent DiaGuide.

Les documents ont des conditions de réutilisation différentes, et certaines autorisations restent à obtenir. Consultez [l’inventaire des sources](data/v3/sources_inventory.csv) et la [revue des droits](docs/sources_revue.csv) avant toute redistribution.
