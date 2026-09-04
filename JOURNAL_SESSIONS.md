# JOURNAL DES SESSIONS DE DEVELOPPEMENT — CamerFlowVideo

> But de ce fichier : Enregistrement chronologique de toutes les decisions techniques.
> Toute IA reprenant ce projet doit lire ce fichier EN PREMIER.

---

## INFORMATIONS DU PROJET

| Champ | Valeur |
|---|---|
| Nom du projet | CamerFlowVideo |
| Repertoire racine | /home/delta/Stage/projet/CamerFlow/CamerFlowVideo/ |
| Backend | FastAPI + Python 3.x (/Backend/) |
| Frontend | React / TypeScript (/Frontend/) |
| Base de donnees | MySQL (via SQLAlchemy) |
| Stockage fichiers | MinIO (avec fallback MySQL) |
| Moteur video | MoviePy + Edge TTS + PIL/Pillow |
| LLM primaire | Google Gemini 3.6 Flash (gratuit, 20 req/jour) |
| LLM fallback | Groq (LLaMA/Qwen, 1000-14400 req/jour gratuit) |
| Serveur backend | Uvicorn sur http://localhost:8000 |
| Serveur frontend | Vite/npm sur http://localhost:5173 |

---

## ARCHITECTURE DES FICHIERS CLES

```
CamerFlowVideo/
├── Backend/app/
│   ├── api/v1/endpoints/
│   │   ├── scripts.py           # Generation et recuperation des scripts
│   │   ├── projects.py          # CRUD projets + extract-terms
│   │   └── videos.py            # Endpoints de generation video
│   ├── services/
│   │   ├── video_composer.py    # MOTEUR DE COMPOSITION VIDEO (MoviePy + PIL)
│   │   ├── tts_service.py       # Synthese vocale Edge TTS
│   │   ├── srt_generator.py     # Generation des timings/sous-titres
│   │   ├── source_analyzer.py   # Extraction IA des termes cles
│   │   ├── workflow_orchestrator.py  # Orchestrateur du pipeline complet
│   │   └── script_generation/
│   │       ├── gemini.py        # Generateur via Gemini
│   │       └── groq.py          # Generateur via Groq (fallback)
│   └── utils/font_utils.py      # Telechargement et cache des polices
├── Frontend/src/
│   ├── components/
│   │   ├── ScriptEditor.tsx     # Editeur de scenes (narration seulement)
│   │   ├── VideoPreview.tsx     # Previsualisation + lancement generation
│   │   └── TermsValidationModal.tsx
│   └── pages/ProjectWorkspace.tsx
├── demo_tiktok_9_16.mp4         # TikTok/Shorts 1080x1920 - VALIDEE
├── demo_youtube_16_9.mp4        # YouTube 1920x1080 - VALIDEE
├── demo_linkedin_4_5.mp4        # LinkedIn 1080x1350 - VALIDEE
├── JOURNAL_SESSIONS.md          # Ce fichier (lire en premier)
├── RECAPITULATIF_TACHES_ACCOMPLIES.md
└── DOCUMENTATION_MODE_B.md
```

---

## SESSION 1 — Fondations et Migration Stack Gratuite

Date : Avant 2026-09-03. Voir RECAPITULATIF_TACHES_ACCOMPLIES.md pour le detail.

- Migration complete vers stack IA gratuite (Gemini + Groq)
- Suppression du champ Description Visuelle dans l'editeur de script
- Creation du service SourceAnalyzer pour extraction IA par domaine
- Creation du composant TermsValidationModal
- Pipeline complet : Sources > Extraction > Validation > Script > Video

---

## SESSION 2 — Moteur Video MoviePy et Branding Multi-Format

**Date** : 2026-09-03  
**Agents IA utilises** : Gemini Flash (High) + Claude Sonnet 4.6

### Corrections critiques apportees

**1. Edge TTS 6.1.12 -> 7.2.8**
- Probleme : Erreur 403 Access Denied
- Solution : requirements.txt mis a jour

**2. Correction MoviePy use_bgr_color_conv**
- Probleme : TypeError unexpected keyword argument
- Fichier : /Backend/app/services/video_composer.py

**3. Remplacement ImageMagick par PIL pour le rendu texte**
- Probleme : ImageMagick non installe, bloquait les sous-titres
- Solution : Reecriture _build_text_layer() avec PIL natif

**4. Correction 401 Unauthorized sur lecture audio**
- Probleme : Lecture via URL HTTP interne expiree
- Solution : Lecture directe bytes depuis MySQL/MinIO

**5. Refonte prompt Groq**
- Probleme : Retournait le placeholder 'Texte voix off et defilant'
- Fichier : /Backend/app/services/script_generation/groq.py

**6. Nettoyage balises think (modeles Qwen/DeepSeek)**
- Probleme : Cassait le parsing JSON de la reponse
- Solution : re.sub pour supprimer les balises think avant parsing

