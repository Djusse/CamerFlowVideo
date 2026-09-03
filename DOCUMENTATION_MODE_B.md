# Documentation Technique : Fonctionnement du Mode B (Pipeline V2)

Le **Mode B** (ou **Pipeline V2**) est l'architecture 100 % gratuite de CamerFlowVideo conçue pour générer automatiquement des vidéos courtes dynamiques (voix-off, texte défilant et sous-titres synchronisés) sans recourir à des services tiers payants (tels que Sora ou JSON2Video).

---

## 🏗️ Architecture Globale du Mode B

```
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 1. SÉLECTION DU DOMAINE & INGESTION                                     │
 │    - Choix de la catégorie (Logiciel, Formation, Service, Produit)      │
 │    - Dépot des sources (PDF, DOCX, XLSX, URL ou Idée brute)             │
 └─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 2. EXTRACTION IA DES TERMES CLÉS (SourceAnalyzer)                       │
 │    - Analyse du texte source par Gemini 3.6 Flash / Groq Qwen 3.6 27B     │
 │    - Extraction ciblée des termes obligatoires (🔴) et optionnels (🟡)  │
 └─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 3. VALIDATION UTILISATEUR (TermsValidationModal)                         │
 │    - L'utilisateur révise, ajuste ou complète les termes clés           │
 │    - Sauvegarde en BDD dans `generation_params.extracted_terms`         │
 └─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 4. SÉLECTION DU TEMPLATE & GÉNÉRATION DU SCRIPT                         │
 │    - Sélection du template prompt [Catégorie x Plateforme x Format]     │
 │    - Injection des termes validés dans le prompt LLM                    │
 │    - Génération des séquences (titres + narrations voix-off)            │
 └─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 5. RENDU MULTIMÉDIA (Pipeline de Production 100% Gratuit)               │
 │    a. Synthèse Vocale (Edge TTS)   -> Fichier audio MP3                 │
 │    b. Sous-titres (SRT Generator) -> Alignement temps/texte .srt       │
 │    c. Montage Vidéo (MoviePy)      -> Assemblage MP4 (fond + texte + audio)│
 └─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │ 6. LIVRAISON & PUBLICATION                                              │
 │    - Prévisualisation vidéo dans le lecteur HTML5                       │
 │    - Téléchargement du MP4 & programmation sur les réseaux              │
 └─────────────────────────────────────────────────────────────────────────┘
```

---

## ⚙️ Les 6 Étapes Détaillées du Mode B

### Étape 1 : Ingestion & Sauvegarde Résiliente
- Les documents téléversés par l'utilisateur (PDF, DOCX, Excel, URL ou texte direct) sont enregistrés :
  1. En priorité sur le stockage objet **MinIO**.
  2. En fallback systématique sur le disque local dans `uploads/projects/{project_id}/sources/`.
- L'extracteur de texte (`ContentExtractor`) extrait le texte brut de tous les formats sans perte.

### Étape 2 : Extraction Ciblée par l'IA (`SourceAnalyzer`)
L'IA interroge Gemini Studio (`gemini-3.6-flash`) ou Groq (`qwen/qwen3.6-27b`) avec un masque de données strict selon la catégorie choisie par l'utilisateur :

| Catégorie | Termes Obligatoires (🔴) | Termes Optionnels (🟡) |
|---|---|---|
| **💻 Logiciel (SaaS)** | Nom du produit, Problème, Solution, Bénéfice, CTA | Preuve, Témoignage, Différenciant, Ton, Hashtags |
| **🎓 Formation** | Nom formation, Public Cible, Promesse, CTA | Durée, Prérequis, Bonus, Ton, Hashtags |
| **💼 Service B2B** | Nom service, Expertise, Résultat client, CTA | Méthodologie, Garantie, Ton, Hashtags |
| **📦 Produit Physique** | Nom produit, Problème résolu, Caractéristique, CTA | Offre spéciale, Garantie, Ton, Hashtags |

### Étape 3 : Validation Utilisateur (`TermsValidationModal`)
- Une interface interactive modale présente les termes extraits.
- L'utilisateur garde le contrôle total : il peut corriger une valeur, modifier le ton ou ajouter un CTA spécifique avant de déclencher la production.
- Les choix sont sauvegardés en BDD (`GenerationParams.extracted_terms`).

### Étape 4 : Génération du Script Narratif
- Le backend sélectionne le template de prompt adapté.
- Les termes validés sont injectés sous forme de consignes strictes.
- Le script est découpé en $N$ séquences autonomes (ex: 8 scènes pour 30s), contenant chacune un **titre de séquence** et la **narration voix-off**.

### Étape 5 : Moteur de Rendu Vidéo (Stack 100% Gratuite)
1. **Edge TTS** (`TTSService`) : Convertit la narration texte en audio HD MP3 avec voix naturelles en français.
2. **SRT Generator** (`SRTGenerator`) : Découpe la narration pour générer le fichier de sous-titres `.srt` synchronisé au dixième de seconde près.
3. **MoviePy** (`VideoComposer`) :
   - Génère un fond esthétique (dégradé fluide ou vidéo de fond).
   - Superpose le texte défilant élégant et les sous-titres.
   - Mixe la piste audio voix-off.
   - Exporte le fichier `.mp4` final.

### Étape 6 : Traitement Immédiat vs Planifié
- Si la date de publication est réglée sur **aujourd'hui**, le traitement démarre **immédiatement**. La vidéo est générée en **20 à 45 secondes**.
- Si la date est dans le futur, le job est mis en statut `SCHEDULED` (Planifié) et sera exécuté automatiquement à la date indiquée par le planificateur de tâches.

---

## 🛠️ Composants Clés dans le Codebase

| Composant | Fichier Source | Rôle |
|---|---|---|
| Service Analyse IA | [source_analyzer.py](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend/app/services/source_analyzer.py) | Extraction sémantique des 6 termes clés par domaine |
| Connecteur Gemini | [gemini_connector.py](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend/app/connectors/ai/gemini_connector.py) | Appels API Google Gemini Flash |
| Connecteur Groq | [groq_connector.py](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend/app/connectors/ai/groq_connector.py) | Appels API Groq LLaMA / Qwen |
| Modale Validation | [TermsValidationModal.tsx](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Frontend/src/components/project/TermsValidationModal.tsx) | Interface utilisateur d'édition des termes |
| Workspace Projet | [ProjectWorkspace.tsx](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Frontend/src/pages/ProjectWorkspace.tsx) | Workflow 4 étapes (Ingestion → Script → Vidéo → Publication) |
| Rendu Vidéo | [VideoPreview.tsx](file:///home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Frontend/src/components/project/VideoPreview/VideoPreview.tsx) | Formulaire de lancement du rendu & monitoring |
