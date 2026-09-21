"""
Service de gestion des templates de prompts (Pipeline V2).

Ce module gère le cycle de vie complet des PromptTemplate :
- Consultation (liste, détail)
- Modification du body (éditable par l'admin)
- Réinitialisation vers le contenu par défaut
- Routage vers le bon template pour une ligne Excel
- Seeding / migration des 15 templates par défaut au démarrage
  (12 vidéo + 3 message LinkedIn)
"""

import logging
import re
from typing import List, Optional, Tuple

from sqlalchemy import case
from sqlalchemy.orm import Session

from app.models.prompt_template import PromptTemplate

logger = logging.getLogger(__name__)

_VARIABLE_TOKEN_REGEX = re.compile(r"\{\{[^{}]+\}\}")


def _extract_variable_tokens(text: str) -> List[str]:
    """Retourne les tokens de variables dans leur ordre exact d'apparition."""
    return _VARIABLE_TOKEN_REGEX.findall(text or "")


def _has_same_variable_tokens(previous: str, next_body: str) -> bool:
    """Vérifie que le texte libre change sans altérer les variables protégées."""
    return _extract_variable_tokens(previous) == _extract_variable_tokens(next_body)

# ---------------------------------------------------------------------------
# Format de sortie commun aux templates vidéo (scènes découpées + légende)
# ---------------------------------------------------------------------------

_VIDEO_OUTPUT_FORMAT = """\
Format de sortie obligatoire — un unique objet JSON, sans texte autour :
{
    "scenes": [
        {
            "index": 1,
            "title": "titre court de la scène",
            "narration": "voix-off narrée uniquement, prête pour le TTS — pas de didascalies"
        }
    ],
    "legende": "légende / caption pour {{plateforme}}"
}

Contraintes de découpage :
- Découpe le script en plusieurs scènes successives (au minimum 2, davantage si la durée le permet) : chaque scène couvre une idée et correspond à un temps de narration distinct.
- La somme des narrations couvre l'intégralité du message dans l'ordre : accroche, développement, appel à l'action.
- Chaque scène est un objet complet avec ses trois clés ``index``, ``title`` et ``narration``.
- ``narration`` ne contient aucun marqueur technique (pas de ---SCRIPT---, pas de ---LEGENDE---, pas de didascalies).
- ``legende`` est un texte unique destiné à la publication, distinct des narrations.
- Interdiction absolue d'annoncer le plan, le sommaire ou le déroulé de la vidéo : aucune scène ne doit décrire ce que la vidéo va faire (« voici le plan », « dans cette vidéo nous verrons », « nous commencerons par… »). Chaque scène entre directement dans le contenu.
"""

# ---------------------------------------------------------------------------
# Logiciel (vidéo)
# ---------------------------------------------------------------------------

_DOC1_VIDEO_DATA = """\
Logiciel : {{nom_produit}}
Problème rencontré : {{probleme}}
Solution proposée : {{solution}}
Bénéfice principal : {{benefice}}
Preuve chiffrée (si disponible) : {{preuve}}
Témoignage client (si disponible) : {{temoignage}}
Élément différenciant (si disponible) : {{differentiant}}
Appel à l'action : {{cta}}
Ton souhaité : {{ton}}
Durée cible : {{duree}} secondes
Hashtags : {{hashtags}}
"""

_DOC1_SCRIPT_STRUCTURE = """\
Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat choc).
2. Description du problème (2-3 phrases).
3. Présentation de la solution et du bénéfice (2-3 phrases, inclure la preuve si disponible).
4. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre, service ou fonctionnalité absent des données ci-dessus.
"""

_DOC1_TIKTOK_BODY = f"""\
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok promouvant le logiciel ci-dessous.

{_DOC1_VIDEO_DATA}

{_DOC1_SCRIPT_STRUCTURE}

Instructions complémentaires TikTok :
- L'accroche doit être une question ou un constat choc, formulée en moins de 3 mots, dès la première demi-seconde.
- Rythme : chaque phrase dure maximum 2 secondes.
- Le problème en 1 phrase percutante ; la solution en 1 phrase avec un visuel fort.
- Le CTA intégré à la fin sur 2 secondes, invitant à l'action commerciale et à l'interaction (suivre, commenter).
- Ne dépasse pas {{duree}} secondes.

Légende TikTok : courte (2-3 lignes max), ton décontracté, émojis modérés. CTA incluant une incitation à commenter. Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC1_FACEBOOK_BODY = f"""\
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook promouvant le logiciel ci-dessous.

