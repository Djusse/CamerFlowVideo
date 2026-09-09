**PROCEDURE OPERATIONNELLE DE GENERATION DE MEDIA**  
Ce document est destiné à être utilisé directement. Les prompts ci-dessous sont  
   
 à copier dans la console d'une IA. Remplacer tous les éléments entre crochets  
   
 avant d'envoyer le prompt.  
**1. Préparer les données**  
1. Se connecter au notebook LM contenant les données de l'entreprise :  
 [https://notebook.google.com/notebook/836b7484-fabc-4306-8fb6-c9b7ab0867d3](https://notebook.google.com/notebook/836b7484-fabc-4306-8fb6-c9b7ab0867d3 "https://notebook.google.com/notebook/836b7484-fabc-4306-8fb6-c9b7ab0867d3")  
2. Vérifier que le fichier `prompt_extraction_parametre.txt` est bien ajouté aux  
 sources du notebook.  
3. Copier-coller le message ci-dessous dans la conversation NotebookLM. Remplacer  
 uniquement les éléments entre crochets avant de l'envoyer :  

 ```text
Utilise le prompt contenu dans le fichier prompt_extraction_parametre.txt, qui fait partie des sources de ce notebook, pour analyser toutes les données disponibles et générer le tableau final.

Remplace les paramètres du prompt par les valeurs suivantes :

NOMBRE EXACT DE LIGNES À GÉNÉRER : [nombre de lignes souhaité]
OBJECTIF MARKETING UNIQUE : [objectif de la campagne]
OFFRE À PROMOUVOIR : [offre ou formation à promouvoir]
AUDIENCE PRINCIPALE : [public ciblé]
PROBLÈME PRIORITAIRE : [problème rencontré par le public]
PROMESSE CENTRALE OU BÉNÉFICE CLÉ : [bénéfice principal de l'offre]
CONVERSION ATTENDUE : [inscription, demande d'information, prise de rendez-vous ou autre]
RÉPARTITION DES PUBLICATIONS PAR ÉTAPE : [répartition Attention, Intérêt, Considération, Confiance, Conversation, Conversion]
DATE DE DÉBUT DE PUBLICATION : [AAAA-MM-JJ]
INTERVALLE ENTRE LES PUBLICATIONS : [1 jour, 2 jours, 3 jours, 7 jours ou autre]
PAYS OU ZONE GÉOGRAPHIQUE : [zone ciblée]
LANGUE DU CONTENU : [français, anglais ou autre]
TON GÉNÉRAL : [ton souhaité]
NOMBRE MAXIMUM DE HASHTAGS PAR LIGNE : [nombre maximum]
LONGUEUR DES MESSAGES LINKEDIN : [court, moyen ou développé]
URL OFFICIELLE À UTILISER DANS LES CTA : [URL officielle ou laisser vide]

Exécute ensuite intégralement le prompt du fichier prompt_extraction_parametre.txt avec ces paramètres et les informations disponibles dans les sources du notebook.

Affiche uniquement le tableau final demandé par le prompt, sans introduction, conclusion, commentaire, Markdown, bloc de code, ligne vide ni colonne supplémentaire.
 ```
4. Vérifier que NotebookLM restitue uniquement un tableau tabulé, sans  
 introduction, conclusion, commentaire, Markdown, bloc de code, ligne vide ou  
 colonne supplémentaire.  
5. Copier tout le tableau, y compris la première ligne contenant les noms de  
 colonnes.  
6. Ouvrir Excel ou LibreOffice Calc et coller le contenu dans la cellule A1.  
7. Vérifier que chaque colonne est correctement séparée.  
8. Enregistrer le fichier au format .xlsx, par exemple  
 campagne_videos_megasoft.xlsx.  

**1 bis. Pré-valider avant de lancer le pipeline**
Dans l'interface CamerFlow, l'import Excel suit le flux **upload → validation → aperçu → lancement**. La validation appelle `POST /api/v1/pipeline/validate` et ne crée aucun batch : elle affiche les lignes conformes, les lignes ignorées, les erreurs et les avertissements. Le pipeline ne doit être lancé qu'après confirmation de l'aperçu, via `POST /api/v1/pipeline/run`.

Pour une source Google Sheets, le flux équivalent est **import → validation → aperçu → lancement**. La validation appelle `POST /api/v1/google-sheets/spreadsheet/{spreadsheet_id}/validate` avec la plage et, si nécessaire, les numéros de lignes sélectionnés. Le lancement est ensuite effectué par `POST /api/v1/google-sheets/spreadsheet/{spreadsheet_id}/process`. Une validation invalide doit être corrigée avant de lancer la génération.
**2. Choisir le prompt avec les trois colonnes**  
Pour chaque ligne, relever type_contenu, plateforme_cible et  
   
 type_publication, puis choisir la section correspondante.  
| | | | |  
|-|-|-|-|  
| **type_publication** | **type_contenu** | **plateforme_cible** | **Section** |   
| video | logiciel | TikTok / Facebook / LinkedIn | 5.1 / 5.2 / 5.3 |   
| video | formation | TikTok / Facebook / LinkedIn | 6.1 / 6.2 / 6.3 |   
| video | branding_entreprise | TikTok / Facebook / LinkedIn | 7.1 / 7.2 / 7.3 |   
| video | branding_projet | TikTok / Facebook / LinkedIn | 7.1 / 7.2 / 7.3 |   
| video | branding_equipe | TikTok / Facebook / LinkedIn | 7.1 / 7.2 / 7.3 |   
| video | educatif | TikTok / Facebook / LinkedIn | 7.1 / 7.2 / 7.3 |   
| message_linkedin | logiciel | LinkedIn | 8.1 |   
| message_linkedin | formation | LinkedIn | 8.2 |   
| message_linkedin | branding_entreprise, branding_projet, branding_equipe ou educatif | LinkedIn | 8.3 |   
   
Règles à respecter :  
- message_linkedin impose plateforme_cible = LinkedIn.  
- Pour un message LinkedIn, laisser la durée vide et utiliser  
 longueur_message = court ou développé.  
- Ne jamais envoyer un prompt contenant encore un élément entre crochets.  
**3. Remplacer les paramètres**  
Copier le prompt de la section choisie, remplacer tous les champs entre  
   
 crochets, puis l'envoyer à l'IA. Si une donnée est absente, écrire  
   
 Non disponible et ne rien inventer.  
| | |  
|-|-|  
| **Champ du prompt** | **Colonne Excel** |   
| [nom du logiciel] | nom_produit |   
| [problème] | probleme_resolu ou probleme_client |   
| [solution] | solution_proposee |   
| [bénéfice] | benefice_principal |   
| [preuve] | preuve_chiffree ou resultat_obtenu |   
| [témoignage] | temoignage_client |   
| [différenciant] | argument_differenciant |   
| [appel à l'action] | appel_action |   
| [ton] | ton_souhaite |   
| [hashtags] | hashtags_suggeres |   
| [durée] | duree_souhaitee |   
| [formation] et [formateur] | nom_produit et formateur |   
| [mission], [valeur ajoutée], [entreprise] | mission, valeur_ajoutee, nom_entreprise |   
| [longueur] | longueur_message |   
   
   
**4** **. ** **Coller le prompt obtenu dans l’ia de votre choix et récupérer la réponse**  
   
**5. Logiciel — prompts vidéo**  
**5.1 TikTok**  
Tu es un expert en marketing vidéo pour logiciels B2B. Génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok.  
   
 DONNÉES  
 - Logiciel : [nom du logiciel]  
 - Problème rencontré : [problème]  
 - Solution proposée : [solution]  
 - Bénéfice principal : [bénéfice]  
 - Preuve chiffrée, si disponible : [preuve]  
 - Témoignage client, si disponible : [témoignage]  
 - Élément différenciant, si disponible : [différenciant]  
 - Appel à l'action : [appel à l'action]  
 - Ton : [ton]  
 - Durée : [durée] secondes  
 - Hashtags : [hashtags]  
   
 STRUCTURE : accroche (question ou constat choc) ; problème en 2 ou 3 phrases ; solution et bénéfice en 2 ou 3 phrases ; appel à l'action.  
   
 CONSIGNES TIKTOK  
 - Accroche de moins de 3 mots dès la première demi-seconde.  
 - Chaque phrase dure au maximum 2 secondes ; rythme direct et dynamique.  
 - Problème en une phrase percutante et solution en une phrase associée à un visuel fort.  
 - Le script ne dépasse pas [durée] secondes.  
 - Légende de 2 ou 3 lignes, ton décontracté, émojis modérés et incitation à commenter.  
 - N'invente aucun chiffre, service ou fonctionnalité.  
   
 FORMAT OBLIGATOIRE  
 ---SCRIPT---  
 Voix-off uniquement, sans didascalies.  
 ---LEGENDE---  
 Légende TikTok.  
   
**5.2 Facebook**  
Copier le prompt 5.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES FACEBOOK  
 - Accroche dans les 3 premières secondes.  
 - Structure temporelle : problème (5 s) → solution et bénéfice (15 s) → preuve (5 s) → appel à l'action (5 s).  
 - Chaque phrase doit être compréhensible sans le son : les sous-titres portent le sens.  
 - Ton clair, direct, accessible et rassurant.  
 - Le script ne dépasse pas [durée] secondes.  
 - Légende de 5 à 7 lignes, avec le bénéfice principal et une question pour les commentaires.  
   
**5.3 LinkedIn**  
Copier le prompt 5.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES LINKEDIN VIDÉO  
 - Accroche professionnelle et crédible, question ou affirmation forte.  
 - Développe le problème métier et mets en avant le ROI, le gain de temps ou la réduction des erreurs.  
 - Ton factuel, orienté résultats, sans jargon inutile ni publicité excessive.  
 - Le script ne dépasse pas [durée] secondes.  
 - Légende : accroche de 140 à 210 caractères, puis contexte, problème, solution, bénéfice avec preuve et appel à l'action conversationnel.  
 - Aucun lien externe, formule générique ou incitation artificielle. Paragraphes courts, 1 ou 2 émojis maximum, question ouverte et 3 hashtags maximum.  
   
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANUlEQVR4nO3OQQmAABRAsSfYxKK/kYXEkyk8WcGbCFuCLTOzVXsAAPzFuVZ3dXw9AQDgtesB/v8F8JQadPwAAAAASUVORK5CYII=)  
**6. Formation — prompts vidéo**  
**6.1 TikTok**  
Tu es un expert en marketing vidéo pour formations professionnelles. Génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok.  
   
 DONNÉES  
 - Formation : [nom de la formation]  
 - Problème ou frustration : [problème]  
 - Transformation attendue : [transformation]  
 - Compétences ou bénéfice : [bénéfice]  
 - Formateur : [formateur]  
 - Preuve ou témoignage, si disponible : [preuve ou témoignage]  
 - Appel à l'action : [appel à l'action]  
 - Ton : [ton]  
 - Durée : [durée] secondes  
 - Hashtags : [hashtags]  
   
 STRUCTURE : accroche identifiant une frustration ; problème vécu aujourd'hui ; formation comme chemin vers la transformation ; preuve sociale si disponible ; appel à l'action.  
   
 CONSIGNES TIKTOK  
 - Accroche émotionnelle ou identitaire dès la première seconde.  
 - Problème en une phrase courte ; transformation en une phrase avec une promesse claire.  
 - Rythme dynamique et authentique ; durée maximale [durée] secondes.  
 - Légende de 2 ou 3 lignes, émojis modérés et invitation à commenter.  
 - N'invente aucun chiffre, résultat, diplôme ou avantage.  
   
 FORMAT OBLIGATOIRE  
 ---SCRIPT---  
 Voix-off uniquement, sans didascalies.  
 ---LEGENDE---  
 Légende TikTok.  
   
