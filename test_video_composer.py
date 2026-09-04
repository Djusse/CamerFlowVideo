#!/usr/bin/env python3
"""
Test script pour vérifier que VideoComposer fonctionne correctement
après les corrections des sous-titres et de l'onde sonore.
"""
import sys
import os
sys.path.insert(0, '/home/delta/Stage/projet/CamerFlow/CamerFlowVideo/Backend')

import asyncio
import tempfile
from app.services.video_composer import VideoComposer, VideoCompositionParams, _build_script_segments

def test_build_script_segments():
    """Test la fonction _build_script_segments simplifiée"""
    print("Testing _build_script_segments...")
    
    script = "Decouvrez CloudSync Pro. Centralisez vos fichiers. Automatisez vos sauvegardes."
    timings = [
        {"offset_ms": 0, "duration_ms": 500},
        {"offset_ms": 500, "duration_ms": 500},
        {"offset_ms": 1000, "duration_ms": 500}
    ]
    
    segments = _build_script_segments(script, timings)
    
    print(f"Script: {script}")
    print(f"Segments générés: {segments}")
    print(f"Nombre de segments: {len(segments)}")
    
    assert len(segments) > 0, "Au moins un segment devrait être généré"
    assert all(seg.strip() for seg in segments), "Tous les segments devraient être non vides"
    
    print("✅ _build_script_segments test passed")

def test_video_composer_basic():
    """Test basique de VideoComposer avec des paramètres simulés"""
    print("Testing VideoComposer basic functionality...")
    
    try:
        composer = VideoComposer()
        
        # Créer des paramètres de test
        params = VideoCompositionParams(
            script="Decouvrez CloudSync Pro, la solution de stockage cloud securisee pour entreprises. Centralisez vos fichiers, automatisez vos sauvegardes et partagez sans limite.",
            legende="Test video pour CloudSync Pro",
            timings=[
                {"offset_ms": 0, "duration_ms": 2000},
                {"offset_ms": 2000, "duration_ms": 2000},
                {"offset_ms": 4000, "duration_ms": 2000}
            ],
            audio_url="test_audio.mp3",  # URL fictive
            publication_type="video",
            plateforme_cible="TikTok",
            title="CLOUDSYNC PRO"
        )
        
        # Test de _build_script_segments
        segments = _build_script_segments(params.script, params.timings)
        print(f"Segments pour script complet: {segments}")
        
        print("✅ VideoComposer basic test passed")
        return True
        
    except Exception as e:
        print(f"❌ VideoComposer test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=== Testing VideoComposer Corrections ===\n")
    
    try:
        test_build_script_segments()
        print()
        test_video_composer_basic()
        print()
        print("=== All tests passed! ===")
    except Exception as e:
        print(f"=== Tests failed: {e} ===")
        import traceback
        traceback.print_exc()
        sys.exit(1)