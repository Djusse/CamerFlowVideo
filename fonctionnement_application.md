# Fonctionnement de l'Application CamerFlow

> Document de référence décrivant le fonctionnement complet de l'application — les 3 modes de génération de contenu, les colonnes Excel exhaustives, la visualisation et le téléchargement des vidéos.

---

## Architecture générale

CamerFlow est une plateforme d'automatisation vidéo IA. Elle offre **3 modes de génération de contenu**, tous accessibles depuis le Dashboard (`/dashboard`).

Le pipeline de génération vidéo repose sur une stack **100 % gratuite** :
- **IA** : Gemini Flash (principal) → Groq / LLaMA 3.3 70B (fallback 1) → Ollama local Mistral (fallback 2)
- **Synthèse vocale** : Edge TTS (local, sans clé API)
- **Composition vidéo** : MoviePy + FFmpeg (local)
- **Sous-titres** : SRTGenerator (synchronisé sur les timings Edge TTS)
- **Stockage** : MinIO (S3 compatible)

---

## Mode A — Google Sheets

### Description
Connecter un Google Sheet contenant N lignes au format **Document 0** (32 colonnes). Chaque ligne valide est traitée par le **Pipeline V2** (même moteur que le Mode C Excel).

### Prérequis
- Un compte Google connecté via OAuth dans l'onglet Authentification
- Un Google Sheet avec les colonnes Document 0 (identique au fichier Excel Mode C)

### Étapes
1. Dashboard → cliquer **"Connecter Google Sheets"**
2. Onglet **Authentification** → cliquer **"Nouvelle connexion"** → autoriser l'accès Google
3. Onglet **Import de données** → coller l'URL du Google Sheet → cliquer **"Importer les données"**
4. Onglet **Aperçu** → vérifier les lignes (id_video, type_contenu, plateforme, date planifiée…) → cocher les lignes → cliquer **"Lancer"**
5. Le **PipelineMonitor** s'affiche avec le `batch_id` : suivi en temps réel, visionnage et téléchargement des vidéos générées
6. Option **Mode Automatique (Robot)** : le scheduler traite les nouvelles lignes ajoutées au sheet toutes les 2 minutes

### Format du Google Sheet
Le sheet doit comporter **exactement les mêmes colonnes** que le fichier Excel Mode C (Document 0) :
- Colonnes obligatoires : `id_video`, `type_contenu`, `type_publication`, `plateforme_cible`, `duree_souhaitee`, `nom_produit`, `probleme_resolu`, `solution_proposee`, `benefice_principal`, `appel_action`, `date_publication`
- Colonnes optionnelles : branding, formation, ton, hashtags, etc. (voir section Mode C)

### Visualisation et téléchargement
- Dans l'onglet **Aperçu**, après lancement : bouton **Visionner** dans le PipelineMonitor
- Bouton **Télécharger** dans le lecteur vidéo pour sauvegarder le MP4

---

## Mode B — Workflow guidé (projet par projet)

### Description
Créer un projet manuellement, uploader des fichiers sources (PDF, DOCX, TXT, URL), laisser l'IA générer un script, le valider, puis générer la vidéo via le **Pipeline V2**.

### Prérequis
- Fichiers sources disponibles (PDF, DOCX, TXT) ou une URL ou une idée en texte libre
- Clés IA configurées dans Paramètres (Gemini / Groq / Ollama pour la vidéo)

### Étapes détaillées

#### Étape 1 — Créer le projet
1. Dashboard → cliquer **"Créer un nouveau projet"**
2. Donner un nom au projet, choisir les plateformes de destination (LinkedIn, TikTok, YouTube)
3. Confirmer → navigation automatique vers le **ProjectWorkspace**

#### Étape 2 — Sources
1. Dans l'espace de travail, glisser-déposer vos fichiers (PDF, DOCX, TXT) ou cliquer **"Parcourir"**
2. Configurer les paramètres :
   - **Plateforme cible** : LinkedIn / TikTok / YouTube
   - **Durée cible** : curseur libre de 4 à 60 secondes
   - **Style** : Inbound marketing / Direct sales / Educational
   - **Objectif** : Génération de leads / Brand awareness / Engagement
   - **Format** : Paysage HD (16:9) / Portrait HD (9:16) / Paysage Full HD / Portrait Full HD
3. Cliquer **"Générer le script"** → l'IA (OpenAI v1) analyse les sources et produit un script structuré

