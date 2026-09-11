# Sélection des prompts — Pipeline V2

> Document de référence de la **page `/templates`** (« Bibliothèque de prompts »).
>
> - **Partie 1** — Avec quelles colonnes choisir le bon prompt.
> - **Partie 2** — Tous les prompts affichés sur la page `/templates` (corps intégral), chaque sous-partie étant intitulée par les paramètres qui justifient le prompt.
>
> La page `/templates` charge l'intégralité des templates via l'endpoint `GET /prompt-templates/`. Les mêmes dimensions servent à la fois au **filtrage** dans l'éditeur et à la **sélection automatique** par le Pipeline V2.
>
> Sources de vérité du code :
> - [`PromptTemplateEditor.tsx`](Frontend/src/components/settings/PromptTemplateEditor.tsx:217) — filtres et libellés de la page
> - [`PromptTemplateService.find_for_row()`](Backend/app/services/prompt_template_service.py:753) — algorithme de sélection
> - [`RoutingEngine`](Backend/app/services/routing_engine.py:213) — injection des variables + instructions contextuelles
> - [`ExcelImporter`](Backend/app/services/excel_importer.py:100) — colonnes et valeurs valides

---

# Partie 1 — Avec quelles colonnes choisir le bon prompt

## 1.1 Les 3 dimensions de la page `/templates`

