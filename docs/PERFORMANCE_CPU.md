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
