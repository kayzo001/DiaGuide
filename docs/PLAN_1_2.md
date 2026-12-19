# DiaGuide · Révision 1.2 du plan de développement

Décisions techniques du 18 décembre 2026. Le document Word 1.1 du projet reste disponible pour l’historique. Cette révision précise les sections 3.3 à 3.9 et 4. Le calendrier de douze semaines reste prévisionnel.

## Choix d’interface

L’équipe conserve Streamlit pour cette itération, conformément à la décision du porteur du projet. Le cahier des charges et le plan interne 1.1 mentionnent Streamlit. Une autre copie 1.1 mentionne React. Les écrans de discussion et d’administration resteront en Python pendant cette phase. Toute migration future devra être décidée séparément.

## Livrables et critères

| Période | Objet | Critère de sortie | Situation |
|---|---|---|---|
| S1–S2 | Besoins, qualité, sources | Cahier des charges, PAQ et justificatifs de licence | Vérification des droits à poursuivre |
| S3–S4 | Conception | Schéma des services, UML, flux de données et responsabilités | Dossier technique disponible |
| S5–S6 | Corpus et graphe | Mesure par tokenizer, recouvrement de 50 tokens, liens reproductibles | Relations à examiner |
| S7–S8 | Recherche et garde-fous | Garde-fous obligatoires sur l’API et revue clinique datée | Revue clinique en attente |
| S9–S10 | Application et voix | Deux langues, transcription modifiable, alertes et contrôle de disponibilité | Enregistrements humains requis |
| S11 | Comparaison | Trois modèles, quatre modes et 100 questions sur un graphe approuvé | Nouvelle comparaison à réaliser après validation |
| S12 | Livraison | Tests, manuel, limites, revue finale et soutenance | Prototype universitaire |

## Suivi

À chaque revue, consigner le lot, le responsable, les preuves, la décision et le prochain essai dans suivi.csv. Le responsable de lot documente les écarts. Le référent clinique tranche les questions médicales. L’encadrant confirme la version à soutenir. Aucun historique de sprint antérieur n’a été reconstitué.
