# DiaGuide · Guide de revue médicale

**Version universitaire.** Les 232 dossiers sont des hypothèses à examiner. Aucun de ces enregistrements ne constitue un avis signé. Ne saisir aucune donnée de patient.

## Accès

Lancer `Lancer_DiaGuide.cmd` dans le projet Windows. Ouvrir [l’espace médical React](http://localhost:8502), se connecter puis ouvrir **Validation médicale**. Le tableau utilise les droits administrateur existants. L’identité et la qualification sont déclarées. L’application ne vérifie ni identité professionnelle ni signature électronique. Organiser l’accès avec le responsable du projet et conserver l’attestation signée selon la procédure de l’établissement.

## Ordre de lecture

| Dossiers | Nombre | Décision attendue |
|---|---:|---|
| Urgence | 9 | Examiner deux seuils et sept relations de signes. Vérifier unités, opérateurs, combinaisons et critères de déclenchement. RG 09 comporte un écart signalé entre le prototype et la référence HAS. |
| Acidocétose | 4 | Examiner DG-0214 à DG-0217. Distinguer signe possible et critère suffisant d’alerte. |
| Autres P1 | 106 | Examiner en premier les indications sensibles, les effets indésirables, la grossesse et les limites liées aux populations. |
| P2 | 113 | Examiner ensuite les autres dossiers et les rapprochements terminologiques. |

P1 est une priorité documentaire. Le registre de sécurité séparé inclut aussi les textes français et anglais, les contacts d’urgence au Maroc, les unités, les transcriptions et les références françaises. Ces éléments rédactionnels ne sont pas des relations supplémentaires.

## Rendre un avis

1. Rechercher un identifiant DG, un concept ou une source. Pour les urgences, filtrer sur « Urgence ». Le sélecteur de page permet de parcourir la liste et le champ « Ouvrir un dossier » affiche son détail.
2. Comparer les formulations initiales, la proposition et ses restrictions. Examiner chaque passage et ouvrir le document complet, en particulier pour les tableaux, les essais et les recommandations anciennes. Une variante sert à retrouver le dossier. Une mention voisine reste indépendante. Aucune décision n’est propagée aux liens archivés.
3. Sélectionner le passage principal avant de remplir le formulaire. Préciser les autres références dans la justification. Vérifier la population, le type de diabète, le sens du lien, les réserves et l’applicabilité au Maroc.
4. Pour une modification, saisir la nouvelle formulation avec ses conditions et enregistrer « À préciser ». Relire ensuite la proposition enregistrée et consigner « Approuvé », « Rejeté » ou une nouvelle demande de précision. Si les termes regroupés ont des portées différentes, demander une séparation et citer les identifiants.
5. Compléter identité, qualification, édition, page ou section et justification. Cocher la confirmation et enregistrer. Après une modification concurrente, actualiser et relire avant de soumettre.
6. Exporter les avis dans « Registre et export des avis ». Le CSV initial est un modèle hors ligne. Le modifier ne met pas Neo4j à jour. Un passage retiré bloque toute nouvelle décision jusqu’à réexamen.

## Portée

Les 236 enregistrements médicaux initiaux sont regroupés en 223 dossiers. Ils comprennent 55 relations, 164 propositions corrigées et 4 dossiers d’acidocétose. Les 114 rapprochements comprennent 85 variantes et 29 voisins. Les 472 exclusions et les 190 hypothèses sans preuve suffisante sont archivées. Ne les rouvrir qu’avec de nouvelles preuves. Les nouvelles extractions apparaissent séparément et peuvent faire augmenter le nombre de dossiers.

L’historique est horodaté et attaché à une version de la proposition. Un avis favorable ne modifie pas le chatbot ni les règles actives. Un responsable distinct peut ensuite [publier ou retirer la formulation approuvée](VEILLE.md) dans le tableau de bord. Les alertes et règles de sécurité suivent une procédure séparée.

