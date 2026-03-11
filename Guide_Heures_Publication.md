# 🕐 Guide des Heures de Publication Automatique

## 📋 Nouvelles fonctionnalités

Le système supporte maintenant les **heures de publication personnalisées** !

---

## 📅 Formats supportés

### **Avec heure précise**
```
2026-03-15 14:30    → Publication le 15 mars 2026 à 14h30
2026-03-15 09:00    → Publication le 15 mars 2026 à 09h00
2026-03-15 18:45    → Publication le 15 mars 2026 à 18h45
```

### **Format 24h**
```
2026-03-15 14:30
2026-03-15 09:00:00
2026-03-15T14:30
2026-03-15T09:00:00
```

### **Formats acceptés**
- `YYYY-MM-DD HH:MM`  → 2026-03-15 14:30
- `DD/MM/YYYY HH:MM` → 15/03/2026 14:30
- `MM/DD/YYYY HH:MM` → 03/15/2026 14:30
- `DD-MM-YYYY HH:MM` → 15-03-2026 14:30
- `ISO complet`        → 2026-03-15T14:30:00

---

## 📊 Exemples concrets

| Script | Date Publication | Titre | Plateforme | Résultat |
|---------|------------------|---------|------------|-----------|
| "Texte matin" | 2026-03-15 08:00 | "Vidéo matin" | "linkedin" | 📅 Publié à 8h00 |
| "Texte midi" | 2026-03-15 12:30 | "Vidéo midi" | "youtube" | 📅 Publié à 12h30 |
| "Texte soir" | 2026-03-15 18:45 | "Vidéo soir" | "tiktok" | 📅 Publié à 18h45 |
| "Texte nuit" | 2026-03-15 23:00 | "Vidéo nuit" | "linkedin" | 📅 Publié à 23h00 |
| "Texte rapide" | 2026-03-15 | "Vidéo rapide" | "youtube" | ⚡ Immédiat (dès que prêt) |

---

## 🎯 Stratégies recommandées

### **🌅 Matin (8h-10h)**
- **Avantages** : Grande visibilité, pics de trafic du matin
- **Idéal pour** : Contenu professionnel, actualités

### **🌞 Midi (12h-14h)**  
- **Avantages** : Pause déjeuner, forte activité
- **Idéal pour** : Contenu léger, divertissant

### **🌆 Soir (18h-21h)**
- **Avantages** : Pics de trafic du soir, grand public
- **Idéal pour** : Contenu viral, divertissement

### **🌃 Nuit (22h-02h)**
- **Avantages** : Concurrence réduite, public international
- **Idéal pour** : Contenu evergreen, mondial

---

## ⚙️ Configuration dans Google Sheets

### **Structure des colonnes**
```
| A          | B                    | C        | D          | E
|------------|----------------------|----------|------------|-----
| script     | date_publication      | titre    | plateforme | format
```

### **Exemples de remplissage**
```
| Texte du script | 2026-03-15 14:30 | Ma vidéo | youtube | LANDSCAPE_HD
| Autre texte     | 2026-03-15 09:00 | Vidéo 2 | linkedin | PORTRAIT_HD
| Texte 3        |                      | Vidéo 3 | tiktok | SQUARE_HD
```

---

## 🔄 Compatibilité ascendante

Le système reste **100% compatible** avec l'ancien format :

- ✅ `2026-03-15` (date seule) → Publication à minuit
- ✅ Cellule vide → Publication immédiate
- ✅ Nouveaux formats avec heures → Publication personnalisée

---

## 🚀 Mise à jour

Le système a été mis à jour automatiquement. Redémarrez le backend :

```bash
docker-compose restart backend
```

Les nouvelles heures de publication sont maintenant actives ! 🎉

---

## 💡 Conseils pro

1. **Étalez les publications** : Évitez de publier tout à la même heure
2. **Adaptez au public** : Publiez quand votre audience est la plus active
3. **Testez différents créneaux** : Chaque plateforme a ses pics d'activité
4. **Utilise le planning** : Anticipez les événements spéciaux

---

*Documentation mise à jour le 10/03/2026*
