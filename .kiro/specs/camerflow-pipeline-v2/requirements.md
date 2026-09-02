# Requirements Document

## Introduction

CamerFlow Pipeline V2 est une refonte complète du pipeline de génération et de publication automatique de vidéos et messages pour les réseaux sociaux. Le système lit un tableau Excel unique comme source de données, route chaque ligne vers le bon template de prompt (Document 1 : Logiciels, Document 2 : Formations, Document 3 : Branding), génère le contenu via une IA gratuite (Gemini Flash), synthétise la voix avec Edge TTS, compose la vidéo localement avec MoviePy/FFmpeg, puis publie sur les plateformes cibles. La stack passe de services payants (OpenAI, JSON2Video, Sora) à une stack 100 % gratuite. Les templates de prompts sont éditables dynamiquement depuis l'interface des Paramètres.

## Glossaire

- **Pipeline_V2** : Le nouveau pipeline de génération défini dans ce document.
- **Routing_Engine** : Composant qui lit une ligne Excel et sélectionne le bon template de prompt selon `type_contenu`, `plateforme_cible`, `type_publication`.
- **Prompt_Template** : Texte paramétrique stocké en base de données, contenant des variables `{{variable}}` injectées depuis les colonnes Excel. Correspond aux Documents 1, 2 et 3.
- **AI_Service** : Service de génération de texte. Fournisseur principal : Google Gemini Flash. Fallback 1 : Groq API (Llama 3.3 70B). Fallback 2 : Ollama local.
- **TTS_Service** : Service de synthèse vocale Edge TTS (gratuit, local), produisant un fichier MP3 et des timings précis mot par mot.
- **Video_Composer** : Composant de composition vidéo utilisant MoviePy + FFmpeg, assemblant les 4 couches (fond, branding, texte animé, audio).
- **SRT_Generator** : Composant générant les sous-titres `.srt` synchronisés à partir des timings Edge TTS.
- **Publication_Scheduler** : Composant APScheduler existant, orchestrant la publication planifiée sur les plateformes cibles.
- **Template_Editor** : Interface frontend dans la page Paramètres permettant d'éditer, réinitialiser et sauvegarder les Prompt_Templates.
- **Excel_Row** : Une ligne du tableau Excel, correspondant à une publication à produire.
- **Content_Type** : Valeur de la colonne `type_contenu` : `logiciel`, `formation`, `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif`.
- **Publication_Type** : Valeur de la colonne `type_publication` : `video` (vidéo + légende) ou `message_linkedin` (texte seul).
- **Platform** : Valeur de la colonne `plateforme_cible` : `TikTok` (9:16, 15 s), `Facebook` (9:16, 30 s), `LinkedIn` (16:9, 60 s).
- **Video_Layer** : Une des 4 couches composant la vidéo finale (fond, branding, texte animé, audio).
- **Background_Asset** : Image JPG/PNG fournie par l'utilisateur, utilisée comme couche de fond.

---

## Requirements

### Requirement 1 : Lecture et validation du tableau Excel

**User Story :** En tant qu'utilisateur, je veux importer un tableau Excel unique contenant toutes mes publications à produire, afin que le système puisse traiter chaque ligne de manière autonome.

#### Acceptance Criteria

1. WHEN un fichier Excel est importé, THE Excel_Importer SHALL valider la présence des 10 colonnes obligatoires (`id_video`, `type_contenu`, `type_publication`, `plateforme_cible`, `duree_souhaitee`, `nom_produit`, `probleme_resolu`, `solution_proposee`, `benefice_principal`, `appel_action`).
2. WHEN une ligne Excel possède au moins une colonne obligatoire vide ou invalide, THE Excel_Importer SHALL ignorer cette ligne et journaliser un avertissement indiquant l'identifiant de ligne et la colonne manquante.
3. THE Excel_Importer SHALL accepter les valeurs de `type_contenu` parmi : `logiciel`, `formation`, `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif`.
4. THE Excel_Importer SHALL accepter les valeurs de `type_publication` parmi : `video`, `message_linkedin`.
5. THE Excel_Importer SHALL accepter les valeurs de `plateforme_cible` parmi : `TikTok`, `Facebook`, `LinkedIn`.
6. THE Excel_Importer SHALL accepter les valeurs de `duree_souhaitee` parmi : `15`, `30`, `60` (en secondes) lorsque `type_publication = video`.
7. IF `type_publication = message_linkedin` ET `plateforme_cible` ≠ `LinkedIn`, THEN THE Excel_Importer SHALL rejeter la ligne et journaliser une erreur de cohérence.
8. IF `type_contenu = branding_projet` ET les colonnes `projet_marquant`, `client_projet`, `probleme_client`, `resultat_obtenu` sont toutes vides, THEN THE Excel_Importer SHALL journaliser un avertissement de complétude insuffisante pour cette ligne.
9. WHEN le fichier Excel est valide et contient au moins une ligne valide, THE Excel_Importer SHALL retourner la liste structurée des Excel_Rows prêtes à être traitées.

