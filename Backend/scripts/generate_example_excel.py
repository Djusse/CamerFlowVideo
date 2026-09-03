import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
import os

def create_example_excel():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pipeline V2"

    columns = [
        # Obligatoires (11)
        "id_video", "type_contenu", "type_publication", "plateforme_cible", "duree_souhaitee",
        "nom_produit", "probleme_resolu", "solution_proposee", "benefice_principal", "appel_action", "date_publication",
        # Optionnelles (21)
        "preuve_chiffree", "temoignage_client", "argument_differenciant", "categorie_produit", "categorie_formation",
        "formateur", "nom_entreprise", "mission", "valeur_ajoutee", "nom_dirigeant", "fonction_dirigeant",
        "parcours_dirigeant", "projet_marquant", "client_projet", "probleme_client", "resultat_obtenu",
        "sujet_educatif", "message_educatif", "ton_souhaite", "hashtags_suggeres", "url_image_illustration", "longueur_message"
    ]

    ws.append(columns)

    rows = [
        [
            "VID_LOG_001", "logiciel", "video", "TikTok", 15,
            "MS Gestion Commerciale", "Perte de temps sur la saisie manuelle des factures et erreurs de gestion.",
            "MS Gestion Commerciale automatise votre facturation et votre suivi de stock.",
            "Réduisez vos coûts administratifs de 30%.", "Demandez une démonstration gratuite.", "2026-09-10",
            "-40% de temps de gestion", "« Un gain de temps inestimable pour notre équipe. »",
            "Plateforme 100% sécurisée et intégrée", "ERP", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
            "Dynamique", "#Logiciel #Gestion #Productivite", "", ""
        ],
        [
            "VID_FOR_002", "formation", "video", "Facebook", 30,
            "Formation Management Commercial", "Difficulté à structurer vos équipes commerciales et booster vos ventes.",
            "Apprenez les méthodologies modernes de pilotage commercial.",
            "Boostez vos performances de vente en 30 jours.", "Inscrivez-vous maintenant.", "2026-09-11",
            "", "", "", "", "Gestion/Management", "Pr. Dr. Ibrahim Moukouop Nguena", "", "", "", "", "", "", "", "", "", "",
            "", "", "Inspirant", "#Formation #Management #Ventes", "", ""
        ],
        [
            "MSG_BRA_003", "branding_projet", "message_linkedin", "LinkedIn", "",
            "Projet Nexus++", "Délais de transit douanier excessivement longs et pertes de recettes.",
            "Déploiement d'une solution de suivi digitalisée et sécurisée.",
            "Accélération du transit et sécurisation des recettes.", "Contactez-nous pour transformer vos processus.", "2026-09-12",
            "", "", "", "", "", "", "Megasoft", "Digitaliser les processus critiques des grandes organisations.",
            "Expertise pointue en gestion des risques et sécurité.", "", "", "", "Nexus++", "Douane camerounaise",
            "Délais de transit de 90 jours et pertes financières.", "Délais réduits à 7 jours et sécurisation de milliards de FCFA.",
            "", "", "Pro", "#TransformationDigitale #Douanes #SuccessStory", "", "développé"
        ],
        [
            "VID_EDU_004", "educatif", "video", "LinkedIn", 60,
            "Bonnes pratiques de sécurité SI", "Risques de cyberattaques et fuites de données en entreprise.",
            "Adopter une politique de gestion des rôles et accès stricte.",
            "Protégez votre entreprise contre 90% des failles courantes.", "Téléchargez notre guide de bonnes pratiques.", "2026-09-13",
            "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
            "La sécurité des données d'entreprise", "Un manquement à la sécurité coûte en moyenne 20% du chiffre d'affaires.",
            "Rassurant", "#Cybersecurite #Entreprise #Protection", "", ""
        ]
    ]

    for r in rows:
        ws.append(r)

    # Style header
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    for col_idx in range(1, len(columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    output_dir = "/home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Documentation"
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "exemple_pipeline_v2.xlsx")
    wb.save(filepath)
    print(f"Generated {filepath} successfully.")

if __name__ == "__main__":
    create_example_excel()
