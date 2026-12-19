# Mesures sur une machine NVIDIA

Cette option utilise une copie de travail, son propre volume batch_graph_v3 et les modèles Ollama locaux à Docker. Préparer une configuration .env distincte avec un mot de passe Neo4j aléatoire. Les secrets du poste principal restent sur ce poste. Le script friend_run.ps1 charge les passages v3 et les relations proposées sans restauration de l’ancien graphe. Il exécute la comparaison sur le volume local et laisse les résultats dans results/v3. Sans décisions de revue intégrées, ce protocole mesure le fonctionnement de repli. Pour une comparaison sur le graphe effectivement examiné, privilégier la procédure de docs/EXPLOITATION.md sur le poste où la validation a eu lieu.

Vérifier les droits d’utilisation avant tout transfert du corpus. Ne transmettre ni enregistrements, ni exports, ni fichiers de configuration privés. La procédure n’envoie aucun fichier.