---

### Requirement 2 : Moteur de routage des templates (Document 0)

**User Story :** En tant que développeur, je veux que le système sélectionne automatiquement le bon template de prompt pour chaque ligne Excel, afin de garantir que le contenu généré est adapté au type de contenu, à la plateforme et au format de publication.

#### Acceptance Criteria

1. WHEN une Excel_Row avec `type_contenu = logiciel` est traitée, THE Routing_Engine SHALL sélectionner un Prompt_Template de la catégorie Document 1 (Logiciels).
2. WHEN une Excel_Row avec `type_contenu = formation` est traitée, THE Routing_Engine SHALL sélectionner un Prompt_Template de la catégorie Document 2 (Formations).
3. WHEN une Excel_Row avec `type_contenu` parmi `branding_entreprise`, `branding_projet`, `branding_equipe` ou `educatif` est traitée, THE Routing_Engine SHALL sélectionner un Prompt_Template de la catégorie Document 3 (Branding).
4. WHEN le Routing_Engine a sélectionné un Prompt_Template, THE Routing_Engine SHALL injecter toutes les variables `{{variable}}` présentes dans le template avec les valeurs correspondantes de la Excel_Row.
5. WHEN une variable `{{variable}}` dans le template ne correspond à aucune valeur renseignée dans la Excel_Row, THE Routing_Engine SHALL substituer cette variable par une chaîne vide et journaliser un avertissement.
6. THE Routing_Engine SHALL adapter le prompt sélectionné selon `plateforme_cible` : TikTok → accroche dès la 1re seconde, rythme soutenu ; Facebook → accroche dans les 3 premières secondes, sous-titres indispensables ; LinkedIn → ton professionnel, accroche 140-210 caractères.
7. THE Routing_Engine SHALL adapter le prompt sélectionné selon `duree_souhaitee` : 15 s → script ~25 mots ; 30 s → script ~50 mots ; 60 s → script ~100 mots.
8. IF la colonne `categorie_produit` ou `categorie_formation` est renseignée, THEN THE Routing_Engine SHALL ajouter les instructions supplémentaires de la catégorie correspondante au prompt final.
9. WHEN le prompt final est assemblé, THE Routing_Engine SHALL retourner le texte complet avec toutes les variables substituées, prêt à être soumis à l'AI_Service.

---

### Requirement 3 : Gestion dynamique des templates de prompts

**User Story :** En tant qu'utilisateur administrateur, je veux pouvoir consulter, modifier et réinitialiser les templates de prompts directement depuis l'interface des Paramètres, afin de personnaliser le contenu généré sans redéploiement.

#### Acceptance Criteria

1. THE Template_Editor SHALL afficher la liste de tous les Prompt_Templates disponibles avec leur nom, leur catégorie (Document 1, 2 ou 3), leur type de contenu et leur plateforme cible.
2. WHEN un utilisateur sélectionne un Prompt_Template dans la liste, THE Template_Editor SHALL afficher le contenu éditable du template avec les variables `{{variable}}` visibles et identifiées.
3. THE Template_Editor SHALL afficher la liste des variables disponibles pour chaque template (ex : `{{nom_produit}}`, `{{probleme}}`, etc.) sous forme de référence consultable.
4. WHEN un utilisateur modifie et sauvegarde un Prompt_Template, THE Template_Editor SHALL persister la version modifiée en base de données et l'utiliser pour toutes les générations ultérieures.
5. WHEN un utilisateur demande la réinitialisation d'un Prompt_Template, THE Template_Editor SHALL restaurer la version par défaut (seed) et persister cette restauration en base de données.
6. THE Prompt_Template (stocké en BDD) SHALL contenir les champs : `id`, `name`, `category` (doc1/doc2/doc3), `content_type` (valeur de `type_contenu`), `platform` (TikTok/Facebook/LinkedIn/all), `publication_type` (video/message_linkedin/all), `body` (texte du template), `default_body` (texte de la version initiale, immuable), `updated_at`.

---

