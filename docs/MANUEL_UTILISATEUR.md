# DiaGuide – Manuel d'utilisation · prototype 1.2

> Prototype universitaire en attente de validation médicale. Utilisez des exemples fictifs. Une absence d’alerte ne permet pas d’écarter une urgence. DiaGuide ne remplace pas un médecin. En cas d'urgence au Maroc : **141 (SAMU)** ou **15 (Protection civile)**.

## 1. À quoi sert DiaGuide

DiaGuide répond à des questions **générales** sur le diabète (types, symptômes, examens, traitements en général,
alimentation, complications, urgences). Les réponses documentaires s’appuient sur le corpus : OMS, ADA, FID, HAS, NIDDK et
Ministère de la Santé et de la Protection Sociale (Maroc). Les sources sont affichées sous la réponse.

DiaGuide **ne fait pas** :
- de diagnostic (« est-ce que j'ai le diabète ? ») ;
- de prescription ni de dose personnalisée (« combien d'unités d'insuline ? », « puis-je arrêter ma metformine ? ») ;
- de réponse hors du diabète.

Dans ces cas, il le dit poliment et vous oriente vers un professionnel de santé.

## 2. Poser une question

1. Ouvrez l'interface (par défaut http://localhost:8501) et choisissez la langue (français ou anglais) avec le bouton FR ou EN en haut de la page.
2. Tapez votre question (1 000 caractères au maximum) dans la zone en bas, puis Entrée.
3. La réponse s'affiche avec ses **sources** : cliquez sur une source pour voir l'extrait cité, l'organisme, l'année et le lien vers le document.

Si DiaGuide ne trouve pas l'information dans ses documents, il répond « Je ne sais pas » plutôt que d'inventer.

## 3. Alerte d'urgence

Si une alerte apparaît, elle est présentée avant le reste du message. Le contrôle initial porte aussi sur la transcription provisoire. Une alerte détectée avant la correction reste prioritaire lors de l’envoi vocal. La lecture audio commence par cette alerte. Une nouvelle conversation permet de repartir de zéro.

## 4. Question vocale

1. Dans la zone de saisie, cliquez sur le micro « Question vocale » et parlez (60 secondes au maximum).
2. Le texte reconnu s'affiche : **vérifiez-le et corrigez-le** si besoin. Vérifiez les unités et les décimales, cochez la confirmation si elle apparaît et cliquez sur « Envoyer ».
3. Si l'enregistrement n'est pas compris, DiaGuide vous demande de répéter ou de taper la question.
4. Le bouton « 🔊 Écouter » lit la réponse à voix haute (les sources restent affichées à l'écran).

L'audio est traité sur l'ordinateur et supprimé juste après la transcription.

## 5. Conversation et confidentialité

- DiaGuide tient compte des questions précédentes de la conversation (« et ses effets secondaires ? »).
- « Nouvelle conversation » ouvre un échange vide. La recherche porte sur le titre et le contenu des discussions.
- Le menu « … » permet de renommer, sauvegarder ou supprimer la discussion. Les échanges non sauvegardés sont perdus au rechargement. Le texte sauvegardé reste dans le profil du navigateur. Évitez les appareils partagés.
- Cliquez sur un numéro pour afficher un extrait, son emplacement et le lien source. Les actions sous la réponse permettent de la copier, de l’écouter et de régénérer la dernière réponse hors alerte.
- Le bouton « Exporter en PDF » inclut les messages, alertes et références. Supprimer la discussion ne supprime pas le PDF téléchargé.
- Dans « Préférences », activez le grand texte, le contraste élevé ou le mode sombre.
- Les boutons 👍 / 👎 enregistrent seulement votre avis, jamais le texte de la question.

## 6. Administration (réservée à l'administrateur)

Ouvrez [l’administration](http://localhost:8502) et saisissez le mot de passe.
- **État des services** : Ollama, Neo4j, TurboVec, reconnaissance et synthèse vocales.
- **Modèles** : choisir le LLM et le modèle d'embeddings installés dans Ollama. Changer le modèle d'embeddings reconstruit l'index.
- **Documents** permet de consulter le corpus, de retirer un document et de déposer un fichier texte pour examen. Un dépôt reste hors de l’index jusqu’à son intégration contrôlée.
- **Validation médicale** regroupe les dossiers, leurs preuves, les corrections et les avis. Voir le [guide du médecin](GUIDE_REVUE.md). Les décisions ne publient aucune relation automatiquement.
