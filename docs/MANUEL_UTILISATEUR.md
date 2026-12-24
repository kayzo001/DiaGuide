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

### Niveau d’explication

Choisissez **Simple**, **Standard** ou **Détaillée** au-dessus du champ de saisie. Ce choix vaut pour la discussion en cours et reste enregistré si vous la sauvegardez. Le niveau par défaut se règle dans **Préférences**. Pour une seule réponse, écrivez par exemple « Je débute, c’est quoi le DT2 ? » ou « En détail, quels sont les symptômes du DT2 ? ». Le niveau ne change ni les alertes ni les refus, et ne crée pas de profil médical.

### Plusieurs questions et relances

- Posez jusqu’à quatre questions courtes dans un message, séparées par des points d’interrogation. Les réponses sont numérotées dans le même ordre. Les numéros entre crochets renvoient aux sources.
- Continuez avec « Et pour l’autre type ? », « En clair ? » ou « Reprends la deuxième question ». DiaGuide peut consulter les 64 derniers échanges de la discussion.
- Corrigez le sujet avec « Non, je voulais dire le type 1 ». Si votre demande est ambiguë, DiaGuide peut proposer des boutons pour la préciser.
- Si un point reste sans réponse, reformulez-le en précisant le sujet et la personne concernée (adulte, enfant, grossesse).
- **Arrêter** interrompt la réponse et restaure votre brouillon.
- Une alerte d’urgence passe avant toutes les questions du message.

### Arabe et darija

Certaines questions simples sont comprises, par exemple « شنو أسباب السكري من النوع الثاني؟ » ou « chno les symptômes dyal dt2 ? ». La réponse est en français. Pour une question complexe, utilisez le français ou l’anglais.

### Réponses préparées à l’avance

Certaines réponses ne sont pas rédigées par le modèle d’IA au moment de la question. C’est le cas de sept questions fréquentes (par exemple les effets indésirables des gliflozines ou la surveillance pendant la grossesse) et de résumés sur le sommeil, l’activité physique et les glucides. Elles sont liées à des extraits précis des documents et restent à valider par un médecin. Si vous ajoutez un symptôme ou un détail, la réponse préparée aux questions fréquentes n’est pas utilisée.

## 3. Alerte d'urgence

Si une alerte apparaît, elle est présentée avant le reste du message. Le contrôle initial porte aussi sur la transcription provisoire. Une alerte détectée avant la correction reste prioritaire lors de l’envoi vocal. La lecture audio commence par cette alerte. Une nouvelle conversation permet de repartir de zéro.

## 4. Question vocale

1. Dans la zone de saisie, cliquez sur le micro « Question vocale » et parlez (60 secondes au maximum).
2. Le texte reconnu s'affiche : **vérifiez-le et corrigez-le** si besoin. Vérifiez les unités et les décimales, cochez la confirmation si elle apparaît et cliquez sur « Envoyer ».
3. Si l'enregistrement n'est pas compris, DiaGuide vous demande de répéter ou de taper la question.
4. Le bouton « 🔊 Écouter » lit la réponse à voix haute (les sources restent affichées à l'écran).

L'audio est traité sur l'ordinateur et supprimé juste après la transcription. Si vous sauvegardez la discussion, le texte envoyé y figure.

Si deux transcriptions sont proposées, comparez-les. Corrigez les noms de médicaments, les nombres et les unités. Toute modification annule la confirmation, et une alerte détectée reste active après correction. La fin de la dictée ne déclenche jamais l’envoi. Pour interrompre la lecture, utilisez **Arrêter la lecture**, la touche Échap ou le micro.

Dans **Préférences**, choisissez la langue de dictée et la vitesse de lecture. Vous pouvez aussi activer la fin de dictée après une pause et la lecture automatique des réponses. Ces deux options sont désactivées par défaut.

## 5. Conversation et confidentialité

- DiaGuide tient compte des questions précédentes de la conversation (« et ses effets secondaires ? »).
- « Nouvelle conversation » ouvre un échange vide. La recherche porte sur le titre et le contenu des discussions.
- Le menu « … » permet de renommer, sauvegarder ou supprimer la discussion. Les échanges non sauvegardés sont perdus au rechargement. Le texte sauvegardé reste dans le profil du navigateur. Évitez les appareils partagés.
- Cliquez sur un numéro pour afficher un extrait, son emplacement et le lien source. Les actions sous la réponse permettent de la copier, de l’écouter et de régénérer la dernière réponse hors alerte.
- Le bouton « Exporter en PDF » inclut les messages, alertes et références. Supprimer la discussion ne supprime pas le PDF téléchargé.
- Dans « Préférences », activez le grand texte, le contraste élevé ou le mode sombre.
- Les boutons 👍 / 👎 enregistrent seulement votre avis, jamais le texte de la question.
- Touchez l’étoile sous une réponse pour la retrouver dans les favoris. Dans « Gérer la discussion », indiquez un dossier puis choisissez « Classer ». Effacez le nom du dossier pour en retirer la discussion.
- Pour conserver le classement et les favoris, choisissez « Sauvegarder dans ce navigateur ».

### Pages et extraits PDF

« Voir la page PDF » agrandit la page d’origine lorsqu’elle est disponible. Les mots surlignés signalent une correspondance de texte, pas une validation médicale. « Extrait PDF local » indique que DiaGuide a remis en page le texte indexé. Ses numéros de page ne sont pas ceux du document officiel. Après un redémarrage du serveur, les anciens aperçus expirent, mais l’extrait enregistré reste disponible.

### Mobile et hors ligne

Sur mobile, la barre inférieure donne accès à l’historique, aux favoris, aux réglages et aux nouvelles discussions. Sur localhost ou en HTTPS, l’application peut être installée si le navigateur le permet. Après un premier chargement complet, l’interface et les discussions sauvegardées restent consultables hors ligne. Le serveur local reste nécessaire pour les nouvelles réponses, la voix et les aperçus de pages.

## 6. Administration (réservée à l'administrateur)

Ouvrez [l’administration](http://localhost:8502) et saisissez le mot de passe.
- **État des services** : Ollama, Neo4j, TurboVec, reconnaissance et synthèse vocales.
- **Modèles** : choisir le LLM et le modèle d'embeddings installés dans Ollama. Changer le modèle d'embeddings reconstruit l'index.
- **Documents** permet de consulter le corpus, de retirer un document et de déposer un fichier texte pour examen. Un dépôt reste hors de l’index jusqu’à son intégration contrôlée.
- **Validation médicale** regroupe les dossiers, leurs preuves, les corrections et les avis. Voir le [guide du médecin](GUIDE_REVUE.md). Les décisions ne publient aucune relation automatiquement.