### Requirement 4 : Service IA de génération de texte (100 % gratuit)

**User Story :** En tant que développeur, je veux que le système utilise exclusivement des IA gratuites pour générer les scripts, storyboards et légendes, afin d'éliminer les coûts liés à OpenAI.

#### Acceptance Criteria

1. THE AI_Service SHALL utiliser Google Gemini Flash comme fournisseur principal de génération de texte via l'API Google AI Studio (gratuite).
2. IF la requête à Gemini Flash échoue (erreur réseau, rate limit, indisponibilité), THEN THE AI_Service SHALL basculer automatiquement vers le fournisseur fallback Groq API (modèle Llama 3.3 70B).
3. IF la requête à Groq API échoue également, THEN THE AI_Service SHALL basculer vers Ollama local (modèle Mistral ou Llama 3) et journaliser ce fallback.
4. THE AI_Service SHALL supprimer toute dépendance au SDK OpenAI `openai` pour la génération de scripts.
5. WHEN une génération de texte est demandée, THE AI_Service SHALL retourner le texte généré structuré selon le type de publication : `{ "script": "...", "legende": "..." }` pour une vidéo, ou `{ "message_linkedin": "..." }` pour un message LinkedIn.
6. WHEN `type_publication = message_linkedin`, THE AI_Service SHALL inclure dans le prompt les règles spécifiques LinkedIn (accroche 140-210 caractères, pas de lien externe, paragraphes courts, question ouverte, maximum 3 hashtags).
7. THE AI_Service SHALL journaliser le fournisseur utilisé pour chaque génération (Gemini / Groq / Ollama) afin de permettre le monitoring.

---

### Requirement 5 : Service de synthèse vocale Edge TTS

**User Story :** En tant que développeur, je veux que la synthèse vocale soit réalisée localement via Edge TTS (gratuit), afin d'éliminer les coûts de services de TTS payants.

#### Acceptance Criteria

1. THE TTS_Service SHALL utiliser la bibliothèque Python `edge-tts` (locale, gratuite, sans clé API) pour synthétiser le script textuel en fichier audio.
2. THE TTS_Service SHALL sélectionner la voix française (`fr-FR-DeniseNeural` ou équivalent) par défaut et la voix anglaise (`en-US-JennyNeural` ou équivalent) si le contenu est détecté comme anglophone.
3. WHEN la synthèse vocale est réalisée, THE TTS_Service SHALL produire un fichier MP3 et un fichier de timings précis au format JSON (`[{"word": "...", "offset_ms": 000, "duration_ms": 000}]`).
4. THE TTS_Service SHALL stocker le fichier MP3 et le fichier de timings dans MinIO (ou repli MySQL si MinIO indisponible).
5. WHEN la synthèse vocale est terminée, THE TTS_Service SHALL retourner l'URL du fichier MP3 et la liste des timings pour les étapes suivantes du pipeline.

---

### Requirement 6 : Génération des sous-titres SRT

**User Story :** En tant qu'utilisateur, je veux que chaque vidéo générée soit accompagnée de sous-titres synchronisés, afin d'assurer l'accessibilité et de maximiser l'engagement (notamment sur Facebook où le visionnage sans son est fréquent).

#### Acceptance Criteria

1. WHEN les timings Edge TTS sont disponibles, THE SRT_Generator SHALL générer un fichier `.srt` synchronisé avec la voix off.
2. THE SRT_Generator SHALL regrouper les mots en blocs de sous-titres d'au maximum 2 lignes et 42 caractères par ligne.
3. THE SRT_Generator SHALL formater chaque entrée SRT avec le numéro de séquence, les timestamps de début et de fin au format `HH:MM:SS,mmm --> HH:MM:SS,mmm`, et le texte du sous-titre.
4. THE SRT_Generator SHALL stocker le fichier `.srt` généré dans MinIO (ou repli MySQL).
5. WHEN le fichier SRT est généré, THE SRT_Generator SHALL retourner l'URL du fichier `.srt` pour l'étape de composition vidéo.

---

### Requirement 7 : Composition vidéo locale en 4 couches (MoviePy + FFmpeg)

**User Story :** En tant qu'utilisateur, je veux que les vidéos soient composées localement avec 4 couches (fond, branding, texte animé, audio), afin d'éliminer la dépendance à JSON2Video et Sora payants.

#### Acceptance Criteria