**6.2 Facebook**  
Copier le prompt 6.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES FACEBOOK  
 - Accroche dans les 3 premières secondes.  
 - Message compréhensible sans le son : chaque phrase peut servir de sous-titre.  
 - Présente clairement la frustration, la transformation et la preuve disponible.  
 - Ton humain, accessible, rassurant et conversationnel.  
 - Durée maximale [durée] secondes ; légende de 5 à 7 lignes terminée par une question.  
   
**6.3 LinkedIn**  
Copier le prompt 6.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES LINKEDIN VIDÉO  
 - Ton professionnel, humain, crédible et orienté progression.  
 - Accroche exposant le problème professionnel ou la compétence à développer.  
 - Explique la transformation et les bénéfices opérationnels ; ne cite le formateur, la preuve ou le témoignage que s'ils sont fournis.  
 - Durée maximale [durée]. Légende avec accroche de 140 à 210 caractères, paragraphes courts et appel à l'action conversationnel.  
 - Aucun lien externe, promesse non documentée ou plus de 3 hashtags.  
   
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANUlEQVR4nO3OMQ2AUBBAsUfyVTCg9UygEBVsWGAjJK2CbjNzVGcAAPzFtapV7V9PAAB47X4AEWIEM8iQs0EAAAAASUVORK5CYII=)  
**7. Branding et éducatif** ** ou leçons utiles** ** — prompts vidéo**  
Utiliser ces prompts pour branding_entreprise, branding_projet,  
   
 branding_equipe ou educatif. Remplacer [type de contenu] par sa valeur  
   
 exacte.  