{_DOC1_VIDEO_DATA}

{_DOC1_SCRIPT_STRUCTURE}

Instructions complémentaires Facebook :
- L'accroche doit capter l'attention dans les 3 premières secondes.
- Structure : problème (5 s) → solution et bénéfice (15 s) → preuve (5 s) → CTA (5 s).
- Le message doit être compréhensible sans le son : les sous-titres portent le sens.
- Ton : clair, direct, un peu plus posé que TikTok.

Légende Facebook : plus développée (5-7 lignes). Inclure une question pour engager les commentaires. Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC1_LINKEDIN_BODY = f"""\
En tant qu'expert en marketing vidéo B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn promouvant le logiciel ci-dessous.

{_DOC1_VIDEO_DATA}

{_DOC1_SCRIPT_STRUCTURE}

Instructions complémentaires LinkedIn vidéo :
- Accroche : question ou affirmation forte, moins agressive que sur TikTok.
- Développement approfondi du problème (contexte métier).
- Insister sur la preuve chiffrée et le témoignage client si disponibles.
- Ton professionnel, crédible, sans jargon inutile.
- CTA orienté conversation.

Légende LinkedIn (règles strictes) :
- Accroche de 140 à 210 caractères maximum, percutante (« voir plus »).
- Structure : accroche → contexte → problème → solution/bénéfice avec preuve → CTA conversationnel.
- Interdictions : aucun lien externe, pas de formules génériques (« Je suis ravi… »), pas d'incitation artificielle (« Commentez OUI »).
- Paragraphes courts, retours à la ligne fréquents, émojis limités (1-2 max), question ouverte en fin de message.
- Hashtags : maximum 3, en fin de message.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC1_YOUTUBE_BODY = f"""\
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube promouvant le logiciel ci-dessous.

{_DOC1_VIDEO_DATA}

{_DOC1_SCRIPT_STRUCTURE}

