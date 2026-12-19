# Registre de validation médicale

**Décision actuelle — emploi universitaire avec scénarios fictifs.** Aucune attestation médicale n’a été fournie. L’état technique de l’API indique que la revue clinique demeure en attente.

## Registre consolidé en vigueur

Utiliser le [guide de revue](GUIDE_REVUE.md), le [registre des 232 dossiers](registre_medical_232.csv) et la [correspondance des 1 012 extractions](consolidation_1012.csv). Les chiffres et consignes des revues antérieures ci-dessous décrivent les lots historiques, avant regroupement.

Les anciennes données restent accessibles par ID. Les traces TraceRevue sont rattachées aux DossierRevue, qui conservent les VersionRevue successives et les AvisMedical. Les catégories SUJET et CIBLE sont propres à chaque proposition. Les liens JUSTIFIE_PAR pointent vers les passages. Un changement de formulation ou d’ensemble de preuves crée une nouvelle version. Les changements de formulation saisis par le médecin sont horodatés dans les avis successifs. Les règles de sécurité sont séparées des relations ordinaires. Les décisions signées et l’étape de mise en service restent à organiser.

La commande `python -m outils.registre_medical` régénère les modèles CSV de départ depuis l’inventaire et les règles du graphe importé. Sauvegarder les copies renseignées sous un autre nom. Pour les décisions réelles utiliser l’export du tableau de bord. Les rapprochements ne modifient jamais le fichier brut. Les 13 regroupements sont explicites dans `diaguide/medical.py`. La liste des 151 correspondances lexicales historiques recoupe les variantes, les voisins et les archives. Elle ne correspond pas à 151 suppressions.

La commande `python -m diaguide.graph extract --limit 1` nécessite Ollama. La version 2 demande des phrases intégrales et contrôle le schéma, les termes, les doublons et plusieurs formulations à risque. Un filtre lexical ne garantit pas la validité d’un lien. Les nouvelles propositions apparaissent sous « Extraction » et restent hors des faits publiés.

## Phase 1 — historique des relations du graphe

Le [rapport consultable](audit_relations.html) et le [registre complet](relations_1012.csv) décrivent les 1 012 hypothèses initiales. Ce sont des instantanés, sans synchronisation avec les décisions Neo4j. Conserver les décisions signées dans une copie distincte avant toute régénération. Le fichier [avis médical](avis_medical.csv) contient 236 lignes avec un repère textuel ciblé dans les deux découpages du même document. Aucun avis clinique enregistré par cet audit.

### Quatrième revue — clôture documentaire du lot de 653

Le [journal des 653 décisions](revue_653.csv) distingue les extractions écartées des hypothèses insuffisamment étayées. Les 34 documents de la version locale ont été interrogés par recherche des termes normalisés et variantes connues dans 1 047 passages. Les rapprochements sont lexicaux. Une lecture ciblée des extraits et un classement par familles complètent la recherche. Cette méthode ne remplace pas une lecture clinique intégrale des originaux. Les repères des propositions sont présents dans les deux découpages d’une même source. Certains termes sont traduits ou abrégés. Une phrase repérée ne valide ni la portée ni une ligne de tableau.

| Lot initial | Propositions | Rapprochements | Exclusions | Preuves insuffisantes |
|---|---:|---:|---:|---:|
| Écarts | 18 | 12 | 188 | 12 |
| Contexte | 76 | 78 | 32 | 117 |
| Source | 6 | 24 | 29 | 61 |
| Total | 100 | 114 | 249 | 190 |

Pour le médecin, commencer par les 52 dossiers P1 du [nouveau lot](avis_lot4.csv). P1 est un ordre de lecture documentaire. Examiner en particulier DG-0367 et DG-0442 (sens inversé et domaine réglementaire), DG-0228 et DG-0295 (crise et signe isolé), DG-0402 (facteur déclenchant), DG-0366 (tableau scindé à relire), DG-0894 à DG-0897 (interaction ou causalité à confronter aux monographies). Conserver le contexte des essais, du jeûne, des traitements associés et des populations sélectionnées. Aucun conseil de traitement ne découle de ces lignes.

Le fichier global regroupe 62 liens disponibles en attente, 4 cas d’acidocétose et 170 propositions corrigées. Les neuf règles cliniques restent séparées. Le médecin consigne sa décision sur une copie du registre, après lecture du document complet. Supprimer ou reformuler toute assertion qui perd une condition. Les 114 renvois figurent dans « Rapprochements reçus ». Ils ne sont ni fusionnés ni validés par la décision concernant leur voisin.

Les [190 hypothèses archivées](preuves_a_rechercher.csv) sont exclues du circuit d’approbation. Pour 43, la recherche lexicale conjointe ne trouve aucun passage v3. Pour 147, la proximité des termes ne démontre pas la relation. Les pistes de recherche sont fournies sans valeur de preuve. Pour rouvrir un dossier, retrouver l’édition, la page, les conditions et le sens de l’effet, puis refaire la revue. Les 249 exclusions concernent uniquement la formulation brute. Les références d’origine sont conservées, y compris quand le passage corrigé vient d’un autre document.

### Troisième revue

Consulter les [109 décisions](corrections_109.csv). Sur les 50 reformulations, 47 propositions et 3 retraits. Sur les 59 conflits, 23 propositions et 36 retraits. Les 39 retraits sont documentaires. Les relations initiales restent archivées et bloquées. Pour huit entrées, la colonne « Référence antérieure » conserve la citation remplacée. Les deux découpages proviennent du même corpus.

