# Temps de réponse sur processeur

Essai local avec Qwen 2.5 7B et BGE-M3 sur processeur, corpus v3, même serveur Ollama et même graphe. La mesure utilise `rag.answer` en mode `hybrid_guard`, champ `timings.total`, hors démarrage et transport HTTP.

| Question | Avant, un essai sur d9e0eaf | Après, trois essais | Médiane après |
|---|---:|---:|---:|
| Quels sont les symptômes et les facteurs de risque du diabète de type 2 ? | 84,35 s | 4,31 / 3,11 / 3,16 s | 3,16 s |
| Et chez les adultes ? | 39,05 s | 2,75 / 2,89 / 3,69 s | 2,89 s |

Pour la deuxième ligne, l’historique contient la question « Quels sont les symptômes du diabète de type 2 ? ». Chaque essai vérifie la présence des éléments demandés et des citations. Ces deux exemples ciblés ne mesurent ni la latence moyenne de toutes les questions ni la validité clinique des réponses.

## Comportement

- La détection des urgences, la classification et la recherche restent actives. Pour certaines questions documentaires précises, DiaGuide assemble les extraits complets de la fiche OMS et vérifie à nouveau chaque passage dans le corpus actif. Les extraits généraux sont signalés quand la question porte sur les adultes.
- Une condition supplémentaire non reconnue ou une section introuvable conserve le parcours de génération habituel. Les questions complexes qui nécessitent cette génération peuvent encore prendre plus d’une minute.
- Sur CPU, le contrôle des citations peut réutiliser jusqu’à 128 vecteurs de passages en mémoire. Le texte intégral et la version du modèle doivent correspondre. Si la version est inconnue, le calcul est refait. Les affirmations sont réévaluées à chaque requête. Ce cache ne contient ni les questions ni les réponses.

Les tests de régression sont dans [tests/test_cpu.py](../tests/test_cpu.py).

## Raisonnement en deux parties sur CPU

Mesures de bout en bout avec le même modèle Qwen 2.5 7B, BGE-M3 et le corpus v3 sur un Intel Core Ultra 7 258V. Chaque question passe par la classification, la recherche, la génération structurée et la vérification. Les jetons indiqués concernent uniquement le texte envoyé au modèle pour la génération.

| Question | Avant (fb166bb) | Après | Jetons en entrée avant / après |
|---|---:|---:|---:|
| Pourquoi une lésion du pied peut-elle passer inaperçue et cicatriser lentement chez une personne diabétique ? | 60,69 s | 19,12 s | 1 312 / 445 |
| How can diabetes damage the kidneys and why might early kidney disease go unnoticed? | 40,59 s | 12,88 s | 948 / 336 |

Un essai par version et par question. Les temps varient avec la charge CPU et les caches. Les deux réponses finales ont couvert les deux parties et cité les passages NIDDK. Ce petit échantillon ne permet pas de conclure à une amélioration générale de la qualité clinique.

Le modèle reçoit des paragraphes ciblés pour certaines explications en deux parties si la sélection conserve les concepts détectés et réduit le volume de texte d’au moins 20 %. Chaque partie nécessite un extrait identifiable dans un seul passage. Si la citation est ambiguë ou absente, la génération standard reprend, ce qui peut augmenter la latence. Les contrôles numériques et sémantiques utilisent les passages originaux.

Les comparaisons explicites, les médicaments reconnus et les relations validées du graphe conservent leur traitement habituel. Les filtres de contexte reposent sur des indices linguistiques et peuvent manquer des nuances.

Sur une machine exposant huit processeurs logiques, DiaGuide demande six threads à Ollama pour les calculs CPU. Ailleurs, Ollama choisit par défaut. Régler `DIAGUIDE_CPU_THREADS=0` dans `.env` pour rétablir ce choix automatique ou indiquer un nombre positif pour tester un autre réglage.

Voir [les tests du raisonnement sur CPU](../tests/test_cpu_reasoning.py).