**7.1 TikTok**  
Tu es un spécialiste en communication de marque. Génère un SCRIPT de voix-off et une LÉGENDE pour une vidéo TikTok.  
   
 TYPE DE CONTENU : [type de contenu]  
 DONNÉES  
 - Entreprise : [entreprise] ; mission : [mission] ; valeur ajoutée : [valeur ajoutée]  
 - Dirigeant, fonction et parcours : [nom et fonction] ; [parcours]  
 - Projet marquant et client : [projet] ; [client]  
 - Problème client, solution et résultat : [problème client] ; [solution] ; [résultat]  
 - Sujet et message éducatifs : [sujet éducatif] ; [message éducatif]  
 - Appel à l'action : [appel à l'action] ; ton : [ton] ; durée : [durée] secondes ; hashtags : [hashtags]  
   
 ADAPTATION  
 - branding_entreprise : mission, expertise et impact.  
 - branding_equipe : portrait du dirigeant ou de l'équipe et parcours.  
 - branding_projet : problème client, solution et résultat.  
 - educatif : problème méconnu, conséquence et bonne pratique ; promotion discrète.  
   
 STRUCTURE : accroche percutante ; contexte et enjeu ; valeur ou explication utile ; preuve ou impact ; appel à l'action.  
   
 CONSIGNES TIKTOK  
 - Accroche visuelle ou sonore dès la première demi-seconde, transitions rapides et rythme soutenu.  
 - Durée maximale [durée] secondes ; légende courte et authentique avec émojis modérés.  
 - N'invente aucun détail.  
   
 FORMAT OBLIGATOIRE  
 ---SCRIPT---  
 Voix-off uniquement, sans didascalies.  
 ---LEGENDE---  
 Légende TikTok.  
   
