# CamerFlowVideo - Documentation des Fonctionnalités (Frontend)

Bienvenue dans la documentation complète des fonctionnalités de **CamerFlowVideo** ! Ce document dresse un état des lieux exhaustif de toutes les capacités du Frontend de l'application, classées par modules logiques.

---

## 🔒 1. Authentification & Sécurité
Le système d'authentification est robuste et sécurise l'accès à l'ensemble du système, utilisant des tokens JWT.
- **Inscription / Connexion :** Interface utilisateur épurée et sécurisée permettant aux nouveaux utilisateurs de créer un compte et de se connecter via OAuth2 (Password Grant).
- **Protection des Routes (`ProtectedRoute`) :** Les utilisateurs non-connectés sont automatiquement redirigés vers l'interface de connexion s'ils tentent d'accéder aux parties privées.
- **Intercepteur API :** Chaque requête sortante via Axios injecte automatiquement le jeton JWT.
- **Gestion du Profil et Sécurité :** L'utilisateur peut mettre à jour ses informations de profil (nom, email, description) et modifier son mot de passe en toute sécurité via une fenêtre modale depuis les paramètres de son compte.

---

## 📊 2. Tableau de Bord (Dashboard) & Navigation
Le cœur opérationnel, permettant une vue globale sur l'activité.
- **Sidebar Responsive :** Menu de navigation latéral qui s'adapte à différentes résolutions (jusqu'à 320px). Rétractable, avec icône dédiée pour l'historique et autres accès rapides (Dashboard, Logs, Réglages).
- **Cartes de Métriques (`MetricCard`) :** Résumés chiffrés pour avoir un aperçu rapide de son compte (nombre de vidéos générées, temps moyen de génération, occupation de l'espace de stockage alloué).
- **Liste des Projets (`ProjectsTable`) :** Un tableau riche et interactif pour gérer et suivre les projets.
  - *Statuts colorés :* "Brouillon", "Script validé", "Vidéo générée", "Publié", "Échec".
  - *Actions Rapides :* Ouvre le projet, affiche sa dernière étape d'évolution directement.

---

## 🎬 3. Gestion et Création de Projets
- **Modal de Création Multi-Étapes (`CreateProjectModal`) :** Création intuitive des projets avec détermination du nom.
- **Workflow Stepper (`Stepper`) :** Un composant de progression en barre haut-de-page qui illustre clairement la position actuelle de l'utilisateur dans le cycle de vie du projet (Workspace structuré en 4 étapes clés : Sources, Script, Video, Publication).

---

## 🛠️ 4. Workspace Multi-Étapes (Cycle de vie d'une vidéo)
Le workspace accompagne l'utilisateur pas à pas. Il se divise en 4 grandes séquences logiques :

### Étape 1 : Sources de Contenu (`UnifiedComposer`)
Centralise toutes les matières premières du projet :
- **Documents & Fichiers :** Upload de documents source (`PDF`, `DOCX`, `TXT`).
- **Sources Web :** Extraction de contenu à partir d'URLs (Scraping assisté par le backend).
- **Idées & Textes libres :** Un champ de texte puissant pour spécifier un prompt, une note ou une idée de départ en texte pur.

### Étape 2 : Éditeur de Script assisté par IA (`ScriptEditor`)
Un éditeur extrêmement avancé découpant la création sous forme de scènes :
- **Édition Scène par Scène :** Chaque scène (`SceneCard`) permet de modifier indépendamment la "Narration" (ce que la voix dira) et l'élément "Visuel" (descriptions des images/plans à générer).
- **Commentaires Utlisateur & IA Itérative :** Possibilité d'ajouter des mots-clés ou des "notes au réalisateur" (ex: "rend la narration plus énergique"). L'IA relit le script, prend en compte les notes et génère la révision instantanément.
- **Régénération Complète :** L'utilisateur peut demander un redécoupage total du contenu à l'IA.
- **Design Adaptatif :** Footer contextuel d'options (`ScriptFooter`) s'ajustant dynamiquement (responsive) pour ne pas empiéter sur la sidebar latérale.

### Étape 3 : Rendu et Prévisualisation Vidéo (`VideoPreview`)
Le hub de rendu final et diffusion :
- **Moteurs Multiples :** Support abstrait des IA de génération (JSON2Video formellement testé, Sora en mode simulation/proxy, module "Mock" de test).
- **Streaming S3 (MinIO) Hautes-Performances :** Diffusion fluide et immédiate des vidéos directement depuis le bucket S3 local via la génération persistante de liens pré-signés pour d'excellentes performances.
- **Proxy Sora de Secours (Fallback) :** En cas d'indisponibilité du CDN MinIO, la vidéo est re-routée via le Proxy Sora du backend.
- **Génération & Statuts :** Interface interactive de chargement de la vidéo avec indicateur visuel.

### Étape 4 : Publication Multi-Plateforme (`PublicationManager`)
Gère la distribution automatique de la vidéo post-rendu :
- **Connecteurs Sociaux OAuth :** Intégration à **YouTube** (Data API), **LinkedIn** (Share) et **TikTok** (Content Posting API).
- **Publication Unifiée :** Formulaire permettant de rentrer les titres, description (hashtags), visibilité de la vidéo, puis de distribuer le contenu en un seul clic sur les différentes plateformes autorisées.
- **Statuts :** Suivi direct de l'état du post (réussite, échec, attente quota).

---

## 🕰️ 5. Historiques & Traçabilité 
Un ensemble de tableaux de suivi pour l'audit complet du cycle d'un projet :

- **Historique des Scripts (`ScriptHistoryTable`) :** Uniquement accessible depuis le gestionnaire de script lui-même, ce tableau conserve chaque version et révision de script générée par l'IA. Les révisions peuvent être consultées, restaurées ou supprimées.
- **Historique des Vidéos (`VideoHistoryTable`) :** Catalogue de toutes les itérations vidéos rendues pour le projet avec date, version, URL et statut.
- **Historique des Publications (`PublicationHistoryTable`) :** Liste les postes sociaux envoyés, fournissant une URL publique le cas échéant et le statut strict des APIs tierces.
- **Analyse des logs Systèmes (`LogsTable`) :** Une vue technique (accessible du Dashboard) listant les logs et événements internes de la plateforme, avec filtrage intelligent par gravité (INFO, WARNING, ERROR) ou étape.

---

## ⚙️ 6. Paramètres de l'Application (`Settings`)
L'interface de configuration pour un ajustement personnalisé :

- **Profil & Identifiants :** Mise à jour et changement de mot de passe.
- **Diagnostic des Services d'API Externes :** Un panneau de "Santé Système" vérifiant la validité et la disponibilité des fournisseurs d'IA configurés au Backend (Sora, JSON2Video, OpenAI GPT, MinIO). Signale les clés API manquantes ou inopérantes en temps réel.
- **Configuration locale de Clés :** Formulaire pour configurer dynamiquement une Clé API en session sans modifier les variables du serveur.
- **Mode Sombre / Clair (`ThemeContext`) :** Basculement dynamique de charte graphique.
- **Internationalisation (`LanguageContext`) :** i18n native (Français / Anglais). Toutes les chaînes hardcodées (tableaux, statuts, historique) s'actualisent sans rafraichissement lors du changement de langue.

---

## 📱 7. Architecture UI & Ergonomie
- **Tailwind CSS v3 :** Utilisation intensive des classes utilitaires, garantissant cohérence et esthétisme.
- **Responsive "Pleine Continuité" :** Navigation compressible adaptée autant pour les formats larges panoramiques (moniteurs 4K) que pour les fenêtres compactes (jusqu'à 320 px de largeur). 
- **Modals Non-Obstructifs & Loaders :** Squelettes visuels (Loaders), Alertes (Toasts) de succès ou d'erreurs pour ne jamais bloquer l'utilisateur de manière indéterminée.
- **Lucide Icons :** Iconographie moderne, propre et standardisée à travers toute l'application.

---
*Ce document sert de référence fonctionnelle "User-Facing" pour l'intégration visuelle.*