1. THE Video_Composer SHALL composer la vidéo finale en superposant 4 couches dans l'ordre suivant : fond (Couche 1), branding (Couche 2), texte animé (Couche 3), audio (Couche 4).
2. WHEN une Background_Asset est fournie dans `url_image_illustration` ou via les paramètres de branding, THE Video_Composer SHALL redimensionner dynamiquement l'image en : 9:16 (1080×1920 pixels) pour TikTok et Facebook ; 16:9 (1920×1080 pixels) pour LinkedIn.
3. IF aucune Background_Asset n'est fournie, THEN THE Video_Composer SHALL utiliser un fond généré programmatiquement (dégradé de couleurs de la charte de branding ou noir par défaut).
4. THE Video_Composer SHALL superposer en Couche 2 : un voile sombre semi-transparent (opacité 40-60 %) couvrant toute la surface, et le logo PNG transparent de la société positionné dans un coin fixe (coin inférieur droit par défaut) pendant toute la durée de la vidéo.
5. THE Video_Composer SHALL superposer en Couche 3 des blocs de texte animés (script découpé en segments) avec police sans-serif moderne (Roboto ou Montserrat téléchargée via Google Fonts), animation d'apparition progressive (fade-in par segment), hiérarchie claire (titre en grand, sous-titre en petit), marges de sécurité de 5 % de la largeur et de la hauteur.
6. THE Video_Composer SHALL synchroniser la Couche 3 (texte animé) avec les timings Edge TTS, de sorte que chaque segment de texte apparaisse en phase avec la parole correspondante.
7. THE Video_Composer SHALL intégrer en Couche 4 le fichier MP3 produit par le TTS_Service comme piste audio principale, la durée totale de la vidéo étant égale à la durée du fichier audio.
8. WHEN la composition est terminée, THE Video_Composer SHALL exporter la vidéo au format MP4 (codec H.264, audio AAC) et la stocker dans MinIO.
9. THE Video_Composer SHALL supprimer toute dépendance à JSON2Video et à l'API OpenAI Sora pour la génération vidéo.

---

### Requirement 8 : Pipeline de publication pour `type_publication = message_linkedin`

**User Story :** En tant qu'utilisateur, je veux que les publications de type `message_linkedin` soient générées et publiées directement sur LinkedIn sans passer par les étapes de synthèse vocale et de composition vidéo, afin d'accélérer le traitement.

#### Acceptance Criteria

1. WHEN `type_publication = message_linkedin`, THE Pipeline_V2 SHALL s'arrêter après l'étape 2 (génération IA) et ne pas déclencher les étapes TTS, SRT, ni Video_Composer.
2. WHEN le message LinkedIn est généré, THE Pipeline_V2 SHALL soumettre directement le texte à l'API LinkedIn via le composant de publication existant.
3. THE Pipeline_V2 SHALL respecter la règle de cohérence : `type_publication = message_linkedin` implique `plateforme_cible = LinkedIn`.
4. WHEN la publication du message LinkedIn est réussie, THE Pipeline_V2 SHALL mettre à jour le statut de la Excel_Row à `PUBLISHED` et journaliser la date et l'heure de publication.

---

### Requirement 9 : Pipeline complet pour `type_publication = video`

**User Story :** En tant qu'utilisateur, je veux que les publications de type `video` passent par les 5 étapes du pipeline (routage, génération IA, TTS, SRT, composition vidéo), afin de produire une vidéo MP4 prête à publier.

#### Acceptance Criteria

1. WHEN `type_publication = video`, THE Pipeline_V2 SHALL exécuter les étapes dans l'ordre séquentiel : Étape 1 (routage + injection variables) → Étape 2 (génération IA : script + légende) → Étape 3 (TTS : MP3 + timings) → Étape 4 (SRT : fichier `.srt`) → Étape 5 (composition vidéo : MP4 final).
2. IF une étape échoue, THEN THE Pipeline_V2 SHALL marquer la publication avec le statut `FAILED`, journaliser l'étape en échec et le message d'erreur, et ne pas bloquer le traitement des autres Excel_Rows.
3. WHEN la vidéo MP4 est produite, THE Pipeline_V2 SHALL la soumettre automatiquement à la publication sur la plateforme cible selon `plateforme_cible` : LinkedIn via l'API LinkedIn existante ; YouTube via YouTube Data API v3 existante ; TikTok via TikTok Content Posting API existante ; Facebook via Facebook Graph API.
4. WHEN la publication est réussie, THE Pipeline_V2 SHALL mettre à jour le statut à `PUBLISHED` et stocker l'URL de la publication.

---

### Requirement 10 : Publication planifiée et automatique