#### Étape 3 — Script
1. Relire le script généré dans l'éditeur
2. Modifier manuellement si nécessaire (édition libre de chaque scène)
3. Cliquer **"Valider le script"** → passage automatique à l'étape suivante

#### Étape 4 — Génération vidéo (Pipeline V2)
1. Remplir les **5 champs obligatoires** du formulaire Pipeline V2 :
   - Nom du produit / service
   - Problème résolu
   - Solution proposée
   - Bénéfice principal
   - Appel à l'action
2. Choisir la plateforme cible, le type de contenu et la durée
3. Cliquer **"Lancer la génération vidéo"**
4. Le **PipelineMonitor** s'affiche avec le suivi temps réel :
   `PENDING → ROUTING → GENERATING → TTS → SRT → COMPOSING → PUBLISHING → PUBLISHED`
5. Une fois `PUBLISHED`, cliquer **"Continuer"**

#### Étape 5 — Visualisation et publication
1. Le lecteur vidéo s'affiche avec la vidéo générée
2. Bouton **"Valider la vidéo"** → passage à l'étape Publication
3. Sélectionner les plateformes connectées et publier

### Visualisation et téléchargement (Mode B)
- Lecteur vidéo intégré à l'étape 3 du ProjectWorkspace
- Bouton **Télécharger** disponible directement dans le lecteur (`a.download = video-{projectId}.mp4`)
- Si la vidéo vient du Pipeline V2, bouton **"Visionner"** dans le PipelineMonitor → ouvre le `VideoPlayer` avec URL présignée MinIO valide 1h
- L'URL présignée est régénérée automatiquement si elle expire (rechargement transparent)

---

## Mode C — Pipeline V2 Excel (le plus puissant)

### Description
Importer un fichier Excel `.xlsx` ou `.xls` contenant N lignes. Chaque ligne déclenche un pipeline complet et autonome : routage du prompt, génération IA, TTS, SRT, composition vidéo, publication.

### Prérequis
- Un fichier `.xlsx` ou `.xls` correctement formaté (voir colonnes ci-dessous)
- Clés IA configurées dans Paramètres (Gemini / Groq / Ollama)
- Comptes sociaux connectés si publication automatique souhaitée

### Étapes
1. Dashboard → cliquer **"Importer Excel Pipeline V2"**
2. Glisser-déposer ou sélectionner le fichier `.xlsx` / `.xls`
3. Cliquer **"Lancer le pipeline"**
4. Le **PipelineMonitor** s'affiche avec le suivi temps réel pour chaque ligne :
   - Pour `type_publication = video` : `PENDING → ROUTING → GENERATING → TTS → SRT → COMPOSING → PUBLISHING → PUBLISHED`
   - Pour `type_publication = message_linkedin` : `PENDING → ROUTING → GENERATING → PUBLISHING → PUBLISHED` (pas de TTS, SRT, ni vidéo)
5. Pour chaque ligne `PUBLISHED`, cliquer **"Visionner"** → lecteur vidéo intégré

---

## Format Excel complet — Toutes les colonnes

### Colonnes obligatoires (11 colonnes)

Ces colonnes doivent être présentes dans le fichier Excel. Toute ligne avec une colonne obligatoire manquante ou vide est **rejetée**.

| Colonne | Type | Valeurs acceptées | Description |
|---------|------|-------------------|-------------|
| `id_video` | Texte | Libre (ex: `VID001`) | Identifiant unique de la publication |
| `type_contenu` | Texte | `logiciel`, `formation`, `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif` | Détermine le Document de prompt (1, 2 ou 3) |
| `type_publication` | Texte | `video`, `message_linkedin` | Type de sortie : vidéo composée ou message texte LinkedIn |
| `plateforme_cible` | Texte | `TikTok`, `Facebook`, `LinkedIn` | Plateforme de destination |
| `duree_souhaitee` | Entier | `15`, `30`, `60` | Durée en secondes (obligatoire si `type_publication = video`, vide autorisé pour `message_linkedin`) |
| `nom_produit` | Texte | Libre | Nom du logiciel / de la formation / de l'entreprise / du projet / de l'équipe |
| `probleme_resolu` | Texte | Libre | Problème que le produit ou service résout |
| `solution_proposee` | Texte | Libre | La solution apportée / ce que l'on va apprendre / l'approche adoptée |
| `benefice_principal` | Texte | Libre | Le bénéfice principal / résultat attendu / ce qui nous distingue |
| `appel_action` | Texte | Libre | Formulation de l'appel à l'action final |
| `date_publication` | Date | `YYYY-MM-DD`, `DD/MM/YYYY`, `YYYY-MM-DD HH:MM:SS` | Date/heure planifiée de publication (**obligatoire**) |

