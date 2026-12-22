# Veille documentaire et publication médicale

## Consulter les éditions

Le lanceur Windows exécute `python -m diaguide.graph load`. Chaque chargement conserve dans Neo4j une empreinte par document, incluant le texte et ses métadonnées. Dans **admin → Documents → Veille documentaire**, les versions remplacées apparaissent comme archives. L’empreinte et les métadonnées restent consultables, sans copie historique intégrale du texte. Conserver les sauvegardes avant tout changement de corpus.

Le tableau signale les dates inconnues, futures ou vieilles d’au moins cinq ans. Ce délai est un choix de suivi documentaire. Il ne détermine pas la validité clinique. Deux éditions doivent partager organisme, langue, titre et lien normalisés ou un identifiant explicite `metadata.series` commun dans un corpus préparé avant indexation. Séparer les éditions régionales et donner à chaque édition comparée un `doc_id` distinct. Pour les comparer, les deux textes doivent être présents dans le corpus actif. La revue distingue les dates, les populations, les actions et les exceptions reconnues. La date seule ne tranche aucun désaccord.

## Contrôler les liens des éditeurs

Pour un relevé ponctuel sur l’installation Docker locale, exécuter `docker compose run --rm --no-deps api python -m diaguide.watch`. Pour activer les relevés hebdomadaires, exécuter `docker compose --profile watch up -d --build source-watch`. La commande `docker compose --profile watch stop source-watch` suspend ce service. Il doit rester lancé pour effectuer les contrôles suivants.

La veille consulte uniquement les liens HTTPS des hôtes autorisés et ignore les documents retirés. Elle conserve dans `index-v3/source-watch.json` les changements d’empreinte PDF, de titre HTML ou de dates déclarées et les erreurs. Le premier relevé HTML sert de référence. Vérifier les alertes auprès de l’éditeur, y compris les pages inaccessibles. Une modification sans changement de métadonnées ou une nouvelle publication sur une autre adresse peut passer inaperçue. Aucun texte distant ne remplace les sources du chatbot.

## Retrouver un passage

Chaque citation contient le document, son année, la section disponible et l’identifiant du passage. Pour quatre PDF, `data/v3/pages.json` associe les portions reconnues à des pages physiques du fichier. Le numéro imprimé peut différer. Une paraphrase peut renvoyer à plusieurs pages du passage. Une source HTML ou un passage sans correspondance reste sans pagination inventée.

Pour reconstruire la table, installer `pypdf` dans un environnement de préparation et lancer `python -m scripts.map_pages DOSSIER` avec tous les fichiers originaux nommés `DOC_ID.pdf`. Cette commande régénère la table entière. Une suite de douze mots normalisés doit identifier une page unique dans le PDF. Vérifier l’édition et les empreintes avant diffusion.

## Examiner puis publier

1. Relire les formulations et les preuves dans **Validation médicale**. La version 3 de l’extraction demande une réponse structurée, contrôle les rôles et l’ordre des termes et écarte les phrases ambiguës. Elle peut manquer des formulations complexes. Les propositions restent en attente. Essai limité avec `docker compose run --rm api python -m diaguide.graph extract --limit 1`.
2. Enregistrer les changements avec **À préciser**, puis faire confirmer la formulation exacte et ses conditions par le médecin. Conserver l’attestation signée dans le système habilité. Un ancien avis sans empreinte de preuve nécessite une nouvelle revue.
3. Configurer un secret distinct pour le responsable de diffusion. Générer le hachage bcrypt avec `docker compose run --rm --no-deps api python -m diaguide.admin`. Placer le hachage entre apostrophes dans `PUBLICATION_PASSWORD_HASH` du fichier local `.env`, puis recréer le service API. Une valeur vide désactive les opérations de publication et de retrait. Ne jamais partager ce fichier.
4. Sous **Publication contrôlée et retraits**, vérifier le texte, le médecin et la source. Saisir le nom du responsable, la référence de l’attestation et le secret de diffusion, puis confirmer **Publier**. Le tableau conserve chaque événement. Les identités sont déclaratives. Le logiciel ne vérifie ni la signature ni l’habilitation professionnelle.
5. Pour suspendre une publication, sélectionner **Tous les états**, puis **Uniquement les dossiers publiés** et **Retirer** avec un motif. Un nouvel avis désactive aussi la publication. Les propositions de sécurité et d’acidocétose sont exclues de ce circuit.

Seule la génération documentaire ordinaire en mode protégé reçoit une formulation publiée, avec sa source déjà retrouvée et les preuves encore valides. Les contrôles de citations et de nombres restent actifs. La publication ne modifie ni les fichiers originaux, ni les alertes, ni les comparaisons dédiées. La revue clinique de l’ensemble du prototype reste nécessaire.
