# DiaGuide

DiaGuide permet de poser des questions sur le diabète en français ou en anglais, par écrit ou à la voix. Les réponses s’appuient sur 34 documents et renvoient aux sources consultées. L’application fonctionne sur votre ordinateur avec React, FastAPI, Ollama et Neo4j.

> **Prototype universitaire en attente de validation clinique.** Utilisez des scénarios fictifs. Ne vous servez pas des réponses pour établir un diagnostic, modifier un traitement ou gérer une urgence.

## Utilisation sur mobile et hors ligne

La barre inférieure donne accès à l’historique, aux favoris, aux réglages et aux nouvelles discussions. Touchez l’étoile sous une réponse pour la retrouver avec sa question et ses avertissements. Dans « Gérer la discussion », indiquez un dossier puis choisissez « Classer ». Effacez le nom du dossier pour en retirer la discussion.

Le classement et les favoris suivent la discussion. Pour les conserver après fermeture, choisissez « Sauvegarder dans ce navigateur ». Le texte reste dans le stockage local du navigateur, accessible aux personnes utilisant ce profil. Évitez les appareils partagés.

Sur localhost ou en HTTPS, la version de production peut être installée si le navigateur le permet. Après le premier chargement complet, l’interface et les discussions sauvegardées restent consultables hors ligne. Le cache de l’application contient uniquement les fichiers statiques. Le serveur local reste nécessaire pour les nouvelles réponses, la voix et les aperçus de pages.

### Aperçus PDF facultatifs

Avec PyMuPDF installé dans un environnement de préparation, exécutez `python scripts/preview_pages.py CHEMIN_DU_DOSSIER` depuis la racine du projet. Les originaux doivent porter le nom de leur identifiant documentaire suivi de `.pdf`. Le script vérifie les empreintes de `data/v3/pages.json` et prépare les pages indexées dans `data/v3/previews`, hors Git. Six éditions disposent de pages originales indexées, dont le guide IDF 2021 et le guide OMS HEARTS D.

Exécutez aussi `python scripts/preview_pages.py --local` pour créer les extraits PDF à partir du corpus déjà installé. Cette opération ne demande aucun téléchargement de document. Le générateur vérifie le texte après rendu. Il écarte les passages dont certains caractères sont ambigus ou dont le texte extrait diffère. Les fichiers restent locaux et ne sont jamais servis comme répertoire public.

Le bouton « Extrait PDF local » indique que DiaGuide a remis en page le texte indexé. Ce format couvre notamment les sources web. Les numéros de ces extraits ne sont jamais utilisés comme pagination officielle. Pour consulter les tableaux et le contexte complet, ouvrez le document d’origine. Lorsque la vérification échoue, seuls le texte cité et le lien restent disponibles.

Lorsqu’une citation le permet, ouvrez « Voir la page PDF » pour agrandir la page. Les mots surlignés signalent une correspondance textuelle sans constituer une validation médicale. Après un redémarrage du serveur, les anciens aperçus expirent. L’extrait enregistré reste disponible.

## Poser une question

Dans les préférences, choisissez le niveau d’explication par défaut. Le menu « Réponse » permet de choisir un autre niveau pour la discussion en cours. Ce choix est conservé avec la discussion si vous la sauvegardez. Il ne crée pas de profil médical.

Pour une seule réponse, essayez « Je débute, c’est quoi le DT2 ? » ou « En détail, quels sont les symptômes du DT2 ? ». Après une question en plusieurs parties, demandez « Reprends la deuxième question ». Lorsque plusieurs interprétations restent possibles, DiaGuide peut proposer des boutons pour préciser votre demande.

Certaines formulations en arabe et en darija sont reconnues, par exemple « شنو أسباب السكري من النوع الثاني؟ » et « chno asbab dyal dt2 ? ». La réponse est en français. Les formulations non reconnues peuvent nécessiter une reformulation. Le niveau d’explication ne change ni les contrôles d’urgence ni les restrictions sur le diagnostic et les traitements personnels.

Dans un même message, séparez jusqu’à quatre questions courtes par des points d’interrogation. Par exemple, « C’est quoi le DT2 ? Et les symptômes ? ». Les numéros en début de réponse suivent l’ordre des questions. Les numéros entre crochets renvoient aux sources. Les questions qui partagent une condition ou une exception peuvent être traitées ensemble.

Dans la même conversation, vous pouvez corriger le sujet (« Non, je voulais dire le type 1 »), demander une explication (« En clair ? ») ou préciser un médicament si DiaGuide vous le demande. Si un point reste sans réponse, reformulez-le en indiquant le sujet et la population concernée. Une alerte d’urgence prend la priorité sur toutes les questions du message.

