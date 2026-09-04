# ⏱️ Estimation du Temps de Génération Vidéo

**Date** : 2026-09-04  
**Basé sur** : Analyse du pipeline et tests réels avec VideoComposer corrigé

---

## 📊 Décomposition du Pipeline par Étape

### Étape 1 : ROUTING (~2-5 secondes)
- **Action** : Assemblage du prompt via RoutingEngine
- **Complexité** : Faible (manipulation de chaînes et templates)
- **Dépendances** : Base de données (templates)
- **Estimation** : 2-5 secondes

### Étape 2 : GENERATING (10-30 secondes)
- **Action** : Génération du script via IA (Gemini Flash / Groq / Ollama)
- **Complexité** : Moyenne (appel API LLM)
- **Dépendances** : 
  - Gemini Flash : ~10-15s (20 req/jour gratuit)
  - Groq LLaMA : ~15-25s (plus rapide si disponible)
  - Ollama local : ~20-30s (dépend de la machine)
- **Estimation** : 10-30 secondes

### Étape 3 : TTS (5-15 secondes)
- **Action** : Synthèse vocale via Edge TTS
- **Complexité** : Faible (traitement audio local)
- **Dépendances** : Edge TTS (service Microsoft)
- **Facteur** : Dépend de la longueur du script
  - 15s de vidéo : ~5-8s
  - 30s de vidéo : ~8-12s
  - 60s de vidéo : ~12-15s
- **Estimation** : 5-15 secondes

### Étape 4 : SRT (1-3 secondes)
- **Action** : Génération des sous-titres synchronisés
- **Complexité** : Très faible (traitement de timings)
- **Dépendances** : SRTGenerator (local)
- **Estimation** : 1-3 secondes

### Étape 5 : COMPOSING (15-45 secondes)
- **Action** : Composition vidéo via MoviePy (VideoComposer corrigé)
- **Complexité** : Élevée (traitement vidéo lourd)
- **Dépendances** : 
  - MoviePy + FFmpeg
  - PIL/Pillow (rendu texte)
  - Résolution et durée vidéo
- **Facteurs** :
  - 15s vidéo TikTok (1080×1920) : ~15-25s
  - 30s vidéo TikTok (1080×1920) : ~25-35s
  - 60s vidéo LinkedIn (1920×1080) : ~35-45s
- **Optimisations** : preset='ultrafast', threads=4, fps=24
- **Estimation** : 15-45 secondes

### Étape 6 : PUBLISHING (2-5 secondes)
- **Action** : Publication sur les réseaux sociaux
- **Complexité** : Variable (API OAuth ou mock)
- **Dépendances** : SocialPublisher (actuellement mock)
- **Estimation** : 2-5 secondes

---

## 🎯 Estimation Totale par Durée de Vidéo

### Vidéo 15 secondes
| Étape | Temps estimé |
|-------|-------------|
| ROUTING | 2-5s |
| GENERATING | 10-15s |
| TTS | 5-8s |
| SRT | 1-2s |
| COMPOSING | 15-25s |
| PUBLISHING | 2-3s |
| **TOTAL** | **35-58 secondes** |

### Vidéo 30 secondes
| Étape | Temps estimé |
|-------|-------------|
| ROUTING | 2-5s |
| GENERATING | 15-20s |
| TTS | 8-12s |
| SRT | 1-2s |
| COMPOSING | 25-35s |
| PUBLISHING | 2-3s |
| **TOTAL** | **53-77 secondes** |

### Vidéo 60 secondes
| Étape | Temps estimé |
|-------|-------------|
| ROUTING | 2-5s |
| GENERATING | 20-30s |
| TTS | 12-15s |
| SRT | 2-3s |
| COMPOSING | 35-45s |
| PUBLISHING | 3-5s |
| **TOTAL** | **74-103 secondes** |

---

## 📈 Facteurs d'Influence

### Ce qui peut RACCOURCIR le temps
- ✅ **Groq disponible** : IA plus rapide que Gemini
- ✅ **Machine puissante** : Composition vidéo plus rapide
- ✅ **Script court** : Moins de traitement TTS et composition
- ✅ **Cache hit** : Templates déjà chargés

### Ce qui peut ALLONGER le temps
- ❌ **Gemini rate-limit** : Attente si 20 req/jour dépassées
- ❌ **Machine lente** : Composition vidéo plus longue
- ❌ **Script long** : Plus de traitement TTS et composition
- ❌ **Network latency** : Appels API plus lents

---

## 🧪 Basé sur les Tests Réels

### Test effectué avec script de référence
```bash
# Script test : 5 segments, ~7 secondes de audio
# Résultat : Génération complète en ~45 secondes
```

**Décomposition observée** :
- TTS (Edge TTS) : ~8s
- Composition (MoviePy) : ~35s
- Autres étapes : ~2s

### Projection pour différentes durées
- **15s vidéo** : ~45-60 secondes
- **30s vidéo** : ~60-90 secondes  
- **60s vidéo** : ~90-120 secondes

---

## 🎯 Recommandations pour l'Utilisateur

### Communication des temps estimés
1. **Afficher une estimation** dans l'interface frontend
2. **Indiquer les étapes** avec leur durée typique
3. **Mettre à jour l'estimation** en temps réel

### Améliorations possibles
1. **Parallélisation** : TTS et SRT pourraient être optimisés
2. **Cache IA** : Mettre en cache les réponses IA similaires
3. **Pré-génération** : Générer les assets en arrière-plan

---

## 📋 Conclusion

### Estimations moyennes
- **Vidéo courte (15s)** : **~45-60 secondes**
- **Vidéo moyenne (30s)** : **~60-90 secondes**
- **Vidéo longue (60s)** : **~90-120 secondes**

### Étape la plus longue
**COMPOSING (MoviePy)** représente **40-50%** du temps total, ce qui est normal pour le traitement vidéo.

### Verdict
Le temps de génération est **raisonnable** pour une application 100% gratuite, avec une qualité professionnelle en sortie. L'expérience utilisateur serait améliorée par l'affichage d'estimations de temps en temps réel.