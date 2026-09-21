"""
Tests unitaires pour PromptTemplateService (Pipeline V2).

Utilise une base SQLite en mémoire pour l'isolation complète — aucune
dépendance MySQL requise.

Requirements testés : 3.4, 3.5
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.prompt_template import PromptTemplate
from app.services.prompt_template_service import PromptTemplateService


# ---------------------------------------------------------------------------
# Fixture — session SQLite en mémoire
# ---------------------------------------------------------------------------


@pytest.fixture
def db():
    """Session SQLAlchemy sur une base SQLite in-memory, créée/détruite par test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def service():
    """Instance du service à tester."""
    return PromptTemplateService()


@pytest.fixture
def seeded_db(db, service):
    """Base pré-remplie avec les 15 templates par défaut via seed_defaults."""
    service.seed_defaults(db)
    return db


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_template(db: object, body: str = "original body") -> PromptTemplate:
    """Insère et retourne un PromptTemplate minimal dans la session donnée."""
    template = PromptTemplate(
        name="Test Template",
        category="doc1",
        content_type="logiciel",
        platform="TikTok",
        publication_type="all",
        body=body,
        default_body=body,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


# ---------------------------------------------------------------------------
# Test 1 — reset restaure body == default_body
# ---------------------------------------------------------------------------


def test_reset_restores_default_body(db, service):
    """
    Après une modification du body, reset() doit restaurer body à default_body.

    Validates: Requirements 3.4
    """
    template = _make_template(db, body="texte original")

    # Modifier le body
    service.update(db, template.id, "texte modifié par l'admin")
    updated = service.get_by_id(db, template.id)
    assert updated.body == "texte modifié par l'admin"
    assert updated.default_body == "texte original"  # default_body inchangé

    # Reset
    reset_result = service.reset(db, template.id)

    assert reset_result.body == "texte original", (
        "Après reset(), body doit être égal à default_body"
    )
    assert reset_result.body == reset_result.default_body, (
        "body et default_body doivent être identiques après reset()"
    )


# ---------------------------------------------------------------------------
# Test 2 — update persiste le nouveau body en BDD
# ---------------------------------------------------------------------------


def test_update_persists_new_body(db, service):
    """
    update() doit persister le nouveau body et le rendre visible via get_by_id().

    Validates: Requirements 3.5
    """
    template = _make_template(db, body="corps initial")
    new_body = "nouveau corps personnalisé par l'utilisateur"

    updated = service.update(db, template.id, new_body)

    # Vérification sur l'objet retourné
    assert updated.body == new_body

    # Vérification via une nouvelle requête en base
    from_db = service.get_by_id(db, template.id)
    assert from_db is not None
    assert from_db.body == new_body, (
        "Le body mis à jour doit être persisté et visible via get_by_id()"
    )
    # default_body ne doit pas être altéré
    assert from_db.default_body == "corps initial", (
        "update() ne doit pas modifier default_body"
    )


# ---------------------------------------------------------------------------
# Test 3 — find_for_row retourne le template le plus spécifique
# ---------------------------------------------------------------------------


def test_find_for_row_prefers_specific_platform_over_all(db, service):
    """
    find_for_row() doit retourner le template dont platform=TikTok
    plutôt que celui avec platform=all, quand les deux existent.

    Validates: Requirements 3.4
    """
    # Template générique (platform=all)
    generic = PromptTemplate(
        name="Doc1 Générique",
        category="doc1",
        content_type="logiciel",
        platform="all",
        publication_type="all",
        body="template générique",
        default_body="template générique",
    )
    # Template spécifique TikTok
    specific = PromptTemplate(
        name="Doc1 TikTok",
        category="doc1",
        content_type="logiciel",
        platform="TikTok",
        publication_type="all",
        body="template TikTok spécifique",
        default_body="template TikTok spécifique",
    )
    db.add_all([generic, specific])
    db.commit()

    result = service.find_for_row(
        db,
        type_contenu="logiciel",
        plateforme="TikTok",
        publication_type="video",
    )

    assert result is not None, "find_for_row() ne doit pas retourner None"
    assert result.platform == "TikTok", (
        "Le template platform=TikTok doit être préféré à platform=all"
    )
    assert result.body == "template TikTok spécifique"


def test_find_for_row_falls_back_to_all_when_no_specific(db, service):
    """
    find_for_row() doit retourner le template platform=all si aucun template
    spécifique n'existe pour la plateforme demandée.

    Validates: Requirements 3.4
    """
    generic = PromptTemplate(
        name="Doc1 Générique",
        category="doc1",
        content_type="logiciel",
        platform="all",
        publication_type="all",
        body="template générique",
        default_body="template générique",
    )
    db.add(generic)
    db.commit()

    result = service.find_for_row(
        db,
        type_contenu="logiciel",
        plateforme="Facebook",
        publication_type="video",
    )

    assert result is not None
    assert result.platform == "all"


def test_find_for_row_prefers_specific_publication_type(db, service):
    """
    find_for_row() doit retourner le template publication_type=video
    plutôt que publication_type=all quand les deux existent.

    Validates: Requirements 2.4 (Phase 2)
    """
    generic = PromptTemplate(
        name="Doc1 Video générique",
        category="doc1",
        content_type="logiciel",
        platform="TikTok",
        publication_type="all",
        body="template all",
        default_body="template all",
    )
    specific = PromptTemplate(
        name="Doc1 Video TikTok",
        category="doc1",
        content_type="logiciel",
        platform="TikTok",
        publication_type="video",
        body="template video spécifique",
        default_body="template video spécifique",
    )
    db.add_all([generic, specific])
    db.commit()

    result = service.find_for_row(
        db,
        type_contenu="logiciel",
        plateforme="TikTok",
        publication_type="video",
    )

    assert result is not None
    assert result.publication_type == "video"
    assert result.body == "template video spécifique"


def test_find_for_row_prefers_message_linkedin_template(db, service):
    """find_for_row() sélectionne le template message_linkedin quand demandé."""
    video_tpl = PromptTemplate(
        name="Doc1 LinkedIn Video",
        category="doc1",
        content_type="logiciel",
        platform="LinkedIn",
        publication_type="video",
        body="video",
        default_body="video",
    )
    message_tpl = PromptTemplate(
        name="Doc1 LinkedIn Message",
        category="doc1",
        content_type="logiciel",
        platform="LinkedIn",
        publication_type="message_linkedin",
        body="message linkedin",
        default_body="message linkedin",
    )
    db.add_all([video_tpl, message_tpl])
    db.commit()

    result = service.find_for_row(
        db,
        type_contenu="logiciel",
        plateforme="LinkedIn",
        publication_type="message_linkedin",
    )

    assert result is not None
    assert result.publication_type == "message_linkedin"
    assert result.body == "message linkedin"


# ---------------------------------------------------------------------------
# Test 4 — seed_defaults n'insère pas de doublons si appelé deux fois
# ---------------------------------------------------------------------------


def test_seed_defaults_is_idempotent(db, service):
    """
    seed_defaults() appelé deux fois ne doit pas doubler les enregistrements.

    Validates: Requirements 3.5
    """
    service.seed_defaults(db)
    count_after_first = db.query(PromptTemplate).count()
    assert count_after_first == 15, (
        f"Le premier seed doit insérer 15 templates, got {count_after_first}"
    )

    service.seed_defaults(db)
    count_after_second = db.query(PromptTemplate).count()
    assert count_after_second == 15, (
        f"Le second seed ne doit pas créer de doublons : "
        f"attendu 15, obtenu {count_after_second}"
    )


def test_migrate_seeds_preserves_user_modified_body(db, service):
    """migrate_seeds() met à jour default_body sans écraser un body modifié par l'admin."""
    service.seed_defaults(db)
    template = (
        db.query(PromptTemplate)
        .filter(PromptTemplate.category == "doc1", PromptTemplate.platform == "TikTok")
        .first()
    )
    assert template is not None

    custom_body = "corps personnalisé par l'administrateur"
    service.update(db, template.id, custom_body)

    service.migrate_seeds(db)
    refreshed = service.get_by_id(db, template.id)

    assert refreshed.body == custom_body, (
        "Le body modifié par l'utilisateur ne doit pas être écrasé par migrate_seeds"
    )
    assert refreshed.default_body != custom_body, (
        "default_body doit être mis à jour vers le nouveau seed"
    )
    assert "\"scenes\"" in refreshed.default_body, (
        "default_body doit contenir le nouveau format JSON de scènes"
    )


def test_migrate_seeds_updates_unmodified_body(db, service):
    """migrate_seeds() met à jour body si identique à l'ancien default_body."""
    service.seed_defaults(db)
    template = (
        db.query(PromptTemplate)
        .filter(PromptTemplate.category == "doc1", PromptTemplate.platform == "TikTok")
        .first()
    )
    old_default = template.default_body

    service.migrate_seeds(db)
    refreshed = service.get_by_id(db, template.id)

    assert "\"scenes\"" in refreshed.body
    assert refreshed.body == refreshed.default_body


def test_migrate_seeds_inserts_message_linkedin_templates(db, service):
    """migrate_seeds() insère les templates message_linkedin manquants."""
    # Simule une base Phase 2 avec 9 anciens templates (publication_type=all)
    old_entries = [
        ("doc1", "logiciel", "TikTok"),
        ("doc1", "logiciel", "Facebook"),
        ("doc1", "logiciel", "LinkedIn"),
        ("doc2", "formation", "TikTok"),
        ("doc2", "formation", "Facebook"),
        ("doc2", "formation", "LinkedIn"),
        ("doc3", "all", "TikTok"),
        ("doc3", "all", "Facebook"),
        ("doc3", "all", "LinkedIn"),
    ]
    for cat, ct, plat in old_entries:
        db.add(
            PromptTemplate(
                name=f"Old {cat} {plat}",
                category=cat,
                content_type=ct,
                platform=plat,
                publication_type="all",
                body="ancien corps",
                default_body="ancien corps",
            )
        )
    db.commit()
    assert db.query(PromptTemplate).count() == 9

    service.migrate_seeds(db)
    count = db.query(PromptTemplate).count()
    assert count == 15, f"Attendu 15 templates après migration, got {count}"

    msg_count = (
        db.query(PromptTemplate)
        .filter(PromptTemplate.publication_type == "message_linkedin")
        .count()
    )
    assert msg_count == 3


# ---------------------------------------------------------------------------
# Tests YouTube — présence et contrat de sortie (scènes + légende)
# ---------------------------------------------------------------------------

# Mapping catégorie → content_type du seed YouTube correspondant
_YOUTUBE_SEEDS = {
    "doc1": "logiciel",
    "doc2": "formation",
    "doc3": "all",
}

# Nom lisible attendu pour chaque catégorie de seed YouTube
_YOUTUBE_SEED_NAMES = {
    "doc1": "Logiciel × YouTube (vidéo)",
    "doc2": "Formation × YouTube (vidéo)",
    "doc3": "Branding & Éducatif × YouTube (vidéo)",
}

# type_contenu réellement présent dans une ligne Excel, par catégorie
# (doc3 est routé via ses 4 types métier, pas via "all").
_YOUTUBE_ROW_CONTENT_TYPES = {
    "doc1": "logiciel",
    "doc2": "formation",
    "doc3": "branding_projet",
}


def _get_youtube_template(db, category):
    """Retourne le template seed YouTube de la catégorie donnée."""
    return (
        db.query(PromptTemplate)
        .filter(
            PromptTemplate.category == category,
            PromptTemplate.platform == "YouTube",
            PromptTemplate.publication_type == "video",
        )
        .first()
    )


@pytest.mark.parametrize("category,content_type", list(_YOUTUBE_SEEDS.items()))
def test_seed_defaults_inserts_youtube_templates(
    seeded_db, category, content_type
):
    """
    seed_defaults() doit créer un template YouTube (vidéo) par catégorie,
    avec la plateforme et le content_type attendus.
    """
    template = _get_youtube_template(seeded_db, category)

    assert template is not None, (
        f"Aucun template YouTube seedé pour la catégorie {category!r}"
    )
    assert template.platform == "YouTube"
    assert template.publication_type == "video"
    assert template.content_type == content_type
    assert template.name == _YOUTUBE_SEED_NAMES[category]


@pytest.mark.parametrize("category", list(_YOUTUBE_SEEDS.keys()))
def test_youtube_body_contains_scenes_and_legende_contract(
    seeded_db, category
):
    """
    Chaque corps YouTube doit inclure le contrat de sortie :
    un tableau ``scenes`` (réponse en scènes) ET un champ ``legende``.
    """
    template = _get_youtube_template(seeded_db, category)
    assert template is not None
    body = template.body

    # Contrat JSON : réponse en scènes
    assert '"scenes"' in body, (
        f"Le prompt YouTube {category} doit exiger un tableau 'scenes'"
    )
    # Contrat JSON : légende
    assert '"legende"' in body, (
        f"Le prompt YouTube {category} doit exiger un champ 'legende'"
    )


@pytest.mark.parametrize("category", list(_YOUTUBE_SEEDS.keys()))
def test_youtube_body_declares_scene_by_scene_and_legende(
    seeded_db, category
):
    """
    Le corps doit explicitement demander une génération SCÈNE PAR SCÈNE
    et une LÉGENDE (et non une simple description).
    """
    template = _get_youtube_template(seeded_db, category)
    assert template is not None
    body = template.body

    assert "SCÈNE PAR SCÈNE" in body, (
        f"Le prompt YouTube {category} doit demander un script SCÈNE PAR SCÈNE"
    )
    assert "LÉGENDE YouTube" in body, (
        f"Le prompt YouTube {category} doit définir une LÉGENDE YouTube"
    )


@pytest.mark.parametrize("category", list(_YOUTUBE_SEEDS.keys()))
def test_youtube_body_defines_all_required_scene_keys(
    seeded_db, category
):
    """
    Les trois clés obligatoires de chaque scène (index, title, narration)
    doivent apparaître dans le contrat de sortie du prompt YouTube.
    """
    template = _get_youtube_template(seeded_db, category)
    assert template is not None
    body = template.body

    for key in ('"index"', '"title"', '"narration"'):
        assert key in body, (
            f"Le contrat de scènes du prompt YouTube {category} "
            f"doit définir la clé {key}"
        )


@pytest.mark.parametrize("category", list(_YOUTUBE_SEEDS.keys()))
def test_youtube_body_carries_youtube_specific_instructions(
    seeded_db, category
):
    """
    Chaque prompt YouTube doit porter les instructions propres à la
    plateforme (hook 5 s, rétention, phrases 8-12 mots, max 3 hashtags).
    """
    template = _get_youtube_template(seeded_db, category)
    assert template is not None
    body = template.body

    assert "Instructions complémentaires YouTube" in body
    assert "5 premières secondes" in body
    assert "8-12 mots" in body
    assert "Maximum 3 hashtags" in body


_PLAN_ANNOUNCEMENT_PHRASES = (
    "annonce le plan",
    "plan à l'oral",
    "annoncée à l'oral",
    "annoncée à l’oral",
    "est annoncée à l",
    "chaque étape est annoncée",
    "rappel du plan",
)


def test_no_video_template_asks_to_announce_the_plan(seeded_db):
    """Aucun script vidéo ne doit contenir de scène « plan de la vidéo ».

    Les consignes d'annonce du plan poussaient le modèle à consacrer une scène
    entière au sommaire, ce qui n'est pas du contenu.
    """
    templates = (
        seeded_db.query(PromptTemplate)
        .filter(PromptTemplate.publication_type == "video")
        .all()
    )
    assert templates

    for template in templates:
        lowered = template.body.lower()
        for phrase in _PLAN_ANNOUNCEMENT_PHRASES:
            assert phrase not in lowered, (
                f"{template.name} demande encore d'annoncer le plan ({phrase!r})"
            )
        assert "interdiction absolue d'annoncer le plan" in lowered, (
            f"{template.name} doit interdire explicitement l'annonce du plan"
        )


def test_youtube_seed_is_migrated_when_absent(db, service):
    """
    migrate_seeds() doit insérer les 3 templates YouTube sur une base
    historique qui n'en contient aucun (scénario d'une base existante).
    """
    from app.services.prompt_template_service import _DEFAULT_TEMPLATES

    # Base historique : tous les seeds SAUF les 3 YouTube.
    for entry in _DEFAULT_TEMPLATES:
        if entry["platform"] == "YouTube":
            continue
        db.add(PromptTemplate(**entry))
    db.commit()

    assert db.query(PromptTemplate).count() == 12
    assert (
        db.query(PromptTemplate)
        .filter(PromptTemplate.platform == "YouTube")
        .count()
        == 0
    )

    service.migrate_seeds(db)

    youtube_count = (
        db.query(PromptTemplate)
        .filter(
            PromptTemplate.platform == "YouTube",
            PromptTemplate.publication_type == "video",
        )
        .count()
    )
    assert youtube_count == 3, (
        f"migrate_seeds doit insérer 3 templates YouTube, got {youtube_count}"
    )
    assert db.query(PromptTemplate).count() == 15


@pytest.mark.parametrize("category", list(_YOUTUBE_SEEDS.keys()))
def test_youtube_template_is_selectable_via_find_for_row(
    seeded_db, service, category
):
    """
    find_for_row() doit résoudre les lignes YouTube vers le template seedé
    correspondant (plus de TemplateNotFoundError).
    """
    content_type = _YOUTUBE_ROW_CONTENT_TYPES[category]

    template = service.find_for_row(
        seeded_db,
        type_contenu=content_type,
        plateforme="YouTube",
        publication_type="video",
    )

    assert template is not None, (
        f"find_for_row doit trouver un template YouTube pour {content_type!r}"
    )
    assert template.category == category
    assert template.platform == "YouTube"


def test_seed_matrix_covers_all_fifteen_combinations(seeded_db):
    """
    Contrôle global : 15 seeds = 3 catégories × 4 plateformes (vidéo)
    + 3 catégories × 1 plateforme (message_linkedin).
    """
    templates = seeded_db.query(PromptTemplate).all()
    assert len(templates) == 15

    video_combos = {
        (t.category, t.platform)
        for t in templates
        if t.publication_type == "video"
    }
    expected_video = {
        (cat, plat)
        for cat in ("doc1", "doc2", "doc3")
        for plat in ("TikTok", "Facebook", "LinkedIn", "YouTube")
    }
    assert video_combos == expected_video, (
        f"Combinaisons vidéo manquantes : {expected_video - video_combos}"
    )

    msg_combos = {
        (t.category, t.platform)
        for t in templates
        if t.publication_type == "message_linkedin"
    }
    assert msg_combos == {
        (cat, "LinkedIn") for cat in ("doc1", "doc2", "doc3")
    }


@pytest.mark.parametrize("category", ["doc1", "doc2", "doc3"])
def test_linkedin_video_template_is_selectable_via_find_for_row(
    seeded_db, service, category
):
    """
    Une ligne LinkedIn de type vidéo doit résoudre le template vidéo LinkedIn,
    et non le template de message LinkedIn de la même catégorie.
    """
    content_type = _YOUTUBE_ROW_CONTENT_TYPES[category]

    template = service.find_for_row(
        seeded_db,
        type_contenu=content_type,
        plateforme="LinkedIn",
        publication_type="video",
    )

    assert template is not None, (
        f"find_for_row doit trouver un template LinkedIn vidéo pour {content_type!r}"
    )
    assert template.category == category
    assert template.platform == "LinkedIn"
    assert template.publication_type == "video"
    assert "vidéo LinkedIn" in template.body