### Colonnes optionnelles (21 colonnes)

Ces colonnes ne sont pas obligatoires pour qu'une ligne soit acceptée, mais elles enrichissent les prompts IA (injection `{{variable}}` ou instructions contextuelles).

| Colonne | Type | Description |
|---------|------|-------------|
| `preuve_chiffree` | Texte | Statistique ou chiffre clé (ex. `-30 % de coûts`) |
| `temoignage_client` | Texte | Témoignage client |
| `argument_differenciant` | Texte | Argument différenciant |
| `categorie_produit` | Texte | Catégorie produit (`ERP`, `CRM`, `SaaS RH`…) |
| `categorie_formation` | Texte | Catégorie formation (`Management`, `Excel avancé`…) |
| `formateur` | Texte | Nom du formateur |
| `nom_entreprise` | Texte | Nom de l'entreprise (branding) |
| `mission` | Texte | Mission de l'entreprise |
| `valeur_ajoutee` | Texte | Valeur ajoutée |
| `nom_dirigeant` | Texte | Nom du dirigeant |
| `fonction_dirigeant` | Texte | Fonction du dirigeant |
| `parcours_dirigeant` | Texte | Parcours du dirigeant |
| `projet_marquant` | Texte | Projet marquant (branding_projet) |
| `client_projet` | Texte | Client du projet |
| `probleme_client` | Texte | Problème du client |
| `resultat_obtenu` | Texte | Résultat obtenu pour le client |
| `sujet_educatif` | Texte | Sujet éducatif |
| `message_educatif` | Texte | Message éducatif |
| `ton_souhaite` | Texte | Ton souhaité (`Dynamique`, `Professionnel`, `Convivial`…) |
| `hashtags_suggeres` | Texte | Hashtags suggérés |
| `url_image_illustration` | URL | Image de fond vidéo (sinon dégradé automatique) |
| `longueur_message` | Texte | Longueur message LinkedIn (`court`, `moyen`, `long`) |

> **Note sur `branding_projet`** : si `type_contenu = branding_projet` et que les colonnes `projet_marquant`, `client_projet`, `probleme_client`, `resultat_obtenu` sont toutes vides, la ligne est **conservée** mais un WARNING est loggé.

### Règles de cohérence (validation métier)

| Règle | Comportement |
|-------|-------------|
| `type_publication = message_linkedin` ET `plateforme_cible ≠ LinkedIn` | Ligne **rejetée** — message LinkedIn uniquement pour la plateforme LinkedIn |
| `type_publication = video` ET `duree_souhaitee` pas dans `{15, 30, 60}` | Ligne **rejetée** — durée invalide |
| `type_publication = message_linkedin` ET `duree_souhaitee` vide | Ligne **acceptée** — durée ignorée pour les messages LinkedIn |

### Matrice de routage des templates

Le pipeline V2 possède **9 templates de prompts** (3 types de contenu × 3 plateformes) :

| `type_contenu` | Document | Plateforme | Template utilisé |
|----------------|----------|------------|------------------|
| `logiciel` | Document 1 | TikTok | Doc 1 × TikTok |
| `logiciel` | Document 1 | Facebook | Doc 1 × Facebook |
| `logiciel` | Document 1 | LinkedIn | Doc 1 × LinkedIn |
| `formation` | Document 2 | TikTok | Doc 2 × TikTok |
| `formation` | Document 2 | Facebook | Doc 2 × Facebook |
| `formation` | Document 2 | LinkedIn | Doc 2 × LinkedIn |
| `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif` | Document 3 | TikTok | Doc 3 × TikTok |
| `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif` | Document 3 | Facebook | Doc 3 × Facebook |
| `branding_entreprise`, `branding_projet`, `branding_equipe`, `educatif` | Document 3 | LinkedIn | Doc 3 × LinkedIn |

Ces templates sont **éditables** depuis Paramètres → section "Templates de prompts".

### Variables disponibles dans les templates