---

### Branding Megasoft (banniere fixe dans TOUTES les videos)

Contenu :
- MEGASOFT — Solution & Innovation Video (Titre gras)
- WEB: www.megasoftcm.com (couleur accent #4DA3FF)
- EMAIL: megasoft@megasoftcm.com
- TEL: (+237) 222 318 123 / 657 355 858
- LOCALISATION: YAOUNDE - PO BOX: 7136

Regles d'affichage :
- AUCUN emoji/sticker (problemes compatibilite police systeme)
- Toutes les lignes en GRAS (Bold)
- Fond carte #1B2636 sans contour bleu
- Position 5-7% du haut de l'ecran selon format

---

### Specifications Multi-Format FINALES

| Format | Resolution | Titre | Infos entreprise | Sous-titres | Header Y | Sub Y |
|---|---|---|---|---|---|---|
| TikTok/Shorts | 1080x1920 (9:16) | 50pt Bold | 24pt Bold | 36pt Bold | 5% top | 16% bottom |
| YouTube | 1920x1080 (16:9) | 44pt Bold | 22pt Bold | 30pt Bold | 4% top | 10% bottom |
| LinkedIn | 1080x1350 (4:5) | 38pt Bold | 20pt Bold | 28pt Bold | 4% top | 12% bottom |

### Palette de couleurs officielle

| Couleur | Hex | Utilisation |
|---|---|---|
| Fond principal | #0D1117 | Arriere-plan video |
| Cartes/encadres | #1B2636 | Header branding + sous-titres |
| Accents | #4DA3FF | URL et informations contact |
| Texte | #FFFFFF | Titre et texte principal |

### Videos V4 generees (SANS cadre bleu, Titre & Infos centres, Subtitres remontes, Waveform animee)

Les 3 fichiers videos finaux a la racine prennent en compte les 5 demandes d'ajustement de l'utilisateur :

- **`v4_tiktok_9_16.mp4`** (3.0 MB — TikTok/Shorts 1080x1920, 9:16)
- **`v4_youtube_16_9.mp4`** (3.3 MB — YouTube 1920x1080, 16:9)
- **`v4_linkedin_4_5.mp4`** (2.9 MB — LinkedIn 1080x1350, 4:5)

#### Modifications v4 appliquees :
1. **Police des informations entreprise agrandie** : augmentation nette de la taille (32pt sur TikTok).
2. **Suppression integrale du cadre fond bleu** : aucun encadre ni carte autour du header et des sous-titres, texte affiche directement sur le fond uni.
3. **Sous-titres remontes** : positionnes a 65% de la hauteur de l'ecran pour eviter la barre d'interface mobile.
4. **Centrage horizontal du titre et des infos** : le titre de la video et les 4 lignes de contact de l'entreprise sont rigoureusement centres.
5. **Onde sonore bleue vériablement animée** : boucle dynamic frame-by-frame sous les sous-titres en couleur `#4DA3FF`.


Les 3 fichiers videos finaux a la racine respectent au pixel pres la maquette graphique de l'utilisateur :

- **`final_tiktok_9_16.mp4`** (1.5 MB — TikTok/Shorts 1080x1920, 9:16)
- **`final_youtube_16_9.mp4`** (1.4 MB — YouTube 1920x1080, 16:9)
- **`final_linkedin_4_5.mp4`** (1.2 MB — LinkedIn 1080x1350, 4:5)

#### Structure exacte implementee dans le moteur :
1. **Un seul bloc d'en-tete (Header Card #1B2636)** :
   - Contient le **titre de la video** en grand (52pt / 44pt / 38pt Bold)
   - Ligne de separation fine (#3C506E)
   - Informations d'entreprise alignees en dessous avec icones carrees (Web, Email, Tel, Localisation)
2. **Sous-titres animés (Card #1B2636)** avec effet fade-in 0.2s
3. **Onde sonore bleue animée (#4DA3FF)** positionnée directement sous le sous-titre


- demo_tiktok_9_16.mp4    (1.2 MB) — TikTok/Shorts 1080x1920
- demo_youtube_16_9.mp4   (1.2 MB) — YouTube 1920x1080
- demo_linkedin_4_5.mp4   (0.9 MB) — LinkedIn 1080x1350

### Optimisations export MoviePy

Ajout de : fps=24, preset=ultrafast, threads=4 (temps de rendu reduit x10)

---

## ETAT ACTUEL DU PROJET (2026-09-03)

### Ce qui fonctionne

| Composant | Etat |
|---|---|
| Backend Uvicorn port 8000 | OK |
| Generation script Gemini (20 req/jour) | OK |
| Generation script Groq (fallback) | OK |
| Synthese vocale Edge TTS 7.2.8 | OK |
| Composition video MoviePy + PIL | OK |
| Branding Megasoft dans toutes les videos | OK |
| Export TikTok 9:16 | Teste et valide |
| Export YouTube 16:9 | Teste et valide |
| Export LinkedIn 4:5 | Teste et valide |

### Limitations connues

| Limitation | Detail |
|---|---|
| MinIO non configure | Renvoie 404 — Fallback automatique sur MySQL OK |
| Police Montserrat indisponible | DejaVuSans-Bold utilisee en substitut |
| Gemini rate-limit 20 req/jour | Groq prend le relais automatiquement |

---

## PROCHAINES ETAPES (par priorite)

1. **Integration multi-format native dans video_composer.py**
   Tailles de police actuellement hardcodees pour TikTok.
   Creer un dict de config par format passe dans VideoCompositionParams.

2. **Selecteur de format dans VideoPreview.tsx**
   Boutons : [TikTok/Shorts 9:16] [YouTube 16:9] [LinkedIn 4:5]
   Envoye au backend via le champ plateforme_cible.

3. **Polices Montserrat**
   Deposer Montserrat-Bold.ttf et Montserrat-SemiBold.ttf dans
   /Backend/app/assets/fonts/ (ne pas dependre du telechargement reseau).

4. **Tests end-to-end depuis l'interface web**

---

## COMMANDES UTILES

```bash
# Backend
cd /home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend
./venv/bin/uvicorn app.main:app --reload --port 8000 --host 0.0.0.0

# Frontend
cd /home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Frontend
npm run dev

# Verifier la sante du backend
curl http://localhost:8000/health

# Polices systeme disponibles (substituts Montserrat)
ls /usr/share/fonts/truetype/dejavu/    # DejaVuSans-Bold.ttf
ls /usr/share/fonts/truetype/lato/      # Lato-Bold.ttf
```

---

## ARCHITECTURE MOTEUR VIDEO (video_composer.py)

Layer Stack (du bas vers le haut) :
```
Layer 4: text_layer      <- Sous-titres animes (PIL, fade-in 0.2s)
Layer 3: branding_layer  <- Header Megasoft fixe + logo optionnel
Layer 2: veil_clip       <- Voile semi-transparent (opacite ~47%)
Layer 1: background      <- Fond uni #0D1117 ou degrade ou image
```

Methodes importantes :
| Methode | Role |
|---|---|
| compose() | Point d'entree principal |
| _build_background() | Fond (image ou degrade programmatique) |
| _build_branding_overlay() | Header Megasoft + logo |
| _build_text_layer() | Sous-titres animes synchronises |

---

## SESSION 3 — 2026-09-04

### Problèmes résolus

1. **Frontend bloqué à TTS pendant 5 minutes**
   - **Cause** : Dépendances cycliques dans useEffect de PipelineMonitor + logging insuffisant
   - **Correction** :
     - Suppression des dépendances cycliques dans useEffect (dépend uniquement de rows)
     - Logging _update_status changé de debug à info pour visibilité
     - Ajout de db.refresh(row) pour forcer le rafraîchissement SQLAlchemy
   - **Fichiers modifiés** :
     - Backend/app/services/pipeline_orchestrator.py
     - Frontend/src/components/pipeline/PipelineMonitor.tsx
   - **Documentation** : CORRECTION_SYNCHRONISATION_FRONTEND_BACKEND.md

2. **Échec pipeline avec plateforme YouTube invalide**
   - **Cause** : VALID_PLATFORMS n'incluait pas YouTube alors que GUIDE_GENERATION_ET_FORMATS.md spécifiait YouTube
   - **Correction** :
     - Ajout de "YouTube" à VALID_PLATFORMS dans excel_importer.py
     - Ajout de résolution YouTube (1920×1080) dans video_composer.py
     - Ajout d'instructions spécifiques YouTube dans routing_engine.py
     - Mise à jour des tests pour inclure YouTube
   - **Fichiers modifiés** :
     - Backend/app/services/excel_importer.py
     - Backend/app/services/video_composer.py
     - Backend/app/services/routing_engine.py
     - Backend/tests/test_pipeline_v2_properties.py
     - Backend/tests/test_routing_engine.py
   - **Documentation** : COHÉRENCE_GUIDE_YOUTUBE.md

### Décisions techniques

- **Platform support** : Maintenant complet : TikTok, Facebook, LinkedIn, YouTube
- **Logging** : Niveau info pour _update_status pour traçabilité en production
- **Frontend polling** : Dépendances simplifiées pour éviter les cycles
- **Format YouTube** : 1920×1080 (16:9) selon le guide, avec instructions éducatives spécifiques

### Tests ajoutés

- test_youtube_platform_adds_educational_instructions dans test_routing_engine.py
- VALID_PLATFORMS étendu à ["TikTok", "Facebook", "LinkedIn", "YouTube"]

---

*Derniere mise a jour : 2026-09-04 — Session 3*
*Prochaine IA : lire ce fichier, puis DOCUMENTATION_MODE_B.md, puis RECAPITULATIF_TACHES_ACCOMPLIES.md*
