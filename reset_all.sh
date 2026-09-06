#!/bin/bash

# Script de réinitialisation complète de CamerFlow
# Vide la base de données, les fichiers, et le stockage MinIO

set -e  # Arrêter en cas d'erreur

echo "🔥 =========================================="
echo "🔥 RÉINITIALISATION COMPLÈTE DE CAMERFLOW"
echo "🔥 =========================================="
echo ""

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Confirmation
echo -e "${YELLOW}⚠️  ATTENTION : Cette action va supprimer :${NC}"
echo "   - Toutes les données de la base MySQL"
echo "   - Tous les fichiers uploadés (Backend/uploads, Backend/media)"
echo "   - Tous les fichiers temporaires"
echo "   - Tous les fichiers dans MinIO (bucket camerflowvideo)"
echo ""
read -p "Êtes-vous sûr de vouloir continuer ? (tapez 'OUI' pour confirmer) : " confirmation

if [ "$confirmation" != "OUI" ]; then
    echo -e "${RED}❌ Annulé par l'utilisateur${NC}"
    exit 1
fi

echo ""
echo -e "${BLUE}📦 Étape 1/4 : Nettoyage de la base de données MySQL${NC}"
cd Backend
source .venv/bin/activate
python scripts/reset_database.py
deactivate
cd ..
echo -e "${GREEN}✅ Base de données vidée${NC}"
echo ""

echo -e "${BLUE}📦 Étape 2/4 : Nettoyage des fichiers Backend${NC}"
cd Backend
rm -f tmp*.mp4 test_tiktok_*.mp4 test.db 2>/dev/null || true
find uploads -type f -delete 2>/dev/null || true
find media -type f -delete 2>/dev/null || true
cd ..
echo -e "${GREEN}✅ Fichiers Backend nettoyés${NC}"
echo ""

echo -e "${BLUE}📦 Étape 3/4 : Nettoyage du stockage MinIO${NC}"
# Utiliser mc (MinIO Client) ou l'API pour vider le bucket
# Note: Assurez-vous que mc est installé : https://min.io/docs/minio/linux/reference/minio-mc.html

# Méthode 1 : avec mc (MinIO Client)
if command -v mc &> /dev/null; then
    echo "   Utilisation de mc (MinIO Client)..."
    mc alias set local http://localhost:9000 admin "2500*Darkness" &>/dev/null || true
    mc rm --recursive --force local/camerflowvideo/ 2>/dev/null || true
    echo -e "${GREEN}✅ Bucket MinIO vidé${NC}"
else
    echo -e "${YELLOW}⚠️  mc (MinIO Client) non installé, bucket non nettoyé${NC}"
    echo "   Pour installer mc : brew install minio/stable/mc (macOS)"
    echo "   ou visitez : https://min.io/docs/minio/linux/reference/minio-mc.html"
fi
echo ""

echo -e "${BLUE}📦 Étape 4/4 : Nettoyage du cache .hypothesis (tests)${NC}"
rm -rf .hypothesis Backend/.hypothesis 2>/dev/null || true
echo -e "${GREEN}✅ Cache de tests nettoyé${NC}"
echo ""

echo -e "${GREEN}🎉 =========================================="
echo -e "🎉 RÉINITIALISATION TERMINÉE AVEC SUCCÈS !"
echo -e "🎉 ==========================================${NC}"
echo ""
echo -e "${YELLOW}📝 Prochaines étapes :${NC}"
echo "   1. Ouvrez http://localhost:5173/clear_cache.html dans votre navigateur"
echo "   2. Cliquez sur 'Nettoyer Maintenant' pour vider le cache frontend"
echo "   3. Vous serez redirigé vers la page de login"
echo "   4. Créez un nouveau compte et commencez vos tests"
echo ""