**User Story :** En tant qu'utilisateur, je veux que les publications soient automatiquement publiées à la date et heure planifiées dans les colonnes `date_publication` et `ordre_priorite` du tableau Excel, afin de ne pas intervenir manuellement.

#### Acceptance Criteria

1. THE Publication_Scheduler SHALL lire les colonnes `date_publication` et `ordre_priorite` de chaque Excel_Row pour planifier l'exécution du pipeline.
2. WHEN `date_publication` est renseignée, THE Publication_Scheduler SHALL déclencher le pipeline à la date et à l'heure spécifiées (fuseau horaire `Africa/Douala` par défaut, configurable).
3. WHEN plusieurs publications sont planifiées le même jour, THE Publication_Scheduler SHALL les traiter dans l'ordre croissant de `ordre_priorite` (1 = priorité haute).
4. IF `date_publication` est vide ou passée, THEN THE Publication_Scheduler SHALL déclencher le pipeline immédiatement et journaliser cet événement.
5. THE Publication_Scheduler SHALL utiliser le composant APScheduler existant sans remplacement.

---

### Requirement 11 : Intégration Facebook (nouvelle plateforme)

**User Story :** En tant qu'utilisateur, je veux pouvoir publier des vidéos et messages sur Facebook via Facebook Graph API, afin d'étendre la portée des publications.

#### Acceptance Criteria

1. THE Pipeline_V2 SHALL intégrer la Facebook Graph API comme nouvelle plateforme de publication, en complément de LinkedIn, YouTube et TikTok.
2. WHEN `plateforme_cible = Facebook` ET `type_publication = video`, THE Pipeline_V2 SHALL uploader la vidéo MP4 sur une Page Facebook via Facebook Graph API et publier la légende générée en description.
3. WHEN l'authentification OAuth Facebook est effectuée, THE Pipeline_V2 SHALL stocker le token d'accès de manière chiffrée dans la base de données existante (table `social_oauth_connections`).
4. IF le token Facebook est expiré, THEN THE Pipeline_V2 SHALL tenter un rafraîchissement automatique avant la publication et signaler l'échec si le rafraîchissement échoue.

---

### Requirement 12 : Suppression des dépendances payantes

**User Story :** En tant que responsable technique, je veux que le système ne fasse plus appel à aucun service payant (OpenAI, JSON2Video, Sora), afin d'atteindre un coût d'exploitation nul côté API.

#### Acceptance Criteria

1. THE Pipeline_V2 SHALL ne contenir aucun appel aux endpoints de l'API OpenAI (`api.openai.com`) pour la génération de scripts ou de vidéos.
2. THE Pipeline_V2 SHALL ne contenir aucun appel aux endpoints de l'API JSON2Video pour la composition vidéo.
3. THE Pipeline_V2 SHALL ne contenir aucun appel aux endpoints de l'API Sora/OpenAI Video pour la génération vidéo.
4. THE Pipeline_V2 SHALL retirer les clés de configuration `OPENAI_API_KEY` (pour scripts), `JSON2VIDEO_API_KEY` et `SORA_API_KEY` de la liste des variables d'environnement actives, et les remplacer par `GEMINI_API_KEY` et `GROQ_API_KEY`.
5. WHERE les dépendances aux SDKs OpenAI, JSON2Video et Sora sont présentes dans `requirements.txt`, THE Pipeline_V2 SHALL les supprimer et les remplacer par `google-generativeai`, `groq`, `edge-tts` et `moviepy`.

---

### Requirement 13 : Conservation de l'architecture et des composants existants

**User Story :** En tant que développeur, je veux que toute l'architecture existante (FastAPI, SQLAlchemy, MySQL, MinIO, React, Tailwind, APScheduler, OAuth sociaux) soit préservée, afin de minimiser les risques de régression.

#### Acceptance Criteria

1. THE Pipeline_V2 SHALL conserver l'authentification JWT existante (endpoints `/auth`, tokens d'accès et de rafraîchissement) sans modification.
2. THE Pipeline_V2 SHALL conserver les modèles de données SQLAlchemy existants (`User`, `Project`, `SourceDocument`, `ScriptVersion`, `VideoVersion`, `Publication`, `CompanyBranding`).
3. THE Pipeline_V2 SHALL conserver les intégrations OAuth sociales existantes pour LinkedIn, YouTube et TikTok.
4. THE Pipeline_V2 SHALL conserver l'interface Google Sheets (Mode A du Dashboard) sans modification.
5. THE Pipeline_V2 SHALL conserver le service CompanyBranding (logo, couleurs) et l'utiliser pour alimenter la Couche 2 (branding) du Video_Composer.
6. THE Pipeline_V2 SHALL conserver le scheduler APScheduler existant et l'étendre pour les nouvelles publications planifiées.
7. THE Pipeline_V2 SHALL conserver le frontend React 19 + TypeScript + Tailwind existant et y ajouter uniquement les nouveaux composants nécessaires (Template_Editor, suivi de pipeline).