**7.2 Facebook**  
Copier le prompt 7.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES FACEBOOK  
 - Accroche dans les 3 premières secondes avec texte à l'écran.  
 - Sous-titres indispensables et message compréhensible sans le son.  
 - Ton plus posé que TikTok, dynamique et humain.  
 - Durée maximale [durée]. Légende de 5 à 7 lignes avec une question pour les commentaires.  
   
**7.3 LinkedIn**  
Copier le prompt 7.1 et remplacer CONSIGNES TIKTOK par :  
CONSIGNES LINKEDIN VIDÉO  
 - Ton professionnel, crédible et orienté expertise et résultats.  
 - Mets en avant la mission, la valeur ajoutée, le projet ou l'information éducative selon [type de contenu].  
 - Appel à l'action orienté conversation ou prise de contact ; durée maximale [durée].  
 - Légende : accroche de 140 à 210 caractères, contexte, valeur ajoutée, preuve ou impact et appel à l'action.  
 - Aucun lien externe, formule générique ou incitation artificielle ; paragraphes courts, 1 ou 2 émojis maximum, question ouverte et 3 hashtags maximum.  
   
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANklEQVR4nO3OQQmAABRAsSfYxZo/kSGMYQLPJrCCNxG2BFtmZquOAAD4i3Ot7mr/egIAwGvXA4qrBdGuSdJuAAAAAElFTkSuQmCC)  
**8. Messages LinkedIn**  
Ces prompts produisent un texte de publication uniquement, sans vidéo ni voix-off.  
**8.1 Logiciel**  
Tu es un rédacteur expert en communication B2B sur LinkedIn. Rédige uniquement un message de publication pour promouvoir [nom du logiciel].  
   
 Informations : problème [problème] ; solution [solution] ; bénéfice [bénéfice] ; preuve [preuve] ; témoignage [témoignage] ; appel à l'action [appel à l'action] ; hashtags [hashtags] ; longueur [longueur] (court = 100-200 mots, développé = 200-400 mots).  
   
 Règles : accroche de 140 à 210 caractères ; structure accroche → contexte → problème → solution et bénéfice → appel à l'action conversationnel ; aucun lien externe, formule générique ou incitation artificielle ; paragraphes courts, 1 ou 2 émojis maximum, question ouverte finale et 3 hashtags maximum. N'invente rien.  
 Génère uniquement le message LinkedIn.  
   
