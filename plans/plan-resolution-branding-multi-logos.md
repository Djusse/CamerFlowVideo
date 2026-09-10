# Plan — Résolution vidéo configurable & Branding multi-logos

## Objectif

Rendre généralistes deux éléments aujourd'hui figés :

1. **Résolution / qualité vidéo** : actuellement lue uniquement via `VIDEO_QUALITY_MODE` dans le `.env`. On veut qu'elle soit réglable par utilisateur depuis la page **Paramètres**, applicable dès la génération suivante.
2. **Branding** : actuellement un seul `logo_url`, une couleur de fond et une couleur de texte forcées par défaut. On veut :
   - plusieurs logos stockés avec choix d'un **logo par défaut** utilisé dans toutes les vidéos ;
   - une **couleur de fond** au choix ;
   - une **couleur de texte** au choix ;
   - impact **immédiat** sur le résultat de génération vidéo.

Contrainte forte : **aucune régression**.

---

## Ajustements validés par le client

1. **Affichage des presets de qualité** : afficher la résolution technique entre parenthèses pour ne pas perdre l'utilisateur, avec un **avertissement** « plus la qualité est élevée, plus la génération prend du temps ».
   - **Qualité par défaut pour TOUS les utilisateurs : `test`.**

2. **Logos par défaut pour TOUS les utilisateurs** (dès la création / première utilisation) :
   - `logo_pour_fond_noir.png`
   - `logo_pour_fond_blanc.png`
   - Source des fichiers : `Frontend/src/assets/`, **copiés** dans
     `Backend/app/assets/branding/` pour rendre le backend autonome (Docker, sans dépendance au frontend).
   - **Logo actif par défaut** : `logo_pour_fond_blanc.png`.

3. **Couleurs par défaut pour TOUS les utilisateurs** :
   - Couleur de fond = **blanc** (`#ffffff`).
   - Couleur du texte = **noir** (`#000000`).

4. **Aucune valeur par défaut du branding ne doit être perdue**, même après un vidage
   de la base de données. Toutes les valeurs par défaut existantes (identité
   institutionnelle, couleurs, police, logos) doivent être **centralisées en une source
   unique** et **restaurées automatiquement** pour tous les utilisateurs (existants et
   nouveaux).

---

## Constat sur le code existant

### Qualité / résolution

- [`VideoComposer.compose()`](Backend/app/services/video_composer.py:879) lit la qualité uniquement via `os.getenv("VIDEO_QUALITY_MODE", "test")`.
- Les presets existent dans [`VideoComposer.QUALITY_MODES`](Backend/app/services/video_composer.py:140) : `test`, `low`, `medium`, `high`.
- Les formats de base par plateforme sont dans [`VideoComposer.PLATFORM_FORMATS`](Backend/app/services/video_composer.py:171).

