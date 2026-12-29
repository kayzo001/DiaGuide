# Registre de validation médicale

Une première [vérification par les sources](VERIFICATION_SOURCES.md) a été faite par l’équipe. Elle ne remplace pas l’avis d’un médecin.

**Décision actuelle — emploi universitaire avec scénarios fictifs.** Aucune attestation médicale n’a été fournie. L’état technique de l’API indique que la revue clinique demeure en attente.

## Documents à remettre au médecin

- [dossier_medecin.docx](dossier_medecin.docx) : alertes, messages, résumés et réponses fixes à valider, modifier ou refuser. Commencer par les points 1.1, 1.12 à 1.18, 2.7 à 2.10 et 3.6 à 3.25.
- [relecture_references_fr.xlsx](relecture_references_fr.xlsx) : 20 réponses de référence en français, utilisées pour noter l’application.

Les réponses fixes sont déjà affichées dans le prototype. Elles ne sont pas validées.

## Registre consolidé en vigueur

Utiliser le [guide de revue](GUIDE_REVUE.md), le [registre des 232 dossiers](registre_medical_232.csv) et la [correspondance des 1 012 extractions](consolidation_1012.csv). Les chiffres et consignes des revues antérieures ci-dessous décrivent les lots historiques, avant regroupement.

Les anciennes données restent accessibles par ID. Les traces TraceRevue sont rattachées aux DossierRevue, qui conservent les VersionRevue successives et les AvisMedical. Les catégories SUJET et CIBLE sont propres à chaque proposition. Les liens JUSTIFIE_PAR pointent vers les passages. Un changement de formulation ou d’ensemble de preuves crée une nouvelle version. Les changements de formulation saisis par le médecin sont horodatés dans les avis successifs. Les règles de sécurité sont séparées des relations ordinaires. La [publication contrôlée](VEILLE.md) exige un responsable distinct et une référence d’attestation. La validation de l’identité et des signatures reste externe.

La commande `python -m scripts.registre_medical` régénère les modèles CSV de départ depuis l’inventaire et les règles du graphe importé. Sauvegarder les copies renseignées sous un autre nom. Pour les décisions réelles utiliser l’export du tableau de bord. Les rapprochements ne modifient jamais le fichier brut. Les 13 regroupements sont explicites dans `diaguide/medical.py`. La liste des 151 correspondances lexicales historiques recoupe les variantes, les voisins et les archives. Elle ne correspond pas à 151 suppressions.

La commande `python -m diaguide.graph extract --limit 1` nécessite Ollama. La version 3 demande des phrases intégrales et contrôle le schéma, les termes, les doublons et plusieurs formulations à risque. Un filtre lexical ne garantit pas la validité d’un lien. Les nouvelles propositions apparaissent sous « Extraction » et restent hors des faits publiés.

## Historique des revues

Les [rapports et tableaux intermédiaires](https://github.com/kayzo001/DiaGuide/tree/6825f2b84948bb244d7de0be2db7e59ede7affd9/docs) documentent les anciennes étapes de consolidation. Pour les décisions actuelles, utiliser la file du tableau de bord et les références du registre consolidé.

## Questions à trancher

1. Comparer le texte original des références aux opérateurs et aux conditions associés aux règles RG 08 et RG 09. Le commentaire du script Cypher signale une différence à la borne supérieure. Ne pas changer cette borne sur la seule base des tests.
2. Vérifier pour chaque signe si une occurrence suffit, si plusieurs signes doivent être associés, et comment distinguer une négation, un antécédent, une question théorique et une situation actuelle.
3. Examiner les formulations françaises et anglaises de l’alerte et de la réponse fixe, les numéros locaux et les variantes de prononciation. Vérifier les unités absentes, homophones et décimales. Les hypothèses du prétraitement vocal ne doivent jamais remplacer le texte affiché.
4. Faire examiner les références traduites signalées par a_relire, ainsi que les conditions d’utilisation des textes et des voix. Ne recueillir aucun dossier de patient pour cette étape.

## Circuit de revue

Le fichier revue_clinique.csv recense les neuf relations initiales et les autres contrôles. Renseigner le nom et la qualification du référent, la date, le document exact, la section ou page, la décision et la justification. Conserver l’avis daté dans un espace habilité. Vérifier l’empreinte des règles dans empreintes_regles.json avant chaque révision.

Les seuils et les symptômes de départ restent marqués en attente. Les règles Python locales du prototype fonctionnent pour les essais, y compris lorsque le graphe est arrêté. La page d’administration ne peut pas approuver les règles initiales. Les relations de connaissance proposées restent exclues tant qu’une personne ne les a pas examinées dans leur contexte. Les anciennes références de passage ont été rapprochées des nouveaux textes par séquences communes de quatre mots. Il s’agit de pistes de lecture.

Après avis clinique, intégrer les corrections acceptées dans une révision dédiée. Synchroniser le script Cypher, la configuration, les règles, les messages et les tests de part et d’autre de chaque borne. Documenter les approbations du graphe avec le champ reviewer et une date. Pour les règles approuvées, conserver la preuve clinique, marquer explicitement la fin de la revue et actualiser les caches. Faire relire les modifications par le référent avant de changer le statut affiché. Un test réussi ou un nom saisi dans l’interface ne vaut pas approbation clinique.