Toutes les colonnes du tableau Excel (obligatoires et optionnelles) sont disponibles comme variables `{{variable}}` dans les templates de prompts. Si une variable est vide dans la ligne Excel, elle est substituée par une chaîne vide.

Variables principales utilisées dans les templates par défaut :
- `{{nom_produit}}`, `{{probleme_resolu}}`, `{{solution_proposee}}`, `{{benefice_principal}}`, `{{appel_action}}`

Variables additionnelles disponibles pour les templates personnalisés :
- `{{id_video}}`, `{{type_contenu}}`, `{{type_publication}}`, `{{plateforme_cible}}`, `{{duree_souhaitee}}`
- `{{preuve_chiffree}}`, `{{temoignage_client}}`, `{{argument_differenciant}}`
- `{{url_image_illustration}}`, `{{categorie_produit}}`, `{{categorie_formation}}`, `{{formateur}}`
- `{{nom_entreprise}}`, `{{mission}}`, `{{valeur_ajoutee}}`, `{{nom_dirigeant}}`, `{{fonction_dirigeant}}`, `{{parcours_dirigeant}}`
- `{{date_publication}}`, `{{ton_souhaite}}`, `{{hashtags_suggeres}}`, `{{longueur_message}}`
- `{{projet_marquant}}`, `{{client_projet}}`, `{{probleme_client}}`, `{{resultat_obtenu}}`
- `{{sujet_educatif}}`, `{{message_educatif}}`

### Adaptations automatiques du prompt

En plus de l'injection des variables, le RoutingEngine ajoute automatiquement :

**Par plateforme :**
- `TikTok` → accroche dès la 1re seconde, phrases 5-8 mots, rythme soutenu
- `Facebook` → accroche dans les 3 premières secondes, sous-titres indispensables
- `LinkedIn` → accroche 140-210 caractères, ton professionnel, orienté ROI

**Par durée :**
- `15 sec` → script ~25 mots
- `30 sec` → script ~50 mots
- `60 sec` → script ~100 mots

**Par catégorie (si renseignée) :**
- `categorie_produit` renseigné → "Ce contenu concerne la catégorie de produit : «…»"
- `categorie_formation` renseigné → "Cette formation appartient à la catégorie : «…»"

---

## Pipeline de génération vidéo — Étapes techniques

### Pour `type_publication = video`

```
Étape 1 : ROUTING
  → RoutingEngine sélectionne le template (doc1/doc2/doc3 × plateforme)
  → Injecte toutes les variables {{variable}} depuis la ligne Excel
  → Ajoute les instructions plateforme + durée + catégorie
  → Produit le prompt final

Étape 2 : GENERATING
  → AIServiceV2 soumet le prompt à Gemini Flash
  → Si échec → bascule sur Groq (LLaMA 3.3 70B)
  → Si échec → bascule sur Ollama local (Mistral)
  → Retourne { "script": "...", "legende": "..." }

Étape 3 : TTS
  → TTSService synthétise le script avec Edge TTS
  → Voix française (fr-FR-DeniseNeural) par défaut
  → Produit un fichier MP3 + timings JSON mot par mot
  → Stocke dans MinIO : pipeline/batches/{batch_id}/{row_id}/audio.mp3

Étape 4 : SRT
  → SRTGenerator crée les sous-titres synchronisés
  → ≤ 2 lignes × ≤ 42 caractères par bloc
  → Stocke dans MinIO : pipeline/batches/{batch_id}/{row_id}/subtitles.srt

Étape 5 : COMPOSING
  → VideoComposer assemble 4 couches :
    Couche 1 : Fond — image de url_image_illustration (redimensionnée en cover)
               OU dégradé programmatique (couleurs branding)
    Couche 2 : Branding — voile semi-transparent 50% + logo entreprise (coin bas-droit)
    Couche 3 : Texte animé — segments synchronisés sur les timings TTS
               Police Roboto/Montserrat, fade-in 0.3s, marges de sécurité 5%
    Couche 4 : Audio — MP3 Edge TTS intégré
  → Résolution : TikTok/Facebook = 1080×1920 (9:16) ; LinkedIn = 1920×1080 (16:9)
  → Exporte en MP4 (H.264, AAC, 30fps)
  → Stocke dans MinIO : pipeline/batches/{batch_id}/{row_id}/video.mp4

Étape 6 : PUBLISHING
  → SocialPublisher publie le MP4 sur la plateforme cible
  → Marque la ligne PUBLISHED + enregistre l'URL externe
```