**Résolutions techniques résultantes** (à afficher dans l'interface) :

| Preset | Scale | FPS | TikTok 9:16 | LinkedIn / YouTube 16:9 | Facebook 1:1 |
|--------|-------|-----|-------------|--------------------------|--------------|
| test | 25 % | 10 | 270×480 | 480×270 | 270×270 |
| low | 50 % | 15 | 540×960 | 960×540 | 540×540 |
| medium | 75 % | 24 | 810×1440 | 1440×810 | 810×810 |
| high | 100 % | 30 | 1080×1920 | 1920×1080 | 1080×1080 |

- Le modèle [`VideoSettings`](Backend/app/models/video_settings.py:11) et l'endpoint [`video_settings.py`](Backend/app/api/v1/endpoints/video_settings.py:1) existent mais ne sont **pas utilisés** :
  - router **non enregistré** dans [`main.py`](Backend/app/main.py:130) ;
  - modèle **non importé** dans [`init_db()`](Backend/app/core/db.py:49) ;
  - défaut codé en dur à `"medium"` dans [`_get_or_create()`](Backend/app/api/v1/endpoints/video_settings.py:18) → **à passer à `test`**.
- Bug latent : [`VideoSettings.user`](Backend/app/models/video_settings.py:18) utilise `back_populates="video_settings"` alors que [`User`](Backend/app/models/user.py:28) **ne déclare pas** cette relation → erreur de mappage SQLAlchemy dès l'enregistrement du router.

### Branding

- [`CompanyBranding`](Backend/app/models/company_branding.py:31) ne possède qu'un seul champ `logo_url`.
- Les couleurs `background_color` et `text_color` existent déjà et sont **déjà injectées** dans le rendu via [`pipeline_orchestrator.py`](Backend/app/services/pipeline_orchestrator.py:1181) → `branding_data` → [`_build_background()`](Backend/app/services/video_composer.py:260) et [`_build_branding_overlay()`](Backend/app/services/video_composer.py:514).
- Incohérence de défauts à corriger :
  - le modèle déclare `text_color = "#000000"` et `background_color = "#ffffff"` (conforme à la cible) ;
  - mais la migration [`c8d5e6f7a901`](Backend/alembic/versions/c8d5e6f7a901_add_video_colors_to_company_branding.py:12) a posé des `server_default` **inversés** (`text_color="#ffffff"`, `background_color="#000000"`).
  - Il faut normaliser pour garantir blanc/ noir partout.
- Problème d'UX : dans [`BrandingPage.tsx`](Frontend/src/pages/BrandingPage.tsx:283), le sélecteur « Couleur primaire » pilote en réalité `background_color`, et « Couleur secondaire » pilote `text_color`. Libellés trompeurs.
- Injection du branding dans le rendu : [`pipeline_orchestrator.py`](Backend/app/services/pipeline_orchestrator.py:1174), [`workflow_orchestrator.py`](Backend/app/services/workflow_orchestrator.py:223), [`batch.py`](Backend/app/api/v1/endpoints/batch.py:316).

---

## Décisions de conception

### 1. Qualité vidéo par utilisateur (presets existants)

- On **conserve les 4 presets** `test | low | medium | high` et leur sémantique (scale / fps / preset / bitrate).
- **Default global = `test`** pour tout utilisateur (création et valeurs existantes non personnalisées).
- Ajout d'un champ optionnel `quality_mode` à [`VideoCompositionParams`](Backend/app/services/video_composer.py:80).
- Ordre de priorité dans [`compose()`](Backend/app/services/video_composer.py:879) :
  1. `params.quality_mode` (choix utilisateur) ;
  2. `VIDEO_QUALITY_MODE` du `.env` (compatibilité) ;
  3. `"test"` par défaut.

### 2. Multi-logos

- Ajout d'un champ JSON `logos` à `CompanyBranding` : liste de `{ id, url, name, uploaded_at, is_default }`.
- Ajout d'un champ `default_logo_id` désignant le logo utilisé pour les vidéos.
- **Rétro-compatibilité** : `logo_url` reste la source de vérité consommée par le compositeur et les intégrations JSON2Video. Toute opération (upload, sélection du défaut, suppression) **synchronise** `logo_url` avec le logo par défaut.
- **Seed des deux logos par défaut pour tous les utilisateurs**, avec `logo_pour_fond_blanc.png` comme logo actif.
- Migration de données idempotente : si `logos` est vide, initialiser avec les deux logos standards.

### 3. Couleurs

- On conserve `background_color` (fond vidéo) et `text_color` (texte vidéo).
- Défauts garantis : `background_color = "#ffffff"`, `text_color = "#000000"` pour tous les utilisateurs.
- Correction des **libellés** et de l'**aperçu** côté frontend.

### 4. Source unique des valeurs par défaut et restauration

- Les défauts du branding sont aujourd'hui **dupliqués en 3 endroits** et peuvent
  diverger :
  1. [`CompanyBranding`](Backend/app/models/company_branding.py:22) (defaults de colonnes) ;
  2. [`BrandingBase`](Backend/app/schemas/branding.py:24) (defaults Pydantic) ;
  3. `DEFAULT_BRANDING` dans [`branding.py`](Backend/app/api/v1/endpoints/branding.py:21).
- **Centralisation** dans un module unique `Backend/app/core/branding_defaults.py`
  exposant `DEFAULT_BRANDING` (dict complet) et `DEFAULT_LOGO_FILES`.
  Les 3 emplacements ci-dessus l'importent (fini les copies divergentes).
- **Restauration défensive** : un champ `None` (ou vidé) est automatiquement recopié
  depuis la source unique, sans écraser un choix explicite de l'utilisateur.
- Le **seed est réexécuté** :
  - à la création / première lecture du branding d'un utilisateur ;
  - au démarrage pour tous les utilisateurs existants ;
  - après un vidage de la base (`reset_all.sh`), les valeurs par défaut reviennent donc
    automatiquement dès la première ouverture de la page Branding.
- Les **deux logos par défaut** et les **couleurs** font partie de cette restauration :
  aucune valeur par défaut, graphique ou institutionnelle, n'est perdue.

---

## Architecture cible

```mermaid
flowchart TB
    subgraph Frontend
        S[Settings page - Qualite video]
        B[Branding page - Logos et Couleurs]
        API1[api/videoSettings.ts]
        API2[api/branding.ts]
    end
    subgraph Backend
        SEED[Seeding logos et couleurs par defaut]
        VS[video_settings router]
        BR[branding router multi-logos]
        DB[(CompanyBranding et VideoSettings)]
        ORC[pipeline_orchestrator]
        CMP[VideoComposer compose]
    end
    SEED --> DB
    S --> API1 --> VS --> DB
    B --> API2 --> BR --> DB
    DB --> ORC
    ORC -->|quality_mode et branding_data| CMP
    CMP --> OUT[Video MP4]
```

---

## Étapes d'implémentation

### Backend

1. **Corriger le mappage SQLAlchemy**
   - Ajouter sur [`User`](Backend/app/models/user.py:7) : `video_settings = relationship("VideoSettings", back_populates="user", uselist=False, cascade="all, delete-orphan")`.

2. **Qualité vidéo — défaut `test` et endpoint**
   - Enregistrer le router dans [`main.py`](Backend/app/main.py:14) sous `prefix="/video-settings"`.
   - Importer `video_settings` et `company_branding` dans [`init_db()`](Backend/app/core/db.py:49).
   - Remplacer le défaut `"medium"` par `"test"` dans [`_get_or_create()`](Backend/app/api/v1/endpoints/video_settings.py:18) et dans le modèle [`VideoSettings`](Backend/app/models/video_settings.py:16).
   - Migration Alembic : `server_default="test"` + mise à `test` des lignes existantes non personnalisées (aucune UI n'existait, donc toutes les lignes sont des défauts).

3. **Multi-logos — modèle, schéma, défauts**
   - Ajouter à [`CompanyBranding`](Backend/app/models/company_branding.py:31) : `logos = Column(JSON, nullable=True, default=list)` et `default_logo_id = Column(String(36), nullable=True)`.
   - Migration Alembic `add_multi_logos_to_company_branding` (`down_revision = "e3f4a5b6c7d8"`) avec `upgrade`/`downgrade`.
   - Étendre [`schemas/branding.py`](Backend/app/schemas/branding.py:11) : `LogoItem` (`id`, `url`, `name`, `uploaded_at`, `is_default`) + champs `logos`, `default_logo_id`.

4. **Source unique des valeurs par défaut du branding**
   - Créer `Backend/app/core/branding_defaults.py` contenant :
     - `DEFAULT_BRANDING` : dict complet (identité institutionnelle **actuelle** —
       `company_name`, `tagline`, `website`, `email`, `phone`, `secondary_phone`,
       `address` — plus `primary_color`, `secondary_color`, `text_color`, `background_color`,
       `font_family`) ;
     - `DEFAULT_COLORS = {"background_color": "#ffffff", "text_color": "#000000"}` ;
     - `DEFAULT_LOGO_FILES = {"blanc": "logo_pour_fond_blanc.png", "noir": "logo_pour_fond_noir.png"}`.
   - Faire importer cette source unique par les 3 emplacements existants (suppression des
     copies divergentes) :
     - [`CompanyBranding`](Backend/app/models/company_branding.py:22) (defaults de colonnes) ;
     - [`BrandingBase`](Backend/app/schemas/branding.py:24) (defaults Pydantic) ;
     - [`branding.py`](Backend/app/api/v1/endpoints/branding.py:21) (remplacer le `DEFAULT_BRANDING` local).
   - Garantir qu'aucune valeur par défaut n'est jamais perdue : la restauration recopie
     un champ manquant (`None` / chaîne vide) depuis cette source unique, **sans écraser
     un choix explicite** de l'utilisateur.

5. **Seeding / restauration idempotente (tous utilisateurs)**
   - Copier `logo_pour_fond_blanc.png` et `logo_pour_fond_noir.png` depuis
     `Frontend/src/assets/` vers `Backend/app/assets/branding/` (nouveau dossier versionné).
     Le backend devient autonome : fonctionne en Docker, sans dépendre du frontend.
   - Ajouter une constante `BRANDING_ASSETS_DIR` calculée depuis `__file__` (chemin configurable).
   - Créer `Backend/app/services/branding_seed.py` avec une fonction idempotente
     `ensure_default_branding(db, branding)` :
     - **restaure d'abord tous les champs vides** (`None` / `""`) depuis
       `branding_defaults.DEFAULT_BRANDING` (identité institutionnelle + couleurs + police) ;
     - si `logos` est vide → upload des deux PNG vers MinIO sous
       `branding/{user_id}/{logo_id}.{ext}`, création des entrées `logos`,
       `default_logo_id` = id du logo blanc, `logo_url` = URL du logo blanc ;
     - garantit `background_color = "#ffffff"` et `text_color = "#000000"` par défaut ;
     - aucune action si les logos existent déjà (pas de doublon, pas d'écrasement).
   - Appeler ce seed :
     - dans [`_get_or_create()`](Backend/app/api/v1/endpoints/branding.py:56) ;
     - au démarrage dans [`lifespan()`](Backend/app/main.py:24) pour tous les
       utilisateurs existants (boucle sécurisée par `try/except` par utilisateur
       pour ne jamais bloquer le démarrage).
   - Après un vidage de la base (`reset_all.sh`), les valeurs par défaut reviennent
     automatiquement à la première ouverture de la page Branding / au redémarrage.
   - En cas d'échec MinIO : journaliser un avertissement sans bloquer l'application ;
     le seed sera retenté à la prochaine ouverture de la page Branding.
   - Vérifier que `Backend/Dockerfile` inclut bien `app/assets` (dossier sous `app/`).

6. **Multi-logos — endpoints**
   - Étendre [`upload_logo`](Backend/app/api/v1/endpoints/branding.py:114) : chaque upload **ajoute** une entrée (nom = nom de fichier) ; le premier logo devient défaut si aucun défaut n'existe.
   - Nouveau `DELETE /branding/logo/{logo_id}` : retire l'entrée, supprime l'objet MinIO, réassigne un défaut (ou `logo_url = None` si plus rien).
   - Nouveau `PUT /branding/default-logo` (body `{ logo_id }`) : définit le défaut et synchronise `logo_url`.
   - Conserver [`delete_logo`](Backend/app/api/v1/endpoints/branding.py:188) pour compatibilité.
   - Chemin MinIO multi-logos : `branding/{user_id}/{logo_id}.{ext}`.

7. **Qualité dans le compositeur**
   - Ajouter `quality_mode: Optional[str] = None` à [`VideoCompositionParams`](Backend/app/services/video_composer.py:80).
   - Appliquer l'ordre de priorité dans [`compose()`](Backend/app/services/video_composer.py:879) et journaliser la source de la qualité (`user` / `env` / `default`).

8. **Injection dans l'orchestrateur**
   - Dans [`_run_video_pipeline()`](Backend/app/services/pipeline_orchestrator.py:1174), charger [`VideoSettings`](Backend/app/models/video_settings.py:11) via `project.user_id` et passer `quality_mode` dans [`VideoCompositionParams`](Backend/app/services/pipeline_orchestrator.py:1197), sous `try/except` non bloquant.

### Frontend

9. **API qualité vidéo**
   - Créer [`Frontend/src/api/videoSettings.ts`](Frontend/src/api/videoSettings.ts) : `getVideoSettings()` → `GET /video-settings/`, `updateVideoSettings({ quality })` → `PUT /video-settings/`.

10. **API branding multi-logos**
   - Étendre [`Frontend/src/api/branding.ts`](Frontend/src/api/branding.ts:32) : types `LogoItem`, champs `logos`/`default_logo_id`, fonctions `setDefaultLogo(logoId)`, `deleteLogoById(logoId)`.

11. **Page Paramètres — Qualité vidéo**
    - Dans [`Settings.tsx`](Frontend/src/pages/Settings.tsx:36), ajouter une carte « Qualité vidéo » :
      - sélecteur des 4 presets avec résolution technique entre parenthèses :
        - `test (270×480 portrait · 480×270 paysage · 270×270 carré · 10 fps)`
        - `low (540×960 · 960×540 · 540×540 · 15 fps)`
        - `medium (810×1440 · 1440×810 · 810×810 · 24 fps)`
        - `high (1080×1920 · 1920×1080 · 1080×1080 · 30 fps)`
      - **avertissement visible** : plus la qualité est élevée, plus la génération prend du temps ;
      - bouton d'application immédiate + message de confirmation ;
      - chargement via `getVideoSettings()` à l'ouverture ; défaut affiché `test`.

12. **Page Branding — Galerie de logos**
    - Dans [`BrandingPage.tsx`](Frontend/src/pages/BrandingPage.tsx:163), remplacer la zone mono-logo par une **grille de logos** :
      - présence initiale des deux logos par défaut (`logo_pour_fond_blanc` marqué actif) ;
      - badge « Logo par défaut » sur l'actif ;
      - boutons « Utiliser par défaut » et « Supprimer » par logo ;
      - upload multi-fichiers.

13. **Page Branding — Couleurs**
    - Corriger les libellés de [`BrandingPage.tsx`](Frontend/src/pages/BrandingPage.tsx:283) : « Couleur de fond vidéo » (`#ffffff` par défaut) et « Couleur du texte vidéo » (`#000000` par défaut).
    - Aperçu live fidèle (fond + texte + logo actif).

### Qualité et documentation

14. **Tests de non-régression**
    - Vérifier que [`tests/test_video_composer.py`](Backend/tests/test_video_composer.py:1) reste vert.
    - Ajouter des tests : priorité `quality_mode` > `.env` > `test` ; défaut `test` ; seed des deux logos ; synchronisation `default_logo_id` → `logo_url`.

15. **Documentation**
    - Mettre à jour [`CONFIGURATION_QUALITE_VIDEO.md`](CONFIGURATION_QUALITE_VIDEO.md:1) : le `.env` devient une valeur par défaut, la qualité se règle par utilisateur via l'interface.

---

## Points de vigilance (non-régression)

- Ne pas supprimer `logo_url` : consommé par [`workflow_orchestrator.py`](Backend/app/services/workflow_orchestrator.py:231), [`batch.py`](Backend/app/api/v1/endpoints/batch.py:326) et [`pipeline_orchestrator.py`](Backend/app/services/pipeline_orchestrator.py:1178).
- Conserver la route `DELETE /branding/logo` existante en plus de la nouvelle par id.
- Relation `User.video_settings` en `uselist=False` (1‑1), sinon erreur de mappage.
- `logos` doit tolérer `None` (données historiques) : normaliser en `list` à la lecture.
- Seed **idempotent** : ne jamais dupliquer un logo déjà présent.
- La normalisation des couleurs ne doit pas écraser un choix explicite de l'utilisateur (aucun choix explicite possible aujourd'hui, donc normalisation sûre, mais à écrire défensivement).
- **Source unique** `branding_defaults.py` : ne pas réintroduire de copies locales des défauts (modèle, schéma, endpoint) qui pourraient diverger.
- **Aucune valeur par défaut perdue** : les défauts d'identité institutionnelle (nom, slogan, site, email, téléphones, adresse), couleurs, police et logos sont restaurés automatiquement, y compris après un vidage complet de la base via [`reset_all.sh`](reset_all.sh:1).
- Le seed au démarrage (`lifespan`) doit **échouer silencieusement par utilisateur** et ne jamais empêcher le lancement de l'application si MinIO ou la base est indisponible.
