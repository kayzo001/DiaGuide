# Analyse et conception

## Utilisateurs et limites

Une personne francophone ou anglophone recherche une information générale et doit pouvoir retrouver le passage cité. Elle peut corriger la transcription avant l’envoi, consulter l’historique de la session et écouter la réponse. Le responsable du corpus contrôle les sources, les passages et les relations. Le référent médical examine séparément les seuils et les textes d’alerte.

Une recherche vectorielle aide à retrouver des paraphrases. BM25 privilégie les termes explicites. Neo4j ajoute des liens examinés. Leur contribution respective doit être mesurée sur les mêmes questions. Le score de similarité des phrases reste une approximation de leur fidélité.

## Architecture de déploiement

~~~mermaid
flowchart LR
  U[Utilisateur] --> S[React]
  A[Administrateur] --> D[Administration React]
  D -->|HTTP local| F
  S -->|HTTP local| F[FastAPI]
  F --> L[LangGraph]
  F --> W[faster-whisper]
  F --> P[Piper]
  L --> O[Ollama et BGE-M3]
  L --> R[Recherche RRF]
  R --> V[TurboVec]
  R --> B[BM25]
  R --> N[(Neo4j)]
  F -->|Revue et décisions| N
  C[Passages v3] --> V
  C --> B
  C --> N
~~~

## Diagramme de séquence UML

~~~mermaid
sequenceDiagram
    actor U as Utilisateur
    participant S as React
    participant F as FastAPI
    participant G as LangGraph
    participant R as Recherche
    participant O as Ollama
    opt Voix
        U->>S: Enregistrement
        S->>F: POST /stt
        F-->>S: Texte, langue, confiance et alerte
        S-->>U: Alerte immédiate et correction
        U->>S: Confirmation
    end
    S->>F: POST /chat
    F->>G: Question et historique borné
    G->>G: Alerte préalable, règles et graphe
    alt Alerte détectée
        G-->>F: Réponse fixe
    else Vérification complémentaire
        G->>O: Classification
        alt Urgence, demande interdite ou échec
            G-->>F: Alerte, refus ou abstention
        else Information
            G->>R: Requête contextualisée
            R-->>G: Passages et faits examinés
            G->>O: Génération avec sources
            G->>G: Contrôle des citations et des nombres
            G-->>F: Réponse ou abstention
        end
    end
    F-->>S: Statut, alerte, réponse et sources
    S-->>U: Affichage de l’alerte en premier
~~~

## Modèle UML du graphe

~~~mermaid
classDiagram
    class Document {
      String doc_id
      String organisme
      String url
      String licence
    }
    class Chunk {
      String chunk_id
      int vid
      String section
    }
    class Entite {
      String key
      String nom
      Boolean valide
    }
    class Relation {
      String decision
      String reviewer
      DateTime reviewed_at
      String evidence
      Boolean valide
    }
    Document "1" --> "*" Chunk : CONTIENT
    Chunk "*" --> "*" Entite : MENTIONNE
    Entite "1" <-- "*" Relation : origine
    Relation "*" --> "1" Entite : cible
    Relation "*" --> "0..1" Chunk : preuve
    Entite <|-- Symptome
    Entite <|-- Urgence
    Entite <|-- SeuilGlycemique
    Symptome --> Urgence : SIGNE_DE
    SeuilGlycemique --> Urgence : DECLENCHE
~~~

Relation représente les propriétés d’une arête Neo4j. Les types autorisés sont définis dans diaguide/graph.py. Un passage porte un identifiant lisible et une empreinte de contenu. Le numéro de ligne vid est propre à la version de l’index. Le texte reste dans le corpus JSONL.

## Réponses fixes et contrôles des réponses

`diaguide/prepared.py` contient vingt-huit réponses rédigées à l’avance, en français et en anglais. Une question doit contenir toutes les idées clés, et tout mot inconnu écarte la réponse fixe. Chaque affirmation médicale est liée à une citation exacte du corpus. Si une citation disparaît, la réponse entière est retirée. Les conseils généraux et la phrase qui explique un nom de marque n’ont pas de source.

Pour les réponses rédigées par le modèle, `diaguide/rag.py` vérifie que chaque phrase s’appuie sur un passage et que la réponse traite la question. Il rejette les doses de médicament, les seuils inversés par rapport à la source et les comparaisons de médicaments. En cas de doute, DiaGuide répond « Je ne sais pas ».

## Détection des urgences

`diaguide/emergency.py` applique des règles fixes avant toute recherche. Les règles RG 08 et RG 09 portent sur la glycémie, les troubles de la conscience et l’acidocétose. D’autres règles couvrent le surdosage d’insuline ou de sulfamide, la douleur dans la poitrine, les signes d’AVC, la perte soudaine de la vue, l’orteil noir, les vomissements avec impossibilité de boire, les vomissements sous gliflozine, le lecteur qui affiche « HI » et les idées suicidaires. Ces règles visent une situation actuelle : une question générale, un fait ancien ou une négation passe au modèle d’IA, qui peut aussi lancer l’alerte.

Le texte s’adresse à la personne en danger si elle écrit elle-même, ou à celle qui l’aide. En cas de doute, il s’adresse à la personne en danger, puis ajoute une phrase pour un aidant.

Une personne qui parle de se tuer reçoit un message propre, qui demande d’éloigner l’insuline et les médicaments. Toutes ces règles attendent l’avis d’un médecin.

## Contrats de service

| Route | Entrée | Sortie ou condition |
|---|---|---|
| POST /chat | Question de 1 à 1 000 caractères, historique limité par `HISTORY_TURNS` (64 échanges au maximum) | Mode protégé obligatoire, statut, alerte, texte, sources, état du graphe |
| POST /stt | Fichier audio inférieur ou égal à 10 Mio et à 60 secondes | Texte, langue, confiance, vérification des nombres et alerte |
| POST /tts | Texte de 5 000 caractères au maximum et langue | WAV |
| GET /health | Aucune | Vie du processus et état clinique |
| GET /ready | Aucune | HTTP 503 en cas de dépendance indisponible |
| POST /admin/login | Mot de passe | Jeton temporaire, révocable via /admin/logout |
| POST /admin/submissions | Fichier texte UTF-8 limité à 2 Mo | Empreinte et état en attente |
| POST /admin/relations/{id} | Décision, responsable, identifiant du passage | Validation ou rejet tracé, conflit HTTP 409 si décision impossible |

Les services administratifs exigent un jeton après connexion. Les enregistrements sont temporaires. Les exports de conversations restent sous la responsabilité de leur propriétaire. Les modèles et index sont locaux après installation. Les journaux techniques ne doivent contenir ni texte libre du patient ni enregistrement.
