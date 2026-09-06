#!/bin/bash

# Script de Test des Corrections Vidéo
# =====================================

echo "🧪 Tests des Corrections Vidéo CamerFlow"
echo "========================================"
echo ""

# Couleurs
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Compteurs
PASSED=0
FAILED=0

# Fonction de test
test_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ PASS${NC}: $2"
        ((PASSED++))
    else
        echo -e "${RED}❌ FAIL${NC}: $2"
        ((FAILED++))
    fi
}

echo "📦 1. Vérification des fichiers modifiés"
echo "========================================="

# Backend
if [ -f "Backend/app/services/pipeline_orchestrator.py" ]; then
    if grep -q "Script validé récupéré" Backend/app/services/pipeline_orchestrator.py; then
        test_result 0 "pipeline_orchestrator.py contient les corrections"
    else
        test_result 1 "pipeline_orchestrator.py manque les corrections"
    fi
else
    test_result 1 "pipeline_orchestrator.py introuvable"
fi

if [ -f "Backend/app/services/video_composer.py" ]; then
    if grep -q "PLATFORM_FORMATS" Backend/app/services/video_composer.py; then
        test_result 0 "video_composer.py contient PLATFORM_FORMATS"
    else
        test_result 1 "video_composer.py manque PLATFORM_FORMATS"
    fi
else
    test_result 1 "video_composer.py introuvable"
fi

if [ -f "Backend/app/services/srt_generator.py" ]; then
    if grep -q "MIN_SUBTITLE_DURATION_MS" Backend/app/services/srt_generator.py; then
        test_result 0 "srt_generator.py contient MIN_SUBTITLE_DURATION_MS"
    else
        test_result 1 "srt_generator.py manque MIN_SUBTITLE_DURATION_MS"
    fi
else
    test_result 1 "srt_generator.py introuvable"
fi

# Frontend
if [ -f "Frontend/src/pages/ProjectTermsValidation.tsx" ]; then
    if grep -q "Étape suivante : Script" Frontend/src/pages/ProjectTermsValidation.tsx; then
        test_result 0 "ProjectTermsValidation.tsx contient boutons navigation"
    else
        test_result 1 "ProjectTermsValidation.tsx manque boutons navigation"
    fi
else
    test_result 1 "ProjectTermsValidation.tsx introuvable"
fi

if [ -f "Frontend/src/components/project/VideoPreview/VideoPreview.tsx" ]; then
    if grep -q "type_publication" Frontend/src/components/project/VideoPreview/VideoPreview.tsx; then
        test_result 0 "VideoPreview.tsx utilise type_publication"
    else
        test_result 1 "VideoPreview.tsx n'utilise pas type_publication"
    fi
else
    test_result 1 "VideoPreview.tsx introuvable"
fi

echo ""
echo "🔍 2. Vérification syntaxe Python"
echo "=================================="

cd Backend 2>/dev/null
if command -v python3 &> /dev/null; then
    if python3 -m py_compile app/services/pipeline_orchestrator.py 2>/dev/null; then
        test_result 0 "pipeline_orchestrator.py syntaxe valide"
    else
        test_result 1 "pipeline_orchestrator.py erreur syntaxe"
    fi
    
    if python3 -m py_compile app/services/video_composer.py 2>/dev/null; then
        test_result 0 "video_composer.py syntaxe valide"
    else
        test_result 1 "video_composer.py erreur syntaxe"
    fi
    
    if python3 -m py_compile app/services/srt_generator.py 2>/dev/null; then
        test_result 0 "srt_generator.py syntaxe valide"
    else
        test_result 1 "srt_generator.py erreur syntaxe"
    fi
else
    echo -e "${YELLOW}⚠️ SKIP${NC}: Python3 non installé, vérification syntaxe ignorée"
fi
cd .. 2>/dev/null

echo ""
echo "📊 Résumé des Tests"
echo "==================="
echo -e "${GREEN}Réussis : $PASSED${NC}"
echo -e "${RED}Échoués  : $FAILED${NC}"
echo ""

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}✅ Tous les tests sont passés !${NC}"
    echo ""
    echo "🚀 Prochaines étapes :"
    echo "  1. Redémarrer le backend : cd Backend && source .venv/bin/activate && uvicorn app.main:app --reload"
    echo "  2. Redémarrer le frontend : cd Frontend && npm run dev"
    echo "  3. Tester le workflow complet dans l'interface"
    exit 0
else
    echo -e "${RED}❌ Certains tests ont échoué${NC}"
    echo ""
    echo "🔧 Actions recommandées :"
    echo "  1. Vérifier que tous les fichiers ont été modifiés"
    echo "  2. Relire les documents de correction"
    echo "  3. Appliquer les modifications manquantes"
    exit 1
fi