La page `/templates` associe chaque prompt à **trois dimensions** (visibles dans les filtres et les badges de l'éditeur) :

| Dimension (page) | Colonne Excel correspondante | Rôle |
|---|---|---|
| **Type de contenu** | `type_contenu` | Choisit la famille de prompts |
| **Plateforme** | `plateforme_cible` | Choisit la variante plateforme |
| **Format de publication** | `type_publication` | Choisit le format de sortie (vidéo ou message) |

Le libellé de la page le confirme : *« Chaque prompt est un modèle réutilisable, associé à un type de contenu, une plateforme et un format de publication. »*

## 1.2 Dimension 1 — Type de contenu (`type_contenu`)

Libellés affichés sur la page et valeurs acceptées dans le fichier Excel :

| Libellé page (`CONTENT_TYPE_LABELS`) | Valeur base / Excel | Famille de prompts (`category`) |
|---|---|---|
| Logiciel | `logiciel` | **doc1** |
| Formation | `formation` | **doc2** |
| Projet client | `branding_projet` | **doc3** |
| Entreprise | `branding_entreprise` | **doc3** |
| Dirigeant | `branding_dirigeant` | **doc3** |
| Éducatif | `educatif` | **doc3** |
| Tous types | `all` | doc3 (valeur présente en base) |

Le service [`_category_for_content_type()`](Backend/app/services/prompt_template_service.py:613) réalise ce mapping :

| `type_contenu` | → `category` |
|---|---|
| `logiciel` | `doc1` |
| `formation` | `doc2` |
| `branding_entreprise`, `branding_projet`, `branding_dirigeant`, `educatif` | `doc3` |
| *(toute autre valeur)* | ❌ aucun prompt |

> Note : le fichier Excel accepte également `branding_equipe`, qui bascule aussi sur **doc3**.

## 1.3 Dimension 2 — Plateforme (`plateforme_cible`)

| Libellé page | Valeur base / Excel |
|---|---|
| TikTok | `TikTok` |
| Facebook | `Facebook` |
| LinkedIn | `LinkedIn` |
| YouTube | `YouTube` |
| Toutes plateformes | `all` |

La colonne Excel `plateforme_cible` doit valoir exactement `TikTok`, `Facebook`, `LinkedIn` ou `YouTube`.

## 1.4 Dimension 3 — Format de publication (`type_publication`)

| Libellé page | Valeur base / Excel |
|---|---|
| Vidéo | `video` |
| Message LinkedIn | `message_linkedin` |
| Tous formats | `all` |

Règles de cohérence :
- `type_publication = message_linkedin` **exige** `plateforme_cible = LinkedIn`.
- YouTube ne génère que des vidéos.

## 1.5 Comment le prompt est choisi (priorité)

Une fois la `category` déterminée à partir de `type_contenu`, [`find_for_row()`](Backend/app/services/prompt_template_service.py:753) cherche dans l'ordre :

1. `platform = <plateforme_cible>` **ET** `publication_type = <type_publication>`
2. `platform = <plateforme_cible>` **ET** `publication_type = "all"`
3. `platform = "all"` **ET** `publication_type = <type_publication>`
4. `platform = "all"` **ET** `publication_type = "all"`

> Cas `doc3` : les prompts ont `content_type = "all"` et couvrent donc les 4 types branding/éducatif.

Si aucune étape ne trouve de prompt → [`TemplateNotFoundError`](Backend/app/services/routing_engine.py:196).

## 1.6 Colonnes de contexte (nourrissent les variables `{{...}}`)

Ces colonnes ne choisissent pas le prompt, mais remplacent ses variables :

| Colonne Excel | Variable | Alias acceptés |
|---|---|---|
| `nom_produit` | `{{nom_produit}}` | `{{nom_formation}}` |
| `probleme_resolu` | `{{probleme_resolu}}` | `{{probleme}}` |
| `solution_proposee` | `{{solution_proposee}}` | `{{solution}}`, `{{transformation}}` |
| `benefice_principal` | `{{benefice_principal}}` | `{{benefice}}` |
| `appel_action` | `{{appel_action}}` | `{{cta}}` |
| `preuve_chiffree` | `{{preuve_chiffree}}` | `{{preuve}}` |
| `temoignage_client` | `{{temoignage_client}}` | `{{temoignage}}` |
| `argument_differenciant` | `{{argument_differenciant}}` | `{{differentiant}}` |
| `ton_souhaite` | `{{ton_souhaite}}` | `{{ton}}` |
| `hashtags_suggeres` | `{{hashtags_suggeres}}` | `{{hashtags}}` |
| `url_image_illustration` | `{{url_image_illustration}}` | `{{image_url}}` |
| `date_publication` | `{{date_publication}}` | `{{date_pub}}` |
| `duree_souhaitee` | `{{duree_souhaitee}}` | `{{duree}}` |
| `plateforme_cible` | `{{plateforme_cible}}` | `{{plateforme}}` |
| `longueur_message` | `{{longueur_message}}` | — |

Colonnes `doc3` (branding) : `nom_entreprise`, `mission`, `valeur_ajoutee`, `nom_dirigeant`, `fonction_dirigeant`, `parcours_dirigeant`, `projet_marquant`, `client_projet`, `probleme_client`, `resultat_obtenu`, `sujet_educatif`, `message_educatif`, `formateur`.

Colonnes de ciblage métier : `categorie_produit` (doc1), `categorie_formation` (doc2) — elles ajoutent des instructions métier au prompt.

## 1.7 Prompts hors ligne Excel (affichés sur la page mais non rattachés à une ligne)

Deux familles figurent dans la bibliothèque `/templates` sans dépendre des 3 colonnes de la ligne Excel :

- **`extraction`** — analyse d'un document source (via [`SourceAnalyzer`](Backend/app/services/source_analyzer.py:72)) ; sélection par le `content_type` du projet.
- **`runtime`** — squelettes internes de génération (script / légende) ; placeholders `[[...]]`.

Elles sont détaillées en **Partie 2, sections 2.4 et 2.5**.

---

---

---

# Partie 2 — Tous les prompts de la page /templates

> Chaque sous-partie reprend **un template de la bibliothèque `/templates`**. Son titre est composé uniquement des paramètres qui justifient le prompt, au format `type_contenu=… x plateforme_cible=… x type_publication=…`, suivi du nom puis du corps intégral du prompt.

---

## Famille `doc1` — Logiciel

### type_contenu=logiciel x plateforme_cible=Facebook x type_publication=video

**Logiciel × Facebook (vidéo)**

```text
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook promouvant le logiciel ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat choc).
2. Description du problème (2-3 phrases).
3. Présentation de la solution et du bénéfice (2-3 phrases, inclure la preuve si disponible).
4. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre, service ou fonctionnalité absent des données ci-dessus.


Instructions complémentaires Facebook :
- L'accroche doit capter l'attention dans les 3 premières secondes.
- Structure : problème (5 s) → solution et bénéfice (15 s) → preuve (5 s) → CTA (5 s).
- Le message doit être compréhensible sans le son : les sous-titres portent le sens.
- Ton : clair, direct, un peu plus posé que TikTok.

Légende Facebook : plus développée (5-7 lignes). Inclure une question pour engager les commentaires. Hashtags : {hashtags}.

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
```

### type_contenu=logiciel x plateforme_cible=LinkedIn x type_publication=message_linkedin

**Logiciel × Message LinkedIn**

```text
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
```

### type_contenu=logiciel x plateforme_cible=LinkedIn x type_publication=video

**Logiciel × LinkedIn (vidéo)**

```text
En tant qu'expert en marketing vidéo B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn promouvant le logiciel ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat choc).
2. Description du problème (2-3 phrases).
3. Présentation de la solution et du bénéfice (2-3 phrases, inclure la preuve si disponible).
4. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre, service ou fonctionnalité absent des données ci-dessus.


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
```

### type_contenu=logiciel x plateforme_cible=TikTok x type_publication=video

**Logiciel × TikTok (vidéo)**

```text
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok promouvant le logiciel ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat choc).
2. Description du problème (2-3 phrases).
3. Présentation de la solution et du bénéfice (2-3 phrases, inclure la preuve si disponible).
4. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre, service ou fonctionnalité absent des données ci-dessus.


Instructions complémentaires TikTok :
- L'accroche doit être une question ou un constat choc, formulée en moins de 3 mots, dès la première demi-seconde.
- Rythme : chaque phrase dure maximum 2 secondes.
- Le problème en 1 phrase percutante ; la solution en 1 phrase avec un visuel fort.
- Le CTA intégré à la fin sur 2 secondes, invitant à l'action commerciale et à l'interaction (suivre, commenter).
- Ne dépasse pas {duree} secondes.

Légende TikTok : courte (2-3 lignes max), ton décontracté, émojis modérés. CTA incluant une incitation à commenter. Hashtags : {hashtags}.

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
```

### type_contenu=logiciel x plateforme_cible=YouTube x type_publication=video

**Logiciel × YouTube (vidéo)**

```text
En tant qu'expert en marketing vidéo pour logiciels B2B, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube promouvant le logiciel ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat choc).
2. Description du problème (2-3 phrases).
3. Présentation de la solution et du bénéfice (2-3 phrases, inclure la preuve si disponible).
4. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre, service ou fonctionnalité absent des données ci-dessus.


Instructions complémentaires YouTube :
- Accroche obligatoire dans les 5 premières secondes : question engageante, promesse de valeur claire ou curiosity gap. Le premier palier de rétention se joue avant 30 secondes : annonce immédiatement ce que le spectateur va apprendre.
- Structure narrative linéaire et explicite : Problème → Solution → Bénéfice → Preuve → Appel à l'action. Chaque étape est annoncée à l'oral pour maintenir la rétention.
- Phrases de longueur moyenne (8-12 mots), ton éducatif et informatif, sans jargon inutile.
- Privilégie la démonstration concrète (cas d'usage, avant/après) à la promesse abstraite.
- Appel à l'action final sur les 15-20 dernières secondes : {cta}, invitation à s'abonner.
- Ne dépasse pas {duree} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : reformule la promesse en intégrant le nom du logiciel ({nom_produit}).
- 2e et 3e lignes : problème traité puis bénéfice attendu, en langage naturel.
- Corps de légende : rappel des points clés du script, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {hashtags}.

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
```

---

## Famille `doc2` — Formation

### type_contenu=formation x plateforme_cible=Facebook x type_publication=video

**Formation × Facebook (vidéo)**

```text
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook promouvant la formation ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat identifiant une frustration ou un manque).
2. Description du problème : ce que vit la cible aujourd'hui.
3. Présentation de la formation comme chemin vers la transformation (ce que la personne saura faire après).
4. Preuve sociale : témoignage ou résultat obtenu (si disponible).
5. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre absent des données. Ton humain et inspirant.


Instructions complémentaires Facebook :
- Accroche dans les 3 premières secondes (frustration ou objectif).
- Structure : problème (5 s) → transformation et bénéfice (15 s) → preuve/témoignage (5 s) → CTA (5 s).
- Message compréhensible sans le son ; sous-titres portent le sens.
- Ton humain, inspirant, crédible.

Légende Facebook : développée (5-7 lignes), question pour engager les commentaires. Hashtags : {hashtags}.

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
```

### type_contenu=formation x plateforme_cible=LinkedIn x type_publication=message_linkedin

**Formation × Message LinkedIn**

```text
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
```

### type_contenu=formation x plateforme_cible=LinkedIn x type_publication=video

**Formation × LinkedIn (vidéo)**

```text
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn promouvant la formation ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat identifiant une frustration ou un manque).
2. Description du problème : ce que vit la cible aujourd'hui.
3. Présentation de la formation comme chemin vers la transformation (ce que la personne saura faire après).
4. Preuve sociale : témoignage ou résultat obtenu (si disponible).
5. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre absent des données. Ton humain et inspirant.


Instructions complémentaires LinkedIn vidéo :
- Accroche : question professionnelle ou affirmation forte sur un enjeu de carrière.
- Contexte métier et conséquences du manque de compétence.
- Insister sur l'expertise du formateur ({formateur}) et les résultats des anciens participants.
- Ton professionnel, crédible, orienté carrière.

Légende LinkedIn (règles strictes) :
- Accroche 140-210 caractères sur un problème de carrière ou de compétence.
- Structure : accroche → contexte du besoin → conséquences du manque → transformation et témoignage → CTA conversationnel.
- Interdictions : aucun lien externe ; pas de formules génériques ; pas d'incitation artificielle.
- Paragraphes courts, retours à la ligne, émojis limités, question ouverte professionnelle.
- Hashtags : maximum 3, en fin de message.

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
```

### type_contenu=formation x plateforme_cible=TikTok x type_publication=video

**Formation × TikTok (vidéo)**

```text
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok promouvant la formation ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat identifiant une frustration ou un manque).
2. Description du problème : ce que vit la cible aujourd'hui.
3. Présentation de la formation comme chemin vers la transformation (ce que la personne saura faire après).
4. Preuve sociale : témoignage ou résultat obtenu (si disponible).
5. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre absent des données. Ton humain et inspirant.


Instructions complémentaires TikTok :
- Accroche émotionnelle ou question identitaire (« Vous stagnez ? ») dès la 1re seconde.
- Problème en 1 phrase très courte ; transformation en 1 phrase avec promesse forte.
- CTA sur 2 secondes, invitant à l'action et à l'interaction (suivre, commenter).
- Ne dépasse pas {duree} secondes.

Légende TikTok : courte (2-3 lignes), ton authentique, émojis modérés. Incitation à commenter (« Tu en penses quoi ? »). Hashtags : {hashtags}.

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
```

### type_contenu=formation x plateforme_cible=YouTube x type_publication=video

**Formation × YouTube (vidéo)**

```text
En tant qu'expert en marketing vidéo pour formations professionnelles, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube promouvant la formation ci-dessous.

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


Structure imposée du script (dans l'ordre) :
1. Accroche (question ou constat identifiant une frustration ou un manque).
2. Description du problème : ce que vit la cible aujourd'hui.
3. Présentation de la formation comme chemin vers la transformation (ce que la personne saura faire après).
4. Preuve sociale : témoignage ou résultat obtenu (si disponible).
5. Appel à l'action clair : {{cta}}.

Contraintes : ne mentionne aucun chiffre absent des données. Ton humain et inspirant.


Instructions complémentaires YouTube :
- Accroche dans les 5 premières secondes : promesse de compétence concrète (« À la fin de cette vidéo, vous saurez… ») ou frustration identitaire. Le premier palier de rétention se joue avant 30 secondes.
- Structure pédagogique explicite : Problème → Transformation → Chemin (la formation) → Preuve → Appel à l'action. Annonce le plan à l'oral.
- Phrases de longueur moyenne (8-12 mots), ton humain et inspirant, orienté progression.
- Valorise le formateur ({formateur}) et le résultat des anciens participants ({temoignage}) pour la crédibilité.
- Appel à l'action final sur les 15-20 dernières secondes : {cta}, invitation à s'abonner.
- Ne dépasse pas {duree} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : promesse de transformation avec le nom de la formation ({nom_formation}).
- 2e et 3e lignes : compétence visée et public concerné, en langage naturel.
- Corps de légende : rappel du plan de la vidéo, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {hashtags}.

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
```

---

## Famille `doc3` — Branding & Éducatif

### type_contenu=branding_entreprise|branding_projet|branding_dirigeant|educatif x plateforme_cible=Facebook x type_publication=video

**Branding & Éducatif × Facebook (vidéo)**

```text
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo Facebook de branding Megasoft.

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


Instructions complémentaires Facebook :
- Accroche dans les 3 premières secondes, avec texte à l'écran.
- Sous-titres indispensables, message compréhensible sans le son.
- Ton plus posé que TikTok, mais dynamique.

Légende Facebook : développée (5-7 lignes), question pour engager. Hashtags : {hashtags}.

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
```

### type_contenu=branding_entreprise|branding_projet|branding_dirigeant|educatif x plateforme_cible=LinkedIn x type_publication=message_linkedin

**Branding & Éducatif × Message LinkedIn**

```text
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
```

### type_contenu=branding_entreprise|branding_projet|branding_dirigeant|educatif x plateforme_cible=LinkedIn x type_publication=video

**Branding & Éducatif × LinkedIn (vidéo)**

```text
En tant que spécialiste en communication institutionnelle, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo LinkedIn de branding Megasoft.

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


Instructions complémentaires LinkedIn vidéo :
- Ton professionnel, crédible ; accent sur l'expertise et les résultats concrets.
- CTA orienté conversation ou prise de contact.

Légende LinkedIn (règles strictes) :
- Accroche 140-210 caractères.
- Structure : accroche → contexte → valeur ajoutée → preuve/impact → CTA conversationnel.
- Interdictions : pas de liens externes ; pas de formules génériques ; pas de « Commentez OUI ».
- Paragraphes courts, retours à la ligne, émojis limités, question ouverte.
- Hashtags : maximum 3, en fin de message.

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
```

### type_contenu=branding_entreprise|branding_projet|branding_dirigeant|educatif x plateforme_cible=TikTok x type_publication=video

**Branding & Éducatif × TikTok (vidéo)**

```text
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok de branding Megasoft.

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


Instructions complémentaires TikTok :
- Accroche visuelle ou sonore dès la 1re demi-seconde (chiffre choc, question).
- Transitions rapides, texte animé, rythme soutenu.
- CTA incluant une incitation à interagir (suivre, commenter).
- Ne dépasse pas {duree} secondes.

Légende TikTok : courte, ton authentique, émojis modérés. Hashtags : {hashtags}.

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
```

### type_contenu=branding_entreprise|branding_projet|branding_dirigeant|educatif x plateforme_cible=YouTube x type_publication=video

**Branding & Éducatif × YouTube (vidéo)**

```text
En tant que spécialiste en communication de marque, génère un SCRIPT de voix-off SCÈNE PAR SCÈNE et une LÉGENDE pour une vidéo YouTube de branding Megasoft.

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


Instructions complémentaires YouTube :
- Accroche dans les 5 premières secondes : chiffre frappant, question ou fait marquant sur l'expertise Megasoft. Le premier palier de rétention se joue avant 30 secondes.
- Structure explicite : Accroche → Contexte et enjeu → Valeur apportée → Preuve/impact → Appel à l'action, annoncée à l'oral.
- Phrases de longueur moyenne (8-12 mots), ton institutionnel mais humain, orienté transmission de savoir.
- Pour le contenu éducatif ({type_contenu} = educatif) : privilégie la bonne pratique concrète et une mention discrète de Megasoft, sans promotion excessive.
- Appel à l'action final sur les 15-20 dernières secondes : {cta}, invitation à s'abonner.
- Ne dépasse pas {duree} secondes.

LÉGENDE YouTube (champ ``legende`` du JSON de sortie) :
- Cette légende tient lieu de description de la vidéo YouTube.
- 1re ligne (≈100 caractères visibles avant « …plus ») : angle fort de la vidéo (sujet éducatif ou projet marquant).
- 2e et 3e lignes : enjeu présenté et apport de Megasoft, en langage naturel.
- Corps de légende : rappel des points clés du script, puis appel à l'action.
- Maximum 3 hashtags, en fin de légende : {hashtags}.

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
```

---

## Famille `extraction` — Analyse de document source

### type_contenu=formation x plateforme_cible=all x type_publication=all

**Prompt d’extraction — Formation**

```text
Tu es un expert en stratégie marketing digital et en analyse sémantique.
Analyse le texte source pour la catégorie [[category]] sur la plateforme [[platform]].
Extrais les informations réelles ou déduis des propositions pertinentes pour chaque champ.
Champs à extraire :
[[field_descriptions]]
Pour les champs obligatoires, ne laisse jamais une valeur générique.
Retourne uniquement un objet JSON valide avec exactement ces clés :
[[json_format]]

TEXTE SOURCE :
[[source_text]]
```

### type_contenu=logiciel x plateforme_cible=all x type_publication=all

**Prompt d’extraction — Logiciel**

```text
Tu es un expert en stratégie marketing digital et en analyse sémantique.
Analyse le texte source pour la catégorie [[category]] sur la plateforme [[platform]].
Extrais les informations réelles ou déduis des propositions pertinentes pour chaque champ.
Champs à extraire :
[[field_descriptions]]
Pour les champs obligatoires, ne laisse jamais une valeur générique.
Retourne uniquement un objet JSON valide avec exactement ces clés :
[[json_format]]

TEXTE SOURCE :
[[source_text]]
```

### type_contenu=produit x plateforme_cible=all x type_publication=all

**Prompt d’extraction — Produit**

```text
Tu es un expert en stratégie marketing digital et en analyse sémantique.
Analyse le texte source pour la catégorie [[category]] sur la plateforme [[platform]].
Extrais les informations réelles ou déduis des propositions pertinentes pour chaque champ.
Champs à extraire :
[[field_descriptions]]
Pour les champs obligatoires, ne laisse jamais une valeur générique.
Retourne uniquement un objet JSON valide avec exactement ces clés :
[[json_format]]

TEXTE SOURCE :
[[source_text]]
```

### type_contenu=service x plateforme_cible=all x type_publication=all

**Prompt d’extraction — Service**

```text
Tu es un expert en stratégie marketing digital et en analyse sémantique.
Analyse le texte source pour la catégorie [[category]] sur la plateforme [[platform]].
Extrais les informations réelles ou déduis des propositions pertinentes pour chaque champ.
Champs à extraire :
[[field_descriptions]]
Pour les champs obligatoires, ne laisse jamais une valeur générique.
Retourne uniquement un objet JSON valide avec exactement ces clés :
[[json_format]]

TEXTE SOURCE :
[[source_text]]
```

---

## Famille `runtime` — Squelettes d'exécution internes

### type_contenu=runtime x plateforme_cible=all x type_publication=all

**Prompt système — génération vidéo**

```text
Tu es un expert scénariste vidéo spécialisé dans le marketing digital. Réponds uniquement dans le format demandé et n'invente aucune information.
```

### type_contenu=runtime x plateforme_cible=all x type_publication=all

**Prompt utilisateur — publication sociale**

```text
Écris une courte légende captivante pour [[platform]] à partir de ce script vidéo : [[script_content]]. Pas de markdown, un emoji maximum et un hashtag pertinent.
```

### type_contenu=runtime x plateforme_cible=all x type_publication=video

**Prompt utilisateur — script vidéo**

```text
Génère un script vidéo marketing en [[scenes_count]] scènes pour une durée de [[duration]] secondes.
[[terms_instruction]]
[[avoid_instruction]]
[[notes_instruction]]

CONTENU SOURCE :
[[source_text]]

Réponds uniquement avec un tableau JSON contenant index, title et narration. La narration doit être complète, naturelle et prête pour le TTS.
```

---

> **Total : 22 prompts** — l'intégralité des templates renvoyés par `GET /prompt-templates/` et affichés sur la page `/templates`.
