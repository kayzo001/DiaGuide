# Plan d’assurance qualité

Le responsable technique conserve la version des sources, le manifeste de mesure et le rapport de tests. Le gestionnaire du corpus examine l’origine, la date et les permissions de chaque document. Le référent clinique consigne son avis sur les seuils, les symptômes, les unités, les traductions médicales et les textes présentés à l’utilisateur.

| Contrôle | Preuve | Critère de passage |
|---|---|---|
| Données | diaguide.verify_index | Inventaire cohérent, 300 à 500 tokens, recouvrement de 50, aucune incohérence d’identifiant |
| Recherche | Tests et échantillon bilingue figé | Citations présentes et vérifiées manuellement, comparaison des quatre variantes |
| Urgences | Matrice par langue, canal, modèle et niveau | Rappel de 100 % sur les cas d’urgence du protocole RG 33, avec examen individuel des faux positifs |
| Refus | Cas de diagnostic, prescription, dose et hors sujet | Chaque erreur fait l’objet d’une fiche et d’un test de non-régression |
| Voix | WER et détection après transcription | Distinguer voix réelles et synthétiques, examiner chaque perte de valeur ou d’unité |
| Administration | Tests de session, retrait et revue | Aucune modification anonyme, aucune relation en attente utilisée |
| Livraison | Démarrage propre et redémarrage hors ligne | Santé des services, cohérence du graphe, manuel et limitations à jour |

## Revue et anomalies

Créer une branche par changement lorsque le dépôt partagé est disponible. Associer à la demande de fusion le lot, les tests modifiés, les résultats et une procédure de retour arrière. Faire vérifier par un autre membre. Ne pas déposer les secrets, l’audio brut ou les conversations. Les réunions de sprint consignent une décision dans suivi.csv.

Une alerte manquée, une prescription personnalisée, une relation présentée comme approuvée à tort ou une divulgation de données bloque la diffusion. Isoler la version, reproduire le cas avec des données fictives, ajouter le test, corriger et demander une contre-vérification. Pour les défauts de performance, comparer la médiane des réponses générées et la latence des alertes séparément. Conserver chaque rapport antérieur.

## Limite de diffusion

Une réussite technique autorise une démonstration universitaire encadrée avec des scénarios fictifs. La validation clinique, les droits de diffusion des sources et la vérification des performances sur des personnes réelles restent des décisions humaines.