Le médecin examine les [70 corrections](avis_70.csv) en commençant par les 39 P1. Les colonnes Sujet, Relation, Cible et Sens reproduisent l’extraction initiale. Examiner la colonne « Correction ou réserve » avec les restrictions de la colonne « Remarque » et le document complet. Ne jamais approuver la version initiale pour accepter la correction. Consigner décision, conditions, page, édition, identité et date dans une copie signée. Seule une intégration ultérieure peut activer une correction après avis et vérification du schéma.

Les propriétés Neo4j review_subject_role, review_relation, review_target, review_target_role et review_scope représentent le contenu proposé. Les champs review_chunk et review_reference désignent les passages. Les catégories propres à un contexte sont conservées sur le lien. Aucune règle de triage créée. Les décisions humaines préexistantes sont conservées.

### File antérieure

1. Examiner les 21 lignes P1 disponibles et DG-0214 à DG-0217 en priorité. Pour ces quatre dernières, distinguer symptômes possibles, complication et signal d’urgence. Elles restent bloquées dans le schéma actuel. Les neuf relations de sécurité du [registre distinct](revue_clinique.csv) restent aussi en attente.
2. Pour chacune des 62 lignes disponibles, ouvrir le document complet, vérifier édition, section, portée, conditions et population. Signer et dater la décision. Si le libellé brut perd une condition, différer la validation jusqu’à reformulation et nouveau contrôle. Le nom saisi dans Streamlit ne prouve pas la qualification du réviseur.
3. Consulter le [journal de la seconde revue](seconde_revue.csv). Les 420 écarts ont donné 163 extractions écartées, 27 à reformuler et 230 encore à instruire. Sur 369 liens contextuels, 22 rejoignent la file médicale, 21 sont écartés, 23 à reformuler et 303 restent incertains. Les 120 preuves manquantes sont reprises dans la quatrième revue. Les 59 conflits de catégories sont repris dans la troisième revue. Les liens écartés sont archivés et bloqués, sans suppression de la donnée brute.
4. Les 3 092 références de passages liées aux 789 lignes ont été contrôlées automatiquement dans les deux découpages. La proximité des termes et les indices de négation, comparaison, condition, suivi et étude orientent la lecture ciblée. Ils ne tranchent ni la portée grammaticale ni la validité clinique. Une décision documentaire porte sur cette extraction uniquement. Le journal distingue les propositions des modifications du graphe. Filtrer Streamlit par type pour parcourir les dossiers au-delà des 30 premiers.
5. Relire tout nouveau lien après correction. Les relations bloquées ne sont pas proposées dans Streamlit. Les passages de la base documentaire restent accessibles indépendamment du graphe.

Depuis la racine, `python outils/audit_relations.py` régénère les exports et `data/v3/review.json`. Les empreintes lient les décisions documentaires aux versions examinées. En cas de modification, réexaminer les correspondances et repères avant d’actualiser les empreintes. Le chargement conserve les décisions humaines antérieures et ne signe aucune décision médicale.

## Questions à trancher

1. Comparer le texte original des références aux opérateurs et aux conditions associés aux règles RG 08 et RG 09. Le commentaire du script Cypher signale une différence à la borne supérieure. Ne pas changer cette borne sur la seule base des tests.
2. Vérifier pour chaque signe si une occurrence suffit, si plusieurs signes doivent être associés, et comment distinguer une négation, un antécédent, une question théorique et une situation actuelle.
3. Examiner les formulations françaises et anglaises de l’alerte et de la réponse fixe, les numéros locaux et les variantes de prononciation. Vérifier les unités absentes, homophones et décimales. Les hypothèses du prétraitement vocal ne doivent jamais remplacer le texte affiché.
4. Faire examiner les références traduites signalées par a_relire, ainsi que les conditions d’utilisation des textes et des voix. Ne recueillir aucun dossier de patient pour cette étape.

## Circuit de revue

Le fichier revue_clinique.csv recense les neuf relations initiales et les autres contrôles. Renseigner le nom et la qualification du référent, la date, le document exact, la section ou page, la décision et la justification. Conserver l’avis daté dans un espace habilité. Vérifier l’empreinte des règles dans empreintes_regles.json avant chaque révision.

Les seuils et les symptômes de départ restent marqués en attente. Les règles Python locales du prototype fonctionnent pour les essais, y compris lorsque le graphe est arrêté. La page d’administration ne peut pas approuver les règles initiales. Les relations de connaissance proposées restent exclues tant qu’une personne ne les a pas examinées dans leur contexte. Les anciennes références de passage ont été rapprochées des nouveaux textes par séquences communes de quatre mots. Il s’agit de pistes de lecture.

Après avis clinique, intégrer les corrections acceptées dans une révision dédiée. Synchroniser le script Cypher, la configuration, les règles, les messages et les tests de part et d’autre de chaque borne. Documenter les approbations du graphe avec le champ reviewer et une date. Pour les règles approuvées, conserver la preuve clinique, marquer explicitement la fin de la revue et actualiser les caches. Faire relire les modifications par le référent avant de changer le statut affiché. Un test réussi ou un nom saisi dans l’interface ne vaut pas approbation clinique.
