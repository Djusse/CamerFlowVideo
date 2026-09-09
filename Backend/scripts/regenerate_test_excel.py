"""Régénère le fichier Excel de test `test_pipeline_video.xlsx` à la racine.

4 lignes : 3 vidéos (YouTube, TikTok, Facebook) + 1 message (LinkedIn).
Couvre ainsi un média par plateforme cible du pipeline V2.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

def build():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pipeline V2"

    columns = [
        # Obligatoires (11)
        "id_video", "type_contenu", "type_publication", "plateforme_cible", "duree_souhaitee",
        "nom_produit", "probleme_resolu", "solution_proposee", "benefice_principal", "appel_action",
        "date_publication",
        # Optionnelles
        "preuve_chiffree", "temoignage_client", "argument_differenciant", "categorie_produit",
        "categorie_formation", "formateur", "nom_entreprise", "mission", "valeur_ajoutee",
        "nom_dirigeant", "fonction_dirigeant", "parcours_dirigeant", "projet_marquant",
        "client_projet", "probleme_client", "resultat_obtenu", "sujet_educatif", "message_educatif",
        "ton_souhaite", "hashtags_suggeres", "url_image_illustration", "longueur_message",
    ]
    ws.append(columns)

    rows = [
        # 1) YouTube — vidéo (logiciel)
        [
            "VID_YT_001", "logiciel", "video", "YouTube", 30,
            "CamerFlow AI", "La création de vidéos prend trop de temps.",
            "Générez des vidéos engageantes automatiquement grâce à l'IA.",
            "Gagnez 10 heures de travail par semaine.", "Essayez gratuitement dès aujourd'hui.",
            "2026-09-09",
            "10h gagnées / semaine", "« Un outil bluffant de simplicité. »",
            "Seule plateforme qui génère script + voix + vidéo en un clic.", "ERP",
            "", "", "", "Rendre la vidéo accessible à tous.", "",
            "", "", "", "", "", "", "", "", "",
            "Dynamique", "#IA #Video #Productivite", "", "",
        ],
        # 2) TikTok — vidéo (logiciel)
        [
            "VID_TK_002", "logiciel", "video", "TikTok", 30,
            "CamerFlow AI", "Des vidéos longues et coûteuses à produire.",
            "Transformez un brief en vidéo verticale prête à poster.",
            "Publiez 5x plus de contenus par semaine.", "Téléchargez l'application maintenant.",
            "2026-09-09",
            "5x plus de contenu", "", "Format vertical natif optimisé TikTok.", "ERP",
            "", "", "CamerFlow", "", "",
            "", "", "", "", "", "", "", "", "",
            "Dynamique", "#TikTok #IA #Marketing", "", "",
        ],
        # 3) Facebook — vidéo (formation)
        [
            "VID_FB_003", "formation", "video", "Facebook", 30,
            "Formation Management Commercial", "Difficulté à structurer vos équipes commerciales.",
            "Apprenez les méthodologies modernes de pilotage commercial.",
            "Boostez vos performances de vente en 30 jours.", "Inscrivez-vous maintenant.",
            "2026-09-09",
            "", "", "", "", "Gestion/Management", "Pr. Ibrahim Moukouop Nguena",
            "", "", "",
            "", "", "", "", "", "", "", "",
            "Inspirant", "#Formation #Management #Ventes", "", "",
        ],
        # 4) LinkedIn — message (branding_projet)
        [
            "MSG_LI_004", "branding_projet", "message_linkedin", "LinkedIn", "",
            "Projet Nexus++", "Délais de transit douanier excessivement longs.",
            "Déploiement d'une solution de suivi digitalisée et sécurisée.",
            "Accélération du transit et sécurisation des recettes.", "Contactez-nous pour échanger.",
            "2026-09-09",
            "", "", "", "", "", "",
            "Megasoft", "Digitaliser les processus critiques des grandes organisations.",
            "Expertise en gestion des risques et sécurité.", "", "", "",
            "Nexus++", "Douane camerounaise",
            "Délais de transit de 90 jours.", "Délais réduits à 7 jours.",
            "", "",
            "Pro", "#TransformationDigitale #Douanes #SuccessStory", "", "développé",
        ],
    ]

    for r in rows:
        ws.append(r)

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    for col_idx in range(1, len(columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    out = "/home/delta/Stage/projet/CamerFlow/CamerFlowVideo/test_pipeline_video.xlsx"
    wb.save(out)
    print(f"OK -> {out} ({len(rows)} lignes)")

if __name__ == "__main__":
    build()