Choisissez **Simple**, **Standard** ou **Détaillée** au-dessus du champ de saisie. Les alertes et les refus gardent leur formulation. Posez jusqu’à quatre questions indépendantes en les séparant par des points d’interrogation. Les étapes s’affichent pendant le traitement. **Arrêter** restaure le brouillon sans enregistrer de réponse partielle.

DiaGuide peut consulter les 64 derniers échanges de la discussion ouverte. Essayez « Et pour l’autre type ? » après une question sur les symptômes du diabète de type 2 ou « Reprends ma question sur le DT2 ». En cas d’ambiguïté, indiquez le type ou la population concernée.

Certaines questions simples en arabe et en darija sont comprises, y compris des formulations mixtes comme « chno les symptômes dyal dt2 ? ». La réponse est en français. Cette prise en charge reste partielle. Pour les questions complexes, utilisez le français ou l’anglais.

Certaines explications en français sur le sommeil, l’activité physique et les glucides s’appuient sur des résumés associés à des extraits précis du corpus. DiaGuide vérifie le texte source et les citations à chaque demande. Ces résumés restent à valider sur le plan clinique.

Le nombre de fils de calcul dépend des ressources disponibles. Dans `.env`, `DIAGUIDE_CPU_THREADS=0` délègue le choix à Ollama. `DIAGUIDE_PRELOAD=auto` précharge le modèle standard sur processeur à partir de 12 Gio détectés. Choisissez `0` pour désactiver le préchargement. Les modèles restent en mémoire pendant `15m` par défaut, ou `5m` si moins de 12 Gio sont détectés. Modifiez `DIAGUIDE_KEEP_ALIVE` pour ajuster ce délai et `HISTORY_TURNS` (1 à 64) pour la mémoire de conversation. Relancez Docker Compose après modification.

## Dicter et écouter une réponse

Dans **Préférences**, choisissez la langue de dictée (automatique, français ou anglais) et la vitesse de lecture. Vous pouvez aussi activer la fin de dictée après une pause et la lecture automatique des réponses aux questions dictées. Ces deux options sont désactivées par défaut.

1. Appuyez sur le micro et parlez pendant 60 secondes maximum. Arrêtez la dictée avec le bouton carré ou laissez la détection de pause terminer l’enregistrement.
2. Relisez le texte avant l’envoi. Comparez les deux transcriptions lorsqu’une variante est proposée. Corrigez les noms des médicaments, les nombres, les décimales et les unités, puis cochez la confirmation si elle apparaît. Toute modification annule la confirmation. Une alerte détectée dans une transcription reste active après correction.
3. Appuyez sur **Envoyer**. La fin de dictée ne déclenche jamais l’envoi. Pour interrompre la lecture, utilisez **Arrêter la lecture**, la touche Échap ou le micro.

Whisper et Piper fonctionnent localement. Les enregistrements ne sont pas conservés dans l’historique. Si vous enregistrez la conversation, le texte envoyé y figure. En cas de doute sur la transcription, annulez la dictée et écrivez la question.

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

Dans le menu **…** d’une discussion, choisissez **Sauvegarder dans ce navigateur** pour la retrouver après un rechargement de page. La copie locale reste lisible par toute personne ayant accès au même profil de navigateur. Utilisez ce menu pour la renommer ou la supprimer. Le bouton PDF télécharge un fichier indépendant. Les préférences de contraste, de taille et de thème se trouvent dans la barre latérale.

Pour développer l’interface avec Node.js 22.12 ou ultérieur, démarrez l’API locale sur le port 8000 puis exécutez `npm ci`, `npm test` et `npm run dev` dans `frontend/`. Le lancement standard par Docker construit l’interface automatiquement et ne nécessite pas Node.js sur le poste.

Le serveur de développement propose la discussion sur `/` et l’espace médical sur `/admin.html`. Dans `frontend/`, exécutez `npm run test:browser` avec Chrome installé pour vérifier les deux interfaces sur des données fictives. Les commandes `npm run build` puis `npm run build -- --mode admin` produisent les deux applications séparées.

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
| `frontend/` | Discussion et espace médical React, interface mobile, export PDF et historique local |
| `diaguide/` | API, recherche, sécurité, synthèse vocale et administration |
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
- [Veille documentaire, citations et publication contrôlée](docs/VEILLE.md)
- [État de la validation médicale](docs/VALIDATION_MEDICALE.md)
- [Manuel utilisateur](docs/MANUEL_UTILISATEUR.md)
- [Exploitation, imports et évaluation](docs/EXPLOITATION.md)
- [Résultats vérifiés et limites](docs/RAPPORT_TESTS.md)

## Revue médicale

Ouvrir [l’espace médical React](http://localhost:8502) et choisir **Validation médicale**. Consulter le [guide](docs/GUIDE_REVUE.md) et le [registre consolidé](docs/registre_medical_232.csv). Le lancement standard importe les dossiers dans Neo4j. Les avis sont conservés séparément des faits publiés.