Instructions complémentaires YouTube :
- Accroche obligatoire dans les 5 premières secondes : question engageante, promesse de valeur claire ou curiosity gap. Le premier palier de rétention se joue avant 30 secondes : entre immédiatement dans le vif du sujet.
- Structure narrative linéaire : Problème → Solution → Bénéfice → Preuve → Appel à l'action. Enchaîne les étapes sans jamais les annoncer ni résumer le déroulé de la vidéo.
- Phrases de longueur moyenne (8-12 mots), ton éducatif et informatif, sans jargon inutile.
- Privilégie la démonstration concrète (cas d'usage, avant/après) à la promesse abstraite.
- Appel à l'action final sur les 15-20 dernières secondes : {{cta}}, invitation à s'abonner.
- Ne dépasse pas {{duree}} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : reformule la promesse en intégrant le nom du logiciel ({{nom_produit}}).
- 2e et 3e lignes : problème traité puis bénéfice attendu, en langage naturel.
- Corps de légende : rappel des points clés du script, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC1_MESSAGE_LINKEDIN_BODY = """\
En tant que rédacteur expert en communication B2B sur LinkedIn, génère un message de publication (texte seul, sans vidéo) pour promouvoir {{nom_produit}}.

Utilise strictement les informations suivantes :
- Problème : {{probleme}}
- Solution : {{solution}}
- Bénéfice : {{benefice}}
- Preuve (si disponible) : {{preuve}}
- Témoignage (si disponible) : {{temoignage}}
- Appel à l'action : {{cta}}
- Hashtags : {{hashtags}}
- Longueur souhaitée : {{longueur_message}} (court = 100-200 mots, développé = 200-400 mots)

Règles strictes :
1. Accroche : les 140 à 210 premiers caractères doivent constituer une phrase percutante (question, chiffre, affirmation forte).
2. Structure : Accroche → Contexte (1 paragraphe) → Problème (1 paragraphe) → Solution et bénéfice (1-2 paragraphes) → Appel à l'action conversationnel.
3. Interdictions : aucun lien externe ; pas de formules génériques ; pas d'incitation artificielle.
4. Encouragements : paragraphes courts ; retours à la ligne fréquents ; émojis limités (1-2 max) ; terminer par une question ouverte sincère.
5. Hashtags : maximum 3, en fin de message.

Génère le message LinkedIn maintenant.
"""

# ---------------------------------------------------------------------------
# Formation (vidéo)
# ---------------------------------------------------------------------------

_DOC2_VIDEO_DATA = """\
Formation : {{nom_formation}}
Problème ou frustration : {{probleme}}
Transformation attendue : {{transformation}}
Formateur : {{formateur}}
Bénéfice principal : {{benefice}}
Preuve (si disponible) : {{preuve}}
Témoignage ancien participant (si disponible) : {{temoignage}}
Appel à l'action : {{cta}}
Ton souhaité : {{ton}}
Durée cible : {{duree}} secondes
Hashtags : {{hashtags}}
"""

_DOC2_SCRIPT_STRUCTURE = """\
Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat identifiant une frustration ou un manque).
2. Description du problème : ce que vit la cible aujourd'hui.
3. Présentation de la formation comme chemin vers la transformation (ce que la personne saura faire après).
4. Preuve sociale : témoignage ou résultat obtenu (si disponible).
5. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre absent des données. Ton humain et inspirant.
"""

_DOC2_TIKTOK_BODY = f"""\
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok promouvant la formation ci-dessous.

{_DOC2_VIDEO_DATA}

{_DOC2_SCRIPT_STRUCTURE}

Instructions complémentaires TikTok :
- Accroche émotionnelle ou question identitaire (« Vous stagnez ? ») dès la 1re seconde.
- Problème en 1 phrase très courte ; transformation en 1 phrase avec promesse forte.
- CTA sur 2 secondes, invitant à l'action et à l'interaction (suivre, commenter).
- Ne dépasse pas {{duree}} secondes.

Légende TikTok : courte (2-3 lignes), ton authentique, émojis modérés. Incitation à commenter (« Tu en penses quoi ? »). Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC2_FACEBOOK_BODY = f"""\
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook promouvant la formation ci-dessous.

{_DOC2_VIDEO_DATA}

{_DOC2_SCRIPT_STRUCTURE}

Instructions complémentaires Facebook :
- Accroche dans les 3 premières secondes (frustration ou objectif).
- Structure : problème (5 s) → transformation et bénéfice (15 s) → preuve/témoignage (5 s) → CTA (5 s).
- Message compréhensible sans le son ; sous-titres portent le sens.
- Ton humain, inspirant, crédible.

Légende Facebook : développée (5-7 lignes), question pour engager les commentaires. Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC2_LINKEDIN_BODY = f"""\
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn promouvant la formation ci-dessous.

{_DOC2_VIDEO_DATA}

{_DOC2_SCRIPT_STRUCTURE}

Instructions complémentaires LinkedIn vidéo :
- Accroche : question professionnelle ou affirmation forte sur un enjeu de carrière.
- Contexte métier et conséquences du manque de compétence.
- Insister sur l'expertise du formateur ({{formateur}}) et les résultats des anciens participants.
- Ton professionnel, crédible, orienté carrière.

Légende LinkedIn (règles strictes) :
- Accroche 140-210 caractères sur un problème de carrière ou de compétence.
- Structure : accroche → contexte du besoin → conséquences du manque → transformation et témoignage → CTA conversationnel.
- Interdictions : aucun lien externe ; pas de formules génériques ; pas d'incitation artificielle.
- Paragraphes courts, retours à la ligne, émojis limités, question ouverte professionnelle.
- Hashtags : maximum 3, en fin de message.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC2_YOUTUBE_BODY = f"""\
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube promouvant la formation ci-dessous.

{_DOC2_VIDEO_DATA}

{_DOC2_SCRIPT_STRUCTURE}

Instructions complémentaires YouTube :
- Accroche dans les 5 premières secondes : promesse de compétence concrète (« À la fin de cette vidéo, vous saurez… ») ou frustration identitaire. Le premier palier de rétention se joue avant 30 secondes.
- Structure pédagogique : Problème → Transformation → Chemin (la formation) → Preuve → Appel à l'action. N'annonce jamais le plan : aucune scène ne doit être consacrée au sommaire de la vidéo.
- Phrases de longueur moyenne (8-12 mots), ton humain et inspirant, orienté progression.
- Valorise le formateur ({{formateur}}) et le résultat des anciens participants ({{temoignage}}) pour la crédibilité.
- Appel à l'action final sur les 15-20 dernières secondes : {{cta}}, invitation à s'abonner.
- Ne dépasse pas {{duree}} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : promesse de transformation avec le nom de la formation ({{nom_formation}}).
- 2e et 3e lignes : compétence visée et public concerné, en langage naturel.
- Corps de légende : rappel des points clés de la formation, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC2_MESSAGE_LINKEDIN_BODY = """\
En tant que rédacteur expert en communication professionnelle sur LinkedIn, génère un message de publication (texte seul, sans vidéo) pour promouvoir la formation {{nom_formation}}.

Utilise strictement les informations suivantes :
- Problème ou frustration : {{probleme}}
- Transformation attendue : {{transformation}}
- Formateur : {{formateur}}
- Bénéfice principal : {{benefice}}
- Preuve (si disponible) : {{preuve}}
- Témoignage ancien participant (si disponible) : {{temoignage}}
- Appel à l'action : {{cta}}
- Hashtags : {{hashtags}}
- Longueur souhaitée : {{longueur_message}} (court = 100-200 mots, développé = 200-400 mots)

Règles strictes :
1. Accroche (140-210 caractères) : phrase percutante liée à un enjeu de carrière ou de compétence.
2. Structure : Accroche → Contexte → Problème/conséquences → Solution (formation, transformation, formateur) → Preuve sociale → Question ouverte.
3. Interdictions : aucun lien externe ; pas de formules génériques ; pas d'incitation artificielle.
4. Encouragements : paragraphes courts ; retours à la ligne ; émojis limités (1-2 max).
5. Hashtags : maximum 3, en fin de message.

Génère le message LinkedIn maintenant.
"""

# ---------------------------------------------------------------------------
# Branding / Éducatif (vidéo)
# ---------------------------------------------------------------------------

_DOC3_VIDEO_DATA = """\
Entreprise : {{nom_entreprise}}
Mission : {{mission}}
Valeur ajoutée : {{valeur_ajoutee}}
Dirigeant : {{nom_dirigeant}} ({{fonction_dirigeant}})
Parcours dirigeant : {{parcours_dirigeant}}
Projet marquant : {{projet_marquant}}
Client du projet : {{client_projet}}
Problème client : {{probleme_client}}
Solution apportée : {{solution}}
Résultat obtenu : {{resultat_obtenu}}
Sujet éducatif : {{sujet_educatif}}
Message éducatif : {{message_educatif}}
Appel à l'action : {{cta}}
Ton souhaité : {{ton}}
Durée cible : {{duree}} secondes
Hashtags : {{hashtags}}
Type de contenu : {{type_contenu}}
"""

_DOC3_SCRIPT_STRUCTURE = """\
Adapte le script selon le type de contenu ({{type_contenu}}) :
- branding_entreprise : présentation institutionnelle (mission, expertise, impact).
- branding_equipe : portrait du dirigeant ou des équipes techniques.
- branding_projet : success story (problème client → solution → résultat chiffré).
- educatif : teaser d'expertise (problème méconnu → bonne pratique, promotion discrète).

Structure générale :
1. Accroche percutante (chiffre, question ou fait marquant).
2. Contexte et enjeu.
3. Valeur apportée par Megasoft.
4. Preuve / impact concret si disponible.
5. Appel à l'action : {{cta}}.

Contraintes : ne mentionne aucun détail absent des données. Ton institutionnel mais humain.
"""

_DOC3_TIKTOK_BODY = f"""\
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok de branding Megasoft.

{_DOC3_VIDEO_DATA}

{_DOC3_SCRIPT_STRUCTURE}

Instructions complémentaires TikTok :
- Accroche visuelle ou sonore dès la 1re demi-seconde (chiffre choc, question).
- Transitions rapides, texte animé, rythme soutenu.
- CTA incluant une incitation à interagir (suivre, commenter).
- Ne dépasse pas {{duree}} secondes.

Légende TikTok : courte, ton authentique, émojis modérés. Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC3_FACEBOOK_BODY = f"""\
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook de branding Megasoft.

{_DOC3_VIDEO_DATA}

{_DOC3_SCRIPT_STRUCTURE}

Instructions complémentaires Facebook :
- Accroche dans les 3 premières secondes, avec texte à l'écran.
- Sous-titres indispensables, message compréhensible sans le son.
- Ton plus posé que TikTok, mais dynamique.

Légende Facebook : développée (5-7 lignes), question pour engager. Hashtags : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC3_LINKEDIN_BODY = f"""\
En tant que spécialiste en communication institutionnelle, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn de branding Megasoft.

{_DOC3_VIDEO_DATA}

{_DOC3_SCRIPT_STRUCTURE}

Instructions complémentaires LinkedIn vidéo :
- Ton professionnel, crédible ; accent sur l'expertise et les résultats concrets.
- CTA orienté conversation ou prise de contact.

Légende LinkedIn (règles strictes) :
- Accroche 140-210 caractères.
- Structure : accroche → contexte → valeur ajoutée → preuve/impact → CTA conversationnel.
- Interdictions : pas de liens externes ; pas de formules génériques ; pas de « Commentez OUI ».
- Paragraphes courts, retours à la ligne, émojis limités, question ouverte.
- Hashtags : maximum 3, en fin de message.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC3_YOUTUBE_BODY = f"""\
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube de branding Megasoft.

{_DOC3_VIDEO_DATA}

{_DOC3_SCRIPT_STRUCTURE}

Instructions complémentaires YouTube :
- Accroche dans les 5 premières secondes : chiffre frappant, question ou fait marquant sur l'expertise Megasoft. Le premier palier de rétention se joue avant 30 secondes.
- Structure : Accroche → Contexte et enjeu → Valeur apportée → Preuve/impact → Appel à l'action, enchaînés sans annoncer le déroulé de la vidéo.
- Phrases de longueur moyenne (8-12 mots), ton institutionnel mais humain, orienté transmission de savoir.
- Pour le contenu éducatif ({{type_contenu}} = educatif) : privilégie la bonne pratique concrète et une mention discrète de Megasoft, sans promotion excessive.
- Appel à l'action final sur les 15-20 dernières secondes : {{cta}}, invitation à s'abonner.
- Ne dépasse pas {{duree}} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : angle fort de la vidéo (sujet éducatif ou projet marquant).
- 2e et 3e lignes : enjeu présenté et apport de Megasoft, en langage naturel.
- Corps de légende : rappel des points clés du script, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {{hashtags}}.

{_VIDEO_OUTPUT_FORMAT}"""

_DOC3_MESSAGE_LINKEDIN_BODY = """\
En tant que rédacteur expert en communication institutionnelle sur LinkedIn, génère un message de publication (texte seul, sans vidéo) pour renforcer la notoriété de {{nom_entreprise}}.

Utilise strictement les informations suivantes :
- Mission : {{mission}}
- Valeur ajoutée : {{valeur_ajoutee}}
- Projet marquant (si branding_projet) : {{projet_marquant}}
- Client (si branding_projet) : {{client_projet}}
- Problème initial (si branding_projet) : {{probleme_client}}
- Résultat obtenu (si branding_projet) : {{resultat_obtenu}}
- Sujet éducatif (si educatif) : {{sujet_educatif}}
- Message clé (si educatif) : {{message_educatif}}
- Appel à l'action : {{cta}}
- Hashtags : {{hashtags}}
- Type de contenu : {{type_contenu}}
- Longueur souhaitée : {{longueur_message}} (court = 100-200 mots, développé = 200-400 mots)

Règles strictes :
1. Accroche (140-210 caractères) : chiffre frappant, question ou affirmation forte.
2. Structure selon le type :
   - Projet / Success story : Accroche → Contexte client → Défi → Solution Megasoft → Résultat chiffré → CTA.
   - Éducatif : Accroche → Problème méconnu → Conséquences → Bonne pratique (mention discrète de Megasoft) → CTA.
   - Institutionnel : Accroche → Présentation → Expertises et valeurs → Projets marquants → CTA.
3. Interdictions : aucun lien externe ; pas de formules génériques ; pas d'incitation artificielle ; pour l'éducatif, pas de promotion excessive.
4. Encouragements : paragraphes courts ; retours à la ligne ; émojis limités (1-2 max) ; question ouverte.
5. Hashtags : maximum 3, en fin de message.

Génère le message LinkedIn maintenant.
"""

# ---------------------------------------------------------------------------
# Matrice de seed : 15 templates (12 vidéo + 3 message LinkedIn)
# ---------------------------------------------------------------------------

_DEFAULT_TEMPLATES: List[dict] = [
    # ── Logiciel (vidéo) ──────────────────────────────────
    {
        "name": "Logiciel × TikTok (vidéo)",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "TikTok",
        "publication_type": "video",
        "body": _DOC1_TIKTOK_BODY,
        "default_body": _DOC1_TIKTOK_BODY,
    },
    {
        "name": "Logiciel × YouTube (vidéo)",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "YouTube",
        "publication_type": "video",
        "body": _DOC1_YOUTUBE_BODY,
        "default_body": _DOC1_YOUTUBE_BODY,
    },
    {
        "name": "Logiciel × Facebook (vidéo)",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "Facebook",
        "publication_type": "video",
        "body": _DOC1_FACEBOOK_BODY,
        "default_body": _DOC1_FACEBOOK_BODY,
    },
    {
        "name": "Logiciel × LinkedIn (vidéo)",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "LinkedIn",
        "publication_type": "video",
        "body": _DOC1_LINKEDIN_BODY,
        "default_body": _DOC1_LINKEDIN_BODY,
    },
    {
        "name": "Logiciel × Message LinkedIn",
        "category": "doc1",
        "content_type": "logiciel",
        "platform": "LinkedIn",
        "publication_type": "message_linkedin",
        "body": _DOC1_MESSAGE_LINKEDIN_BODY,
        "default_body": _DOC1_MESSAGE_LINKEDIN_BODY,
    },
    # ── Formation (vidéo) ─────────────────────────────────
    {
        "name": "Formation × TikTok (vidéo)",
        "category": "doc2",
        "content_type": "formation",
        "platform": "TikTok",
        "publication_type": "video",
        "body": _DOC2_TIKTOK_BODY,
        "default_body": _DOC2_TIKTOK_BODY,
    },
    {
        "name": "Formation × YouTube (vidéo)",
        "category": "doc2",
        "content_type": "formation",
        "platform": "YouTube",
        "publication_type": "video",
        "body": _DOC2_YOUTUBE_BODY,
        "default_body": _DOC2_YOUTUBE_BODY,
    },
    {
        "name": "Formation × Facebook (vidéo)",
        "category": "doc2",
        "content_type": "formation",
        "platform": "Facebook",
        "publication_type": "video",
        "body": _DOC2_FACEBOOK_BODY,
        "default_body": _DOC2_FACEBOOK_BODY,
    },
    {
        "name": "Formation × LinkedIn (vidéo)",
        "category": "doc2",
        "content_type": "formation",
        "platform": "LinkedIn",
        "publication_type": "video",
        "body": _DOC2_LINKEDIN_BODY,
        "default_body": _DOC2_LINKEDIN_BODY,
    },
    {
        "name": "Formation × Message LinkedIn",
        "category": "doc2",
        "content_type": "formation",
        "platform": "LinkedIn",
        "publication_type": "message_linkedin",
        "body": _DOC2_MESSAGE_LINKEDIN_BODY,
        "default_body": _DOC2_MESSAGE_LINKEDIN_BODY,
    },
    # ── Branding / Éducatif ─────────────────────────────
    {
        "name": "Branding & Éducatif × TikTok (vidéo)",
        "category": "doc3",
        "content_type": "all",
        "platform": "TikTok",
        "publication_type": "video",
        "body": _DOC3_TIKTOK_BODY,
        "default_body": _DOC3_TIKTOK_BODY,
    },
    {
        "name": "Branding & Éducatif × YouTube (vidéo)",
        "category": "doc3",
        "content_type": "all",
        "platform": "YouTube",
        "publication_type": "video",
        "body": _DOC3_YOUTUBE_BODY,
        "default_body": _DOC3_YOUTUBE_BODY,
    },
    {
        "name": "Branding & Éducatif × Facebook (vidéo)",
        "category": "doc3",
        "content_type": "all",
        "platform": "Facebook",
        "publication_type": "video",
        "body": _DOC3_FACEBOOK_BODY,
        "default_body": _DOC3_FACEBOOK_BODY,
    },
    {
        "name": "Branding & Éducatif × LinkedIn (vidéo)",
        "category": "doc3",
        "content_type": "all",
        "platform": "LinkedIn",
        "publication_type": "video",
        "body": _DOC3_LINKEDIN_BODY,
        "default_body": _DOC3_LINKEDIN_BODY,
    },
    {
        "name": "Branding & Éducatif × Message LinkedIn",
        "category": "doc3",
        "content_type": "all",
        "platform": "LinkedIn",
        "publication_type": "message_linkedin",
        "body": _DOC3_MESSAGE_LINKEDIN_BODY,
        "default_body": _DOC3_MESSAGE_LINKEDIN_BODY,
    },
]

# Ensembles de type_contenu mappés vers chaque catégorie de document
_DOC3_CONTENT_TYPES = frozenset(
    {"branding_entreprise", "branding_projet", "branding_equipe", "educatif"}
)


def _category_for_content_type(type_contenu: str) -> Optional[str]:
    """Retourne la catégorie (doc1/doc2/doc3) correspondant au type_contenu."""
    if type_contenu == "logiciel":
        return "doc1"
    if type_contenu == "formation":
        return "doc2"
    if type_contenu in _DOC3_CONTENT_TYPES:
        return "doc3"
    return None


def _template_lookup_key(entry: dict) -> Tuple[str, str, str, str]:
    """Clé unique pour identifier un template seed."""
    return (
        entry["category"],
        entry["content_type"],
        entry["platform"],
        entry["publication_type"],
    )


def _find_existing_template(
    db: Session, entry: dict
) -> Optional[PromptTemplate]:
    """
    Recherche un template existant correspondant à une entrée seed.

    Gère la rétrocompatibilité avec les anciens seeds (publication_type=all).
    """
    category, content_type, platform, publication_type = _template_lookup_key(entry)

    candidates = (
        db.query(PromptTemplate)
        .filter(
            PromptTemplate.category == category,
            PromptTemplate.content_type == content_type,
            PromptTemplate.platform == platform,
        )
        .all()
    )

    for tpl in candidates:
        if tpl.publication_type == publication_type:
            return tpl

    # Rétrocompatibilité : anciens templates vidéo avec publication_type=all
    if publication_type == "video":
        for tpl in candidates:
            if tpl.publication_type == "all":
                return tpl

    return None


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class PromptTemplateService:
    """
    Service CRUD + logique métier pour les PromptTemplate du Pipeline V2.

    Toutes les méthodes reçoivent la session SQLAlchemy en premier argument
    afin de rester compatibles avec l'injection de dépendances FastAPI.
    """

    # ------------------------------------------------------------------
    # Lecture
    # ------------------------------------------------------------------

    def get_all(self, db: Session) -> List[PromptTemplate]:
        """Retourne tous les templates triés par catégorie puis par plateforme."""
        return (
            db.query(PromptTemplate)
            .order_by(
                PromptTemplate.category,
                PromptTemplate.publication_type,
                PromptTemplate.platform,
            )
            .all()
        )

    def get_by_id(self, db: Session, template_id: str) -> Optional[PromptTemplate]:
        """Retourne le template identifié par *template_id*, ou None s'il est absent."""
        return db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()

    # ------------------------------------------------------------------
    # Écriture
    # ------------------------------------------------------------------

    def update(self, db: Session, template_id: str, new_body: str) -> PromptTemplate:
        """
        Met à jour le texte du template sans autoriser l'altération des variables.

        Raises:
            ValueError: si le template est introuvable ou si les variables ont été
                ajoutées, supprimées, renommées ou déplacées.
        """
        template = self.get_by_id(db, template_id)
        if template is None:
            raise ValueError(f"PromptTemplate introuvable : id={template_id!r}")
        if not _has_same_variable_tokens(template.body, new_body):
            raise ValueError(
                "Les variables entre doubles accolades doivent rester strictement identiques."
            )

        template.body = new_body
        db.add(template)
        db.commit()
        db.refresh(template)
        logger.info(
            "PromptTemplate mis à jour : id=%s name=%r platform=%r",
            template.id,
            template.name,
            template.platform,
        )
        return template

    def reset(self, db: Session, template_id: str) -> PromptTemplate:
        """
        Restaure ``body`` à partir de ``default_body`` (seed initial).

        Raises:
            ValueError: si le template est introuvable.
        """
        template = self.get_by_id(db, template_id)
        if template is None:
            raise ValueError(f"PromptTemplate introuvable : id={template_id!r}")

        if not _has_same_variable_tokens(template.body, template.default_body):
            raise ValueError(
                "La réinitialisation modifierait les variables protégées du template."
            )

        template.body = template.default_body
        db.add(template)
        db.commit()
        db.refresh(template)
        logger.info(
            "PromptTemplate réinitialisé : id=%s name=%r",
            template.id,
            template.name,
        )
        return template

    # ------------------------------------------------------------------
    # Routage
    # ------------------------------------------------------------------

    def find_for_row(
        self,
        db: Session,
        type_contenu: str,
        plateforme: str,
        publication_type: str,
    ) -> Optional[PromptTemplate]:
        """
        Sélectionne le PromptTemplate le plus spécifique pour une ligne Excel.

        Priorité de sélection (ordre décroissant de spécificité) :
        1. Correspondance exacte sur la plateforme ET le type de publication
        2. Correspondance exacte sur la plateforme, publication_type="all"
        3. platform="all", correspondance exacte sur le type de publication
        4. platform="all" ET publication_type="all"
        """
        category = _category_for_content_type(type_contenu)
        if category is None:
            logger.warning(
                "find_for_row : type_contenu inconnu %r, aucun template sélectionné",
                type_contenu,
            )
            return None

        base_query = db.query(PromptTemplate).filter(PromptTemplate.category == category)

        content_type_candidates = [type_contenu]
        if category == "doc3":
            content_type_candidates.append("all")

        pub_type_priority = case(
            (PromptTemplate.publication_type == publication_type, 0),
            else_=1,
        )

        def _query_platform_any_pub(platform_filter: str) -> Optional[PromptTemplate]:
            return (
                base_query
                .filter(
                    PromptTemplate.content_type.in_(content_type_candidates),
                    PromptTemplate.platform == platform_filter,
                    PromptTemplate.publication_type.in_([publication_type, "all"]),
                )
                .order_by(pub_type_priority)
                .first()
            )

        template = _query_platform_any_pub(plateforme)
        if template is not None:
            logger.debug(
                "Template sélectionné (plateforme spécifique) : id=%s name=%r",
                template.id,
                template.name,
            )
            return template

        template = _query_platform_any_pub("all")
        if template is not None:
            logger.debug(
                "Template sélectionné (fallback platform=all) : id=%s name=%r",
                template.id,
                template.name,
            )
            return template

        logger.warning(
            "Aucun template trouvé pour type_contenu=%r plateforme=%r publication_type=%r",
            type_contenu,
            plateforme,
            publication_type,
        )
        return None

    # ------------------------------------------------------------------
    # Seed au démarrage
    # ------------------------------------------------------------------

    def seed_defaults(self, db: Session) -> None:
        """
        Insère les 15 templates par défaut si la table ``prompt_templates`` est vide.

        Idempotent : un second appel sur table non vide ne fait rien
        (utiliser ``migrate_seeds`` pour mettre à jour les seeds existants).
        """
        count = db.query(PromptTemplate).count()
        if count > 0:
            logger.info(
                "seed_defaults : table non vide (%d templates), seed ignoré.", count
            )
            return

        logger.info(
            "seed_defaults : insertion des %d templates par défaut…",
            len(_DEFAULT_TEMPLATES),
        )
        for entry in _DEFAULT_TEMPLATES:
            db.add(PromptTemplate(**entry))

        db.commit()
        logger.info("seed_defaults : terminé.")

    def migrate_seeds(self, db: Session) -> None:
        """
        Met à jour les seeds existants sans écraser les ``body`` modifiés par l'utilisateur.

        Pour chaque template seed :
        - Met à jour ``default_body`` (et ``name``) vers la dernière version seed.
        - Met à jour ``body`` uniquement si ``body == default_body`` (pas de modification admin).
        - Insère les templates manquants (ex. message_linkedin ajoutés en Phase 3).
        """
        inserted = 0
        updated = 0

        for entry in _DEFAULT_TEMPLATES:
            existing = _find_existing_template(db, entry)

            if existing is None:
                db.add(PromptTemplate(**entry))
                inserted += 1
                continue

            old_default = existing.default_body
            user_modified = existing.body != old_default

            existing.name = entry["name"]
            existing.default_body = entry["default_body"]
            existing.publication_type = entry["publication_type"]

            if not user_modified:
                existing.body = entry["body"]

            updated += 1

        if inserted or updated:
            db.commit()

        logger.info(
            "migrate_seeds : %d mis à jour, %d insérés (total seed=%d).",
            updated,
            inserted,
            len(_DEFAULT_TEMPLATES),
        )


# Instance singleton utilisable par injection de dépendances FastAPI
prompt_template_service = PromptTemplateService()