### Pour `type_publication = message_linkedin`

```
Étape 1 : ROUTING   → même logique, template LinkedIn
Étape 2 : GENERATING → AIServiceV2 retourne { "message_linkedin": "..." }
Étape 3 : PUBLISHING → publie directement le texte sur LinkedIn
         (pas de TTS, SRT, ni VideoComposer)
```

---

## Visualisation et téléchargement — Tous modes

> **Principe** : quelle que soit la façon dont la vidéo a été générée, elle peut toujours être visionnée et téléchargée.

### Mode A (Google Sheets)
- Navigation : Dashboard → Projets récents → cliquer sur le projet → Étape 3 (Vidéo)
- Lecteur vidéo intégré dans le ProjectWorkspace
- Bouton **Télécharger** : déclenche un téléchargement direct du fichier MP4

### Mode B (Workflow guidé)
- Lecteur vidéo intégré à l'étape 3 du ProjectWorkspace pendant la génération
- Bouton **"Visionner"** dans le PipelineMonitor dès qu'une ligne est `PUBLISHED`
- Bouton **Télécharger** dans le lecteur
- URL présignée MinIO valide 1 heure, régénérée automatiquement si expirée

### Mode C (Pipeline V2 Excel)
- Dans la modal **PipelineMonitor** : bouton **"Visionner"** sur chaque ligne `PUBLISHED`
- Ouvre le composant **VideoPlayer** (modal overlay)
- Contrôles HTML5 natifs : lecture/pause, progression, volume, plein écran
- URL présignée MinIO valide 1 heure (endpoint `GET /api/v1/pipeline/video/{row_id}/stream-url`)
- En cas d'expiration : le VideoPlayer re-fetch automatiquement l'URL
- **Téléchargement** : clic droit sur le lecteur vidéo HTML5 → "Enregistrer la vidéo sous..."

> **Note** : un endpoint dédié `GET /api/v1/pipeline/video/{row_id}/stream-url` génère l'URL présignée MinIO. Ce endpoint vérifie que la ligne appartient à l'utilisateur connecté et que son statut est `PUBLISHED`.

---

## Configuration requise

### Clés API (Paramètres → Section "Services API")

| Service | Variable d'env | Obligatoire | Usage |
|---------|---------------|-------------|-------|
| Google Gemini | `GEMINI_API_KEY` | Recommandé | IA principale Pipeline V2 |
| Groq | `GROQ_API_KEY` | Optionnel | Fallback IA #1 |
| Ollama | Local (pas de clé) | Optionnel | Fallback IA #2 (Mistral local) |
| OpenAI | `OPENAI_API_KEY` | Pour Mode B étape script | Génération du script (Mode B) |

### Connexions réseaux sociaux (Paramètres → Réseaux Sociaux)

| Plateforme | Prérequis | Usage |
|------------|-----------|-------|
| LinkedIn | OAuth 2.0 | Publication vidéo + message |
| TikTok | OAuth 2.0 + App TikTok | Publication vidéo |
| YouTube | OAuth 2.0 (Google) | Publication vidéo |
| Facebook | OAuth 2.0 (App Meta) | Publication vidéo sur Pages |

---

## Points de vigilance

1. **`message_linkedin` → toujours `plateforme_cible = LinkedIn`** : les lignes avec message_linkedin + autre plateforme sont rejetées silencieusement.

2. **`duree_souhaitee` pour les vidéos** : seules les valeurs `15`, `30` et `60` sont acceptées. Toute autre valeur (ex: 45) rejettera la ligne.

3. **`branding_projet` sans données projet** : la ligne est traitée mais la qualité sera réduite — remplir `projet_marquant`, `client_projet`, `probleme_client`, `resultat_obtenu` pour de meilleurs résultats.

4. **`url_image_illustration`** : si absente, le fond est un dégradé généré à partir des couleurs de branding configurées dans Paramètres. Préférer une image pour un rendu plus professionnel.

5. **Isolation des erreurs** : dans un batch de N lignes, si une ligne échoue (FAILED), les autres continuent à être traitées. Il n'y a pas d'arrêt du batch sur erreur individuelle.

6. **Templates modifiables** : les 9 templates de prompts sont éditables depuis Paramètres → Templates de prompts. Le bouton "Réinitialiser" restaure le contenu par défaut.