---

### Requirement 14 : Interface de gestion des templates dans les Paramètres (Frontend)

**User Story :** En tant qu'utilisateur, je veux accéder à une nouvelle section dans la page Paramètres pour gérer les templates de prompts, afin de pouvoir personnaliser les prompts sans accès au code.

#### Acceptance Criteria

1. THE Template_Editor SHALL être accessible depuis la page Paramètres existante via un nouvel onglet ou une nouvelle section « Templates de prompts ».
2. THE Template_Editor SHALL afficher une liste filtrée et triable des Prompt_Templates par catégorie (Document 1, 2, 3), type de contenu et plateforme.
3. WHEN un Prompt_Template est sélectionné, THE Template_Editor SHALL ouvrir un éditeur de texte (textarea avec monospaced font) affichant le contenu du template.
4. THE Template_Editor SHALL mettre en évidence visuellement les variables `{{variable}}` dans le texte du template (ex : coloration syntaxique ou encadrement).
5. WHEN l'utilisateur soumet une modification, THE Template_Editor SHALL appeler l'endpoint `PATCH /prompt-templates/{id}` et afficher un message de confirmation ou d'erreur.
6. WHEN l'utilisateur demande la réinitialisation, THE Template_Editor SHALL appeler l'endpoint `POST /prompt-templates/{id}/reset` et afficher le contenu par défaut restauré.
7. THE Template_Editor SHALL être conforme aux standards d'accessibilité WCAG 2.1 AA pour les interactions clavier et les contrastes de couleurs.

---

### Requirement 15 : Monitoring et suivi du pipeline

**User Story :** En tant qu'utilisateur, je veux voir le statut en temps réel de chaque publication en cours de traitement dans le pipeline, afin d'identifier rapidement les erreurs et les succès.

#### Acceptance Criteria

1. THE Pipeline_V2 SHALL exposer un endpoint `GET /pipeline/status/{batch_id}` retournant pour chaque Excel_Row le statut courant (`PENDING`, `ROUTING`, `GENERATING`, `TTS`, `SRT`, `COMPOSING`, `PUBLISHING`, `PUBLISHED`, `FAILED`) et le message d'erreur éventuel.
2. THE Pipeline_V2 SHALL mettre à jour le statut de chaque Excel_Row à chaque transition d'étape et le persister en base de données.
3. WHEN une publication passe au statut `FAILED`, THE Pipeline_V2 SHALL journaliser l'étape en échec, le message d'erreur complet et le stack trace dans les logs de l'application.
4. THE Pipeline_V2 SHALL exposer un endpoint `GET /pipeline/logs/{batch_id}` retournant les logs structurés (JSON) du traitement par batch.

---

### Requirement 16 : Lecteur vidéo intégré dans l'application

**User Story :** En tant qu'utilisateur, je veux pouvoir visionner les vidéos générées directement dans l'application sans quitter l'interface, afin de valider le rendu avant publication.

#### Acceptance Criteria

1. WHEN une vidéo passe au statut `PUBLISHED` ou `COMPOSING` (composition terminée), THE PipelineMonitor SHALL afficher un bouton "Visionner" sur la ligne correspondante.
2. WHEN l'utilisateur clique sur "Visionner", THE application SHALL ouvrir un lecteur vidéo intégré (modal ou panneau latéral) affichant la vidéo MP4 stockée dans MinIO via une URL présignée.
3. THE Video_Player SHALL supporter les contrôles standard : lecture/pause, barre de progression, volume, plein écran.
4. THE Video_Player SHALL afficher les métadonnées de la vidéo : `id_video`, `plateforme_cible`, `duree_souhaitee`, date de génération.
5. WHEN l'URL présignée MinIO expire (TTL 24 h), THE Video_Player SHALL régénérer automatiquement une nouvelle URL présignée via l'endpoint `GET /pipeline/video/{row_id}/stream-url` avant d'afficher la vidéo.
6. THE Video_Player SHALL être accessible depuis le `PipelineMonitor` et depuis une éventuelle page d'historique des batches.