**8.2 Formation**  
Tu es un rédacteur expert en formation professionnelle sur LinkedIn. Rédige uniquement un message de publication pour [nom de la formation].  
   
 Informations : problème ou frustration [problème] ; transformation [transformation] ; compétences et bénéfices [bénéfice] ; formateur [formateur] ; preuve ou témoignage [preuve ou témoignage] ; appel à l'action [appel à l'action] ; hashtags [hashtags] ; longueur [longueur] (court = 100-200 mots, développé = 200-400 mots).  
   
 Commence par une accroche de 140 à 210 caractères. Structure : problème, conséquences, formation, compétences acquises, preuve éventuelle et appel à l'action. Ton humain et professionnel. Aucun lien externe, promesse non documentée, formule générique ou incitation artificielle. Paragraphes courts, 1 ou 2 émojis maximum, question ouverte et 3 hashtags maximum.  
 Génère uniquement le message LinkedIn.  
   
**8.3 Branding ou éducatif**  
Tu es un rédacteur expert en communication institutionnelle sur LinkedIn. Rédige uniquement un message de publication pour renforcer la notoriété de [entreprise].  
   
 TYPE DE CONTENU : [type de contenu]  
 Informations : mission [mission] ; valeur ajoutée [valeur ajoutée] ; dirigeant et fonction [nom et fonction] ; parcours [parcours] ; projet et client [projet] / [client] ; problème et résultat [problème client] / [résultat] ; sujet et message éducatifs [sujet éducatif] / [message éducatif] ; appel à l'action [appel à l'action] ; hashtags [hashtags] ; longueur [longueur] (court = 100-200 mots, développé = 200-400 mots).  
   
 Adaptation : branding_projet = accroche, contexte client, défi, solution, résultat et appel à l'action ; educatif = accroche, problème, conséquences, bonne pratique et mention discrète de l'entreprise ; branding_entreprise = présentation, expertises, valeurs et projets ; branding_equipe = dirigeant ou équipe, parcours, expertise et impact.  
   
 Règles : accroche de 140 à 210 caractères ; aucun lien externe, détail inventé, formule générique ou incitation artificielle ; promotion discrète pour l'éducatif ; paragraphes courts, 1 ou 2 émojis maximum, question ouverte finale et 3 hashtags maximum.  
 Génère uniquement le message LinkedIn.  
   
