import React, { createContext, useContext, useState, type ReactNode } from 'react';

// Types pour les langues
export type Language = 'fr' | 'en';

// Interface pour les traductions
interface TranslationBundle {
  // Navigation
  'nav.dashboard': string;
  'nav.projects': string;
  'nav.logs': string;
  'nav.settings': string;
  'nav.toggleCollapse': string;
  'nav.toggleExpand': string;
  'nav.history': string;

  // Journaux (Logs)
  'logs.title': string;
  'logs.monitoring': string;
  'logs.refresh': string;
  'logs.operational': string;
  'logs.incidents': string;
  'logs.subtitle': string;
  'logs.errorFetching': string;
  'logs.noServices': string;
  'logs.serviceOperational': string;
  'logs.serviceDegraded': string;
  'logs.serviceDown': string;
  'logs.lastCheck': string;
  'logs.unknownStatus': string;

  // Table des logs
  'logs.table.date': string;
  'logs.table.project': string;
  'logs.table.step': string;
  'logs.table.type': string;
  'logs.table.severity': string;
  'logs.table.message': string;
  'logs.table.noIncidents': string;
  'logs.table.searchPlaceholder': string;
  'logs.table.export': string;
  'logs.table.retry': string;
  'logs.table.errorLoading': string;
  'logs.table.filter.severity': string;
  'logs.table.filter.step': string;
  'logs.table.filter.all': string;
  'logs.table.severity.info': string;
  'logs.table.severity.warning': string;
  'logs.table.severity.error': string;
  'logs.table.severity.critical': string;
  'logs.table.step.all': string;
  'logs.table.step.scripting': string;
  'logs.table.step.vocal': string;
  'logs.table.step.editing': string;
  'logs.table.step.publishing': string;
  'logs.table.pagination.info': string;
  'logs.table.pagination.incidents': string;

  // Tableau de bord (Dashboard)
  'dashboard.title': string;
  'dashboard.subtitle': string;
  'dashboard.newProject': string;
  'dashboard.searchPlaceholder': string;
  'dashboard.allProjects': string;
  'dashboard.sections.recentProjects': string;
  'dashboard.sections.statistics': string;
  'dashboard.metrics.linkedinMessagesGenerated': string;
  'dashboard.metrics.linkedinMessagesGenerated.desc': string;
  'dashboard.metrics.videosGenerated': string;
  'dashboard.metrics.videosGenerated.desc': string;
  'dashboard.metrics.mediaPublished': string;
  'dashboard.metrics.mediaPublished.desc': string;
  'dashboard.metrics.mediaScheduled': string;
  'dashboard.metrics.mediaScheduled.desc': string;
  'dashboard.metrics.scriptsGenerated': string;
  'dashboard.metrics.scriptsGenerated.desc': string;
  'dashboard.metrics.avgTargetDuration': string;
  'dashboard.metrics.avgTargetDuration.desc': string;
  'dashboard.metrics.publicationsPublished': string;
  'dashboard.metrics.publicationsPublished.desc': string;
  'dashboard.metrics.publicationsFailed': string;
  'dashboard.metrics.publicationsFailed.desc': string;
  'dashboard.metrics.publicationsScheduled': string;
  'dashboard.metrics.publicationsScheduled.desc': string;
  'dashboard.metrics.successRate': string;
  'dashboard.metrics.successRate.desc': string;
  'dashboard.metrics.storageUsed': string;
  'dashboard.metrics.storageUsed.desc': string;

  // Projets
  'projects.name': string;
  'projects.searchPlaceholder': string;
  'projects.status': string;
  'projects.created': string;
  'projects.progress': string;
  'projects.userId': string;
  'projects.platforms': string;
  'projects.actions': string;
  'projects.delete': string;
  'projects.edit': string;
  'projects.duplicate': string;
  'projects.export': string;
  'projects.tabs.all': string;
  'projects.tabs.drafts': string;
  'projects.tabs.inProgress': string;
  'projects.tabs.completed': string;
  'projects.status.draft': string;
  'projects.status.scriptValidated': string;
  'projects.status.videoReady': string;
  'projects.status.published': string;
  'projects.status.failed': string;
  'projects.actions.copySuffix': string;
  'projects.empty.noResults': string;
  'projects.empty.searchNoResults': string;
  'projects.empty.cta': string;
  'projects.filter.statusTitle': string;
  'projects.filter.allStatuses': string;
  'projects.pagination.prev': string;
  'projects.pagination.next': string;
  'projects.pagination.info': string;
  'projects.pagination.results': string;
  'projects.pagination.page': string;
  'projects.modal.edit.title': string;
  'projects.modal.delete.title': string;
  'projects.modal.delete.warning': string;
  'projects.modal.platform.title': string;
  'projects.modal.platform.description': string;
  'projects.modal.platform.singleHint': string;
  'projects.platforms.tiktok.title': string;
  'projects.platforms.tiktok.desc': string;
  'projects.platforms.youtube.title': string;
  'projects.platforms.youtube.desc': string;
  'projects.platforms.linkedin.title': string;
  'projects.platforms.linkedin.desc': string;
  'projects.platforms.facebook.title': string;
  'projects.platforms.facebook.desc': string;
  'projects.actions.platform': string;
  // Historique des scripts
  'history.title': string;
  'history.searchPlaceholder': string;
  'history.filter.allStatuses': string;
  'history.filter.validated': string;
  'history.filter.draft': string;
  'history.filter.review': string;
  'history.table.project': string;
  'history.table.status': string;
  'history.table.lastMod': string;
  'history.table.author': string;
  'history.table.actions': string;
  'history.empty.noResults': string;
  'history.empty.searchNoResults': string;
  'history.pagination.info': string;
  'history.pagination.results': string;
  'history.confirmDelete': string;

  // Paramètres
  'settings.title': string;
  'settings.description': string;
  'settings.profile': string;
  'settings.appearance': string;
  'settings.language': string;
  'settings.savePreferences': string;
  'settings.notifications': string;
  'settings.emailNotifications': string;
  'settings.errorAlerts': string;
  'settings.appearance.theme': string;
  'settings.appearance.colors': string;
  'settings.appearance.primary': string;
  'settings.appearance.secondary': string;
  'settings.data.export': string;
  'settings.data.exportDesc': string;
  'settings.security.title': string;
  'settings.security.password': string;
  'settings.security.twoFactor': string;
  'settings.security.sessions': string;
  'settings.security.oldPassword': string;
  'settings.security.newPassword': string;
  'settings.security.confirmPassword': string;
  'settings.messages.securitySuccess': string;
  'settings.services.title': string;
  'settings.services.config': string;
  'settings.services.notConfigured': string;
  'settings.services.apiKey': string;
  'settings.services.lastVerified': string;
  'settings.services.never': string;
  'settings.video.format': string;
  'settings.video.outro': string;
  'settings.video.outroDesc': string;
  'settings.video.outroPlaceholder': string;
  'settings.video.outroUrl': string;
  'settings.video.vertical': string;
  'settings.video.horizontal': string;
  'settings.messages.profileSuccess': string;
  'settings.messages.profileError': string;
  'settings.messages.preferencesSuccess': string;
  'settings.messages.preferencesError': string;
  'settings.messages.securitySoon': string;
  'settings.placeholders.name': string;
  'settings.placeholders.bio': string;
  'settings.placeholders.email': string;
  'settings.profile.bioDesc': string;
  'settings.appearance.removeLogo': string;
  'settings.configLabel': string;

  // Authentification
  'auth.login': string;
  'auth.register': string;
  'auth.email': string;
  'auth.name': string;
  'auth.bio': string;
  'auth.password': string;
  'auth.signIn': string;
  'auth.signUp': string;
  'auth.logout': string;
  'auth.userPlaceholder': string;
  'auth.passwordsDoNotMatch': string;
  'auth.passwordTooShort': string;

  // Commun
  'common.loading': string;
  'common.error': string;
  'common.success': string;
  'common.save': string;
  'common.cancel': string;
  'common.delete': string;
  'common.edit': string;
  'common.search': string;
  'common.filter': string;
  'common.duplicate': string;
  'common.back': string;
  'common.next': string;
  'projects.modal.create.title': string;
  'projects.modal.create.nameLabel': string;
  'projects.modal.create.namePlaceholder': string;
  'projects.modal.create.descLabel': string;
  'projects.modal.create.descOptional': string;
  'projects.modal.create.descPlaceholder': string;
  'projects.modal.create.submit': string;
  'projects.modal.create.submitting': string;
  'projects.modal.create.error.nameRequired': string;
  'projects.modal.create.error.platformRequired': string;
  'projects.modal.create.error.generic': string;
  'projects.loading': string;
  'projects.errorLoading': string;
  'projects.checkBackend': string;
  'common.retry': string;
  'common.clearSearch': string;
  'projects.create.step.ingestion': string;
  'projects.create.step.script': string;
  'projects.create.step.message': string;
  'projects.create.step.video': string;
  'projects.create.step.publication': string;
  'projects.create.source.title': string;
  'projects.create.source.upload.title': string;
  'projects.create.source.upload.desc': string;
  'projects.create.source.url.label': string;
  'projects.create.source.url.placeholder': string;
  'projects.create.source.idea.label': string;
  'projects.create.source.idea.placeholder': string;
  'projects.create.config.title': string;
  'projects.create.config.platforms': string;
  'projects.create.config.duration': string;
  'projects.create.config.style': string;
  'projects.create.config.objective': string;
  'projects.create.config.format': string;
  'projects.create.config.format.landscape': string;
  'projects.create.config.format.portrait': string;
  'projects.create.footer.button': string;

  // Nouveaux ajouts : Video History
  'videoHistory.searchPlaceholder': string;
  'videoHistory.filter.allStatuses': string;
  'videoHistory.filter.ready': string;
  'videoHistory.filter.processing': string;
  'videoHistory.filter.pending': string;
  'videoHistory.filter.failed': string;
  'videoHistory.table.video': string;
  'videoHistory.table.duration': string;
  'videoHistory.table.format': string;
  'videoHistory.table.quality': string;
  'videoHistory.table.status': string;
  'videoHistory.table.actions': string;
  'videoHistory.empty.noResults': string;
  'videoHistory.format.landscape': string;
  'videoHistory.format.portrait': string;
  'videoHistory.format.square': string;
  'videoHistory.time.justNow': string;
  'videoHistory.toast.retrySuccess': string;
  'videoHistory.toast.retryError': string;
  'videoHistory.toast.deleteSuccess': string;
  'videoHistory.toast.deleteError': string;
  'videoHistory.modal.delete.title': string;
  'videoHistory.modal.delete.warning': string;
  'videoHistory.actions.view': string;
  'videoHistory.actions.download': string;
  'videoHistory.actions.retry': string;

  // Nouveaux ajouts : Publication History
  'pubHistory.searchPlaceholder': string;
  'pubHistory.filter.all': string;
  'pubHistory.status.scheduled': string;
  'pubHistory.status.published': string;
  'pubHistory.status.failed': string;
  'pubHistory.table.project': string;
  'pubHistory.table.platforms': string;
  'pubHistory.table.status': string;
  'pubHistory.table.date': string;
  'pubHistory.table.engagement': string;
  'pubHistory.empty.noResults': string;
  'pubHistory.date.now': string;
  'pubHistory.date.tomorrow': string;
  'pubHistory.date.today': string;
  'pubHistory.project.untitled': string;
  'pubHistory.project.noDescription': string;

  // Nouveaux ajouts : Composer
  'composer.errorUpload': string;
  'composer.errorSend': string;
  'composer.addFiles': string;
  'composer.idea': string;
  'composer.attach': string;
  'composer.disclaimer': string;
}

export type TranslationKey = keyof TranslationBundle;

const translations: Record<Language, TranslationBundle> = {
  fr: {
    'nav.dashboard': 'Tableau de bord',
    'nav.projects': 'Projets',
    'nav.logs': 'Logs',
    'nav.settings': 'Paramètres',
    'nav.toggleCollapse': 'Réduire',
    'nav.toggleExpand': 'Développer',
    'nav.history': 'Historique',
    'logs.title': 'Logs & Monitoring',
    'logs.monitoring': 'Monitoring',
    'logs.refresh': 'Actualiser',
    'logs.operational': 'Système opérationnel',
    'logs.incidents': 'Incidents détectés',
    'logs.subtitle': 'Suivi des erreurs et état des services',
    'logs.errorFetching': 'Erreur lors de la récupération du statut des services.',
    'logs.noServices': 'Aucun service externe configuré',
    'logs.serviceOperational': 'Opérationnel',
    'logs.serviceDegraded': 'Dégradé',
    'logs.serviceDown': 'Hors service',
    'logs.lastCheck': 'Dernière vérif',
    'logs.unknownStatus': 'Statut inconnu',
    'logs.table.date': 'Date',
    'logs.table.project': 'Projet',
    'logs.table.step': 'Étape',
    'logs.table.type': "Type d'erreur",
    'logs.table.severity': 'Criticité',
    'logs.table.message': 'Message',
    'logs.table.noIncidents': 'Aucun incident trouvé',
    'logs.table.searchPlaceholder': 'Rechercher par message ou projet...',
    'logs.table.export': 'Exporter Logs',
    'logs.table.retry': 'Réessayer',
    'logs.table.errorLoading': 'Impossible de charger les logs.',
    'logs.table.filter.severity': 'Criticité',
    'logs.table.filter.step': 'Étape du workflow',
    'logs.table.filter.all': 'Tous',
    'logs.table.severity.info': 'INFO',
    'logs.table.severity.warning': 'ATTENTION',
    'logs.table.severity.error': 'ERREUR',
    'logs.table.severity.critical': 'CRITIQUE',
    'logs.table.step.all': 'Toutes',
    'logs.table.step.scripting': 'Scripting',
    'logs.table.step.vocal': 'Vocal',
    'logs.table.step.editing': 'Montage',
    'logs.table.step.publishing': 'Publication',
    'logs.table.pagination.info': 'Affichage de {start} à {end} sur {total}',
    'logs.table.pagination.incidents': 'incidents',
    'dashboard.title': 'Tableau de bord',
    'dashboard.subtitle': 'Aperçu de vos projets',
    'dashboard.newProject': 'Nouveau Projet',
    'dashboard.searchPlaceholder': 'Rechercher des projets...',
    'dashboard.allProjects': 'Tous les projets',
    'dashboard.sections.recentProjects': 'Projets récents',
    'dashboard.sections.statistics': 'Statistiques',
    'dashboard.metrics.linkedinMessagesGenerated': 'Messages LinkedIn générés',
    'dashboard.metrics.linkedinMessagesGenerated.desc': 'Messages créés pour LinkedIn',
    'dashboard.metrics.videosGenerated': 'Vidéos générées',
    'dashboard.metrics.videosGenerated.desc': 'Toutes les vidéos créées, quel que soit le parcours',
    'dashboard.metrics.mediaPublished': 'Médias publiés',
    'dashboard.metrics.mediaPublished.desc': 'Vidéos et messages diffusés sur les réseaux',
    'dashboard.metrics.mediaScheduled': 'Médias programmés',
    'dashboard.metrics.mediaScheduled.desc': 'Vidéos et messages planifiés pour une diffusion ultérieure',
    'dashboard.metrics.scriptsGenerated': 'Scripts générés',
    'dashboard.metrics.scriptsGenerated.desc': 'Toutes versions confondues',
    'dashboard.metrics.avgTargetDuration': 'Durée cible moyenne',
    'dashboard.metrics.avgTargetDuration.desc': 'Durée demandée par vidéo',
    'dashboard.metrics.publicationsPublished': 'Publications réussies',
    'dashboard.metrics.publicationsPublished.desc': 'Diffusées avec succès',
    'dashboard.metrics.publicationsFailed': 'Publications échouées',
    'dashboard.metrics.publicationsFailed.desc': 'Erreurs de diffusion',
    'dashboard.metrics.publicationsScheduled': 'Publications planifiées',
    'dashboard.metrics.publicationsScheduled.desc': "En attente d'envoi",
    'dashboard.metrics.successRate': 'Taux de réussite',
    'dashboard.metrics.successRate.desc': 'Publiées / (publiées + échecs)',
    'dashboard.metrics.storageUsed': 'Stockage utilisé',
    'dashboard.metrics.storageUsed.desc': 'Espace occupé par vos vidéos',
    'projects.name': 'Nom du projet',
    'projects.searchPlaceholder': 'Rechercher des projets...',
    'projects.status': 'Statut',
    'projects.created': 'Créé le',
    'projects.progress': 'Progression',
    'projects.userId': 'ID UTILISATEUR',
    'projects.platforms': 'Plateformes',
    'projects.actions': 'Actions',
    'projects.delete': 'Supprimer',
    'projects.edit': 'Modifier',
    'projects.duplicate': 'Dupliquer',
    'projects.export': 'Exporter',
    'projects.tabs.all': 'Tous les projets',
    'projects.tabs.drafts': 'Brouillons',
    'projects.tabs.inProgress': 'En cours',
    'projects.tabs.completed': 'Terminés',
    'projects.status.draft': 'Brouillon',
    'projects.status.scriptValidated': 'Script Validé',
    'projects.status.videoReady': 'Vidéo Prête',
    'projects.status.published': 'Publié',
    'projects.status.failed': 'Échec',
    'projects.actions.copySuffix': '(copie)',
    'projects.empty.noResults': 'Aucun projet trouvé',
    'projects.empty.searchNoResults': 'Aucun projet trouvé pour cette recherche',
    'projects.empty.cta': 'Cliquez sur "Nouveau projet" pour commencer',
    'projects.filter.statusTitle': 'Statut',
    'projects.filter.allStatuses': 'Tous les statuts',
    'projects.pagination.prev': 'Précédent',
    'projects.pagination.next': 'Suivant',
    'projects.pagination.info': 'Affichage de {start} à {end} sur {total}',
    'projects.pagination.results': 'résultats',
    'projects.pagination.page': 'Page',
    'projects.modal.edit.title': 'Modifier le projet',
    'projects.modal.delete.title': 'Supprimer le projet',
    'projects.modal.delete.warning': 'Cette action est irréversible',
    'projects.modal.platform.title': 'Choisir la plateforme',
    'projects.modal.platform.description': 'Sélectionnez la plateforme pour le projet :',
    'projects.modal.platform.singleHint': 'Une seule plateforme cible par projet : les prompts et l\'interface s\'adaptent à ce choix.',
    'projects.platforms.tiktok.title': 'TikTok',
    'projects.platforms.tiktok.desc': 'Courts formats vidéo',
    'projects.platforms.youtube.title': 'YouTube',
    'projects.platforms.youtube.desc': 'Vidéos long format',
    'projects.platforms.linkedin.title': 'LinkedIn',
    'projects.platforms.linkedin.desc': 'Contenu professionnel',
    'projects.platforms.facebook.title': 'Facebook',
    'projects.platforms.facebook.desc': 'Réseau social grand public',
    'projects.actions.platform': 'Choisir la plateforme',
    'history.title': 'Historique des Scripts',
    'history.searchPlaceholder': 'Rechercher un script...',
    'history.filter.allStatuses': 'Tous les statuts',
    'history.filter.validated': 'Validé',
    'history.filter.draft': 'Brouillon',
    'history.filter.review': 'En révision',
    'history.table.project': 'PROJET',
    'history.table.status': 'STATUT',
    'history.table.lastMod': 'DERNIÈRE MODIF.',
    'history.table.author': 'AUTEUR',
    'history.table.actions': 'ACTIONS',
    'history.empty.noResults': 'Aucun script trouvé',
    'history.empty.searchNoResults': 'Aucun script trouvé pour cette recherche',
    'history.pagination.info': 'Affichage de {start} à {end} sur {total}',
    'history.pagination.results': 'résultats',
    'history.confirmDelete': 'Êtes-vous sûr de vouloir supprimer ce script ?',
    'settings.title': 'Paramètres',
    'settings.description': 'Gérez vos préférences et configuration',
    'settings.profile': 'Profil',
    'settings.appearance': 'Apparence',
    'settings.language': 'Langue',
    'settings.savePreferences': 'Sauvegarder les préférences',
    'settings.notifications': 'Préférences',
    'settings.emailNotifications': 'Notifications hebdomadaires par email',
    'settings.errorAlerts': 'Alertes d\'erreur de génération',
    'settings.appearance.theme': 'Thème',
    'settings.appearance.colors': 'Couleurs de la marque',
    'settings.appearance.primary': 'Couleur principale',
    'settings.appearance.secondary': 'Couleur secondaire',
    'settings.data.export': 'Exporter mes données',
    'settings.data.exportDesc': 'Téléchargez une copie de vos paramètres et projets au format JSON.',
    'settings.security.title': 'Sécurité',
    'settings.security.password': 'Changer le mot de passe',
    'settings.security.twoFactor': 'Activer la double authentification (2FA)',
    'settings.security.sessions': 'Gérer les sessions actives',
    'settings.security.oldPassword': 'Ancien mot de passe',
    'settings.security.newPassword': 'Nouveau mot de passe',
    'settings.security.confirmPassword': 'Confirmer le nouveau mot de passe',
    'settings.messages.securitySuccess': 'Mot de passe mis à jour avec succès.',
    'settings.services.title': 'Services API',
    'settings.services.config': 'Configuration des services tiers',
    'settings.services.notConfigured': 'NON CONFIGURÉ',
    'settings.services.apiKey': 'Clé API',
    'settings.services.lastVerified': 'Dernière vérification',
    'settings.services.never': 'Jamais',
    'settings.video.format': 'Format par défaut',
    'settings.video.outro': 'Texte de fin (Outro)',
    'settings.video.outroDesc': 'Ce texte sera affiché à la fin de chaque vidéo générée.',
    'settings.video.outroPlaceholder': 'Merci d\'avoir regardé !',
    'settings.video.outroUrl': 'URL de redirection finale',
    'settings.video.vertical': 'Format Vertical (9:16)',
    'settings.video.horizontal': 'Format Horizontal (16:9)',
    'settings.messages.profileSuccess': 'Profil mis à jour avec succès !',
    'settings.messages.profileError': 'Erreur lors de la mise à jour du profil',
    'settings.messages.preferencesSuccess': 'Préférences sauvegardées avec succès !',
    'settings.messages.preferencesError': 'Erreur lors de la sauvegarde des préférences',
    'settings.messages.securitySoon': 'Fonctionnalité bientôt disponible',
    'settings.placeholders.name': 'Votre nom',
    'settings.placeholders.bio': 'Parlez-nous de vous...',
    'settings.placeholders.email': 'votre@email.com',
    'settings.profile.bioDesc': "Décrivez votre activité et vos centres d'intérêt",
    'settings.appearance.removeLogo': 'Supprimer le logo',
    'settings.configLabel': 'CONFIGURATION',
    'auth.login': 'Connexion',
    'auth.register': 'Inscription',
    'auth.email': 'Email',
    'auth.name': 'Nom',
    'auth.bio': 'Biographie',
    'auth.password': 'Mot de passe',
    'auth.signIn': 'Se connecter',
    'auth.signUp': "S'inscrire",
    'auth.logout': 'Déconnexion',
    'auth.userPlaceholder': 'Utilisateur',
    'auth.passwordsDoNotMatch': 'Les mots de passe ne correspondent pas',
    'auth.passwordTooShort': 'Le mot de passe doit faire au moins 8 caractères',
    'common.loading': 'Chargement...',
    'common.error': 'Erreur',
    'common.success': 'Succès',
    'common.save': 'Sauvegarder',
    'common.cancel': 'Annuler',
    'common.delete': 'Supprimer',
    'common.edit': 'Modifier',
    'common.search': 'Rechercher',
    'common.filter': 'Filtrer',
    'common.duplicate': 'Dupliquer',
    'common.back': 'Retour',
    'common.next': 'Suivant',
    'projects.modal.create.title': 'Nouveau projet',
    'projects.modal.create.nameLabel': 'Nom du projet',
    'projects.modal.create.namePlaceholder': "Ex: Ma vidéo d'entreprise",
    'projects.modal.create.descLabel': 'Description',
    'projects.modal.create.descOptional': '(optionnel)',
    'projects.modal.create.descPlaceholder': 'Décrivez brièvement votre projet...',
    'projects.modal.create.submit': 'Créer le projet',
    'projects.modal.create.submitting': 'Création...',
    'projects.modal.create.error.nameRequired': 'Le nom du projet est requis',
    'projects.modal.create.error.platformRequired': 'Choisissez une plateforme cible',
    'projects.modal.create.error.generic': 'Erreur lors de la création du projet',
    'projects.loading': 'Chargement des projets...',
    'projects.errorLoading': 'Impossible de charger les projets.',
    'projects.checkBackend': 'Vérifiez que le backend tourne sur le port 8000',
    'common.retry': 'Réessayer',
    'common.clearSearch': 'Effacer la recherche',
    'projects.create.step.ingestion': 'Ingestion',
    'projects.create.step.script': 'Script',
    'projects.create.step.message': 'Termes & Message',
    'projects.create.step.video': 'Vidéo',
    'projects.create.step.publication': 'Publication',
    'projects.create.source.title': 'Source du contenu',
    'projects.create.source.upload.title': 'Glissez-déposez vos fichiers',
    'projects.create.source.upload.desc': 'PDF, DOCX, TXT jusqu\'à 25Mo',
    'projects.create.source.url.label': 'Importer depuis une URL',
    'projects.create.source.url.placeholder': 'https://exemple.com/article',
    'projects.create.source.idea.label': 'Saisir une idée brute',
    'projects.create.source.idea.placeholder': 'Décrivez le sujet de votre vidéo, les points clés à aborder...',
    'projects.create.config.title': 'Configuration du projet',
    'projects.create.config.platforms': 'Plateforme cible',
    'projects.create.config.duration': 'Durée cible',
    'projects.create.config.style': 'Style éditorial',
    'projects.create.config.objective': 'Objectif marketing',
    'projects.create.config.format': 'Format Vidéo',
    'projects.create.config.format.landscape': 'Paysage (16:9)',
    'projects.create.config.format.portrait': 'Portrait (9:16)',
    'projects.create.footer.button': 'Analyser et générer le script',

    // Nouveaux ajouts : Video History
    'videoHistory.searchPlaceholder': 'Rechercher une vidéo...',
    'videoHistory.filter.allStatuses': 'Tous les statuts',
    'videoHistory.filter.ready': 'Terminé',
    'videoHistory.filter.processing': 'En cours',
    'videoHistory.filter.pending': 'En attente',
    'videoHistory.filter.failed': 'Échoué',
    'videoHistory.table.video': 'Vidéo',
    'videoHistory.table.duration': 'Durée',
    'videoHistory.table.format': 'Format',
    'videoHistory.table.quality': 'Qualité',
    'videoHistory.table.status': 'Statut',
    'videoHistory.table.actions': 'Actions',
    'videoHistory.empty.noResults': 'Aucune vidéo trouvée',
    'videoHistory.format.landscape': 'Paysage',
    'videoHistory.format.portrait': 'Portrait',
    'videoHistory.format.square': 'Carré',
    'videoHistory.time.justNow': "À l'instant",
    'videoHistory.toast.retrySuccess': 'Nouvelle séquence IA lancée avec succès',
    'videoHistory.toast.retryError': 'Échec de la nouvelle génération',
    'videoHistory.toast.deleteSuccess': 'Vidéo supprimée avec succès',
    'videoHistory.toast.deleteError': 'Impossible de supprimer la vidéo. Réessaye.',
    'videoHistory.modal.delete.title': 'Supprimer la vidéo',
    'videoHistory.modal.delete.warning': 'Êtes-vous sûr de vouloir supprimer cette vidéo définitivement ?',
    'videoHistory.actions.view': 'Voir',
    'videoHistory.actions.download': 'Télécharger',
    'videoHistory.actions.retry': 'Réessayer',

    // Nouveaux ajouts : Publication History
    'pubHistory.searchPlaceholder': 'Rechercher une publication...',
    'pubHistory.filter.all': 'Tous',
    'pubHistory.status.scheduled': 'Planifié',
    'pubHistory.status.published': 'Publié',
    'pubHistory.status.failed': 'Échec',
    'pubHistory.table.project': 'Projet',
    'pubHistory.table.platforms': 'Plateformes',
    'pubHistory.table.status': 'Statut',
    'pubHistory.table.date': 'Date',
    'pubHistory.table.engagement': 'Engagement',
    'pubHistory.empty.noResults': 'Aucune publication trouvée',
    'pubHistory.date.now': 'Maintenant',
    'pubHistory.date.tomorrow': 'Demain',
    'pubHistory.date.today': "Aujourd'hui",
    'pubHistory.project.untitled': 'Sans titre',
    'pubHistory.project.noDescription': 'Aucune description',

    // Nouveaux ajouts : Composer
    'composer.errorUpload': "Erreur lors de l'upload du fichier.",
    'composer.errorSend': "Erreur lors de l'envoi.",
    'composer.addFiles': "Ajouter des fichiers",
    'composer.idea': "IDÉE",
    'composer.attach': "ATTACHER",
    'composer.disclaimer': "MegaFlow Video AI peut faire des erreurs. Vérifiez les informations importantes.",
  },
  en: {
    'nav.dashboard': 'Dashboard',
    'nav.projects': 'Projects',
    'nav.logs': 'Logs',
    'nav.settings': 'Settings',
    'nav.toggleCollapse': 'Collapse',
    'nav.toggleExpand': 'Expand',
    'nav.history': 'History',
    'logs.title': 'Logs & Monitoring',
    'logs.monitoring': 'Monitoring',
    'logs.refresh': 'Refresh',
    'logs.operational': 'System operational',
    'logs.incidents': 'Incidents detected',
    'logs.subtitle': 'Error tracking and service status',
    'logs.errorFetching': 'Error fetching services status.',
    'logs.noServices': 'No external services configured',
    'logs.serviceOperational': 'Operational',
    'logs.serviceDegraded': 'Degraded',
    'logs.serviceDown': 'Down',
    'logs.lastCheck': 'Last check',
    'logs.unknownStatus': 'Unknown status',
    'logs.table.date': 'Date',
    'logs.table.project': 'Project',
    'logs.table.step': 'Step',
    'logs.table.type': 'Error Type',
    'logs.table.severity': 'Severity',
    'logs.table.message': 'Message',
    'logs.table.noIncidents': 'No incidents found',
    'logs.table.searchPlaceholder': 'Search by message or project...',
    'logs.table.export': 'Export Logs',
    'logs.table.retry': 'Retry',
    'logs.table.errorLoading': 'Unable to load logs.',
    'logs.table.filter.severity': 'Severity',
    'logs.table.filter.step': 'Workflow Step',
    'logs.table.filter.all': 'All',
    'logs.table.severity.info': 'INFO',
    'logs.table.severity.warning': 'WARNING',
    'logs.table.severity.error': 'ERROR',
    'logs.table.severity.critical': 'CRITICAL',
    'logs.table.step.all': 'All',
    'logs.table.step.scripting': 'Scripting',
    'logs.table.step.vocal': 'Voice',
    'logs.table.step.editing': 'Editing',
    'logs.table.step.publishing': 'Publishing',
    'logs.table.pagination.info': 'Showing {start} to {end} of {total}',
    'logs.table.pagination.incidents': 'incidents',
    'dashboard.title': 'Dashboard',
    'dashboard.subtitle': 'Overview of your projects',
    'dashboard.newProject': 'New Project',
    'dashboard.searchPlaceholder': 'Search projects...',
    'dashboard.allProjects': 'All Projects',
    'dashboard.sections.recentProjects': 'Recent projects',
    'dashboard.sections.statistics': 'Statistics',
    'dashboard.metrics.linkedinMessagesGenerated': 'LinkedIn messages generated',
    'dashboard.metrics.linkedinMessagesGenerated.desc': 'Messages created for LinkedIn',
    'dashboard.metrics.videosGenerated': 'Videos generated',
    'dashboard.metrics.videosGenerated.desc': 'All videos created, regardless of the workflow',
    'dashboard.metrics.mediaPublished': 'Published media',
    'dashboard.metrics.mediaPublished.desc': 'Videos and messages shared on social networks',
    'dashboard.metrics.mediaScheduled': 'Scheduled media',
    'dashboard.metrics.mediaScheduled.desc': 'Videos and messages planned for later publication',
    'dashboard.metrics.scriptsGenerated': 'Scripts generated',
    'dashboard.metrics.scriptsGenerated.desc': 'All versions combined',
    'dashboard.metrics.avgTargetDuration': 'Average target duration',
    'dashboard.metrics.avgTargetDuration.desc': 'Requested duration per video',
    'dashboard.metrics.publicationsPublished': 'Successful publications',
    'dashboard.metrics.publicationsPublished.desc': 'Published successfully',
    'dashboard.metrics.publicationsFailed': 'Failed publications',
    'dashboard.metrics.publicationsFailed.desc': 'Publishing errors',
    'dashboard.metrics.publicationsScheduled': 'Scheduled publications',
    'dashboard.metrics.publicationsScheduled.desc': 'Waiting to be sent',
    'dashboard.metrics.successRate': 'Success rate',
    'dashboard.metrics.successRate.desc': 'Published / (published + failures)',
    'dashboard.metrics.storageUsed': 'Storage used',
    'dashboard.metrics.storageUsed.desc': 'Space used by your videos',
    'projects.name': 'Project Name',
    'projects.searchPlaceholder': 'Search projects...',
    'projects.status': 'Status',
    'projects.created': 'Created',
    'projects.progress': 'Progress',
    'projects.userId': 'USER ID',
    'projects.platforms': 'Platforms',
    'projects.actions': 'Actions',
    'projects.delete': 'Delete',
    'projects.edit': 'Edit',
    'projects.duplicate': 'Duplicate',
    'projects.export': 'Export',
    'projects.tabs.all': 'All Projects',
    'projects.tabs.drafts': 'Drafts',
    'projects.tabs.inProgress': 'In Progress',
    'projects.tabs.completed': 'Completed',
    'projects.status.draft': 'Draft',
    'projects.status.scriptValidated': 'Script Validated',
    'projects.status.videoReady': 'Video Ready',
    'projects.status.published': 'Published',
    'projects.status.failed': 'Failed',
    'projects.actions.copySuffix': '(copy)',
    'projects.empty.noResults': 'No projects found',
    'projects.empty.searchNoResults': 'No projects found for this search',
    'projects.empty.cta': 'Click on "New project" to start',
    'projects.filter.statusTitle': 'Status',
    'projects.filter.allStatuses': 'All statuses',
    'projects.pagination.prev': 'Previous',
    'projects.pagination.next': 'Next',
    'projects.pagination.info': 'Showing {start} to {end} of {total}',
    'projects.pagination.results': 'results',
    'projects.pagination.page': 'Page',
    'projects.modal.edit.title': 'Edit Project',
    'projects.modal.delete.title': 'Delete Project',
    'projects.modal.delete.warning': 'This action cannot be undone',
    'projects.modal.platform.title': 'Choose Platform',
    'projects.modal.platform.description': 'Select the platform for project:',
    'projects.modal.platform.singleHint': 'One target platform per project: prompts and interface adapt to this choice.',
    'projects.platforms.tiktok.title': 'TikTok',
    'projects.platforms.tiktok.desc': 'Short video formats',
    'projects.platforms.youtube.title': 'YouTube',
    'projects.platforms.youtube.desc': 'Long video formats',
    'projects.platforms.linkedin.title': 'LinkedIn',
    'projects.platforms.linkedin.desc': 'Professional content',
    'projects.platforms.facebook.title': 'Facebook',
    'projects.platforms.facebook.desc': 'Mainstream social network',
    'projects.actions.platform': 'Choose platform',
    'history.title': 'Script History',
    'history.searchPlaceholder': 'Search for a script...',
    'history.filter.allStatuses': 'All statuses',
    'history.filter.validated': 'Validated',
    'history.filter.draft': 'Draft',
    'history.filter.review': 'In Review',
    'history.table.project': 'PROJECT',
    'history.table.status': 'STATUS',
    'history.table.lastMod': 'LAST MODIFIED',
    'history.table.author': 'AUTHOR',
    'history.table.actions': 'ACTIONS',
    'history.empty.noResults': 'No scripts found',
    'history.empty.searchNoResults': 'No scripts found for this search',
    'history.pagination.info': 'Showing {start} to {end} of {total}',
    'history.pagination.results': 'results',
    'history.confirmDelete': 'Are you sure you want to delete this script?',
    'settings.title': 'Settings',
    'settings.description': 'Manage your preferences and configuration',
    'settings.profile': 'Profile',
    'settings.appearance': 'Appearance',
    'settings.language': 'Language',
    'settings.savePreferences': 'Save preferences',
    'settings.notifications': 'Preferences',
    'settings.emailNotifications': 'Weekly email notifications',
    'settings.errorAlerts': 'Generation error alerts',
    'settings.appearance.theme': 'Theme',
    'settings.appearance.colors': 'Brand Colors',
    'settings.appearance.primary': 'Primary Color',
    'settings.appearance.secondary': 'Secondary Color',
    'settings.data.export': 'Export my data',
    'settings.data.exportDesc': 'Download a copy of your settings and projects in JSON format.',
    'settings.security.title': 'Security',
    'settings.security.password': 'Change password',
    'settings.security.twoFactor': 'Enable two-factor authentication (2FA)',
    'settings.security.sessions': 'Manage active sessions',
    'settings.security.oldPassword': 'Old password',
    'settings.security.newPassword': 'New password',
    'settings.security.confirmPassword': 'Confirm new password',
    'settings.messages.securitySuccess': 'Password updated successfully.',
    'settings.services.title': 'API Services',
    'settings.services.config': 'Third-party services configuration',
    'settings.services.notConfigured': 'NOT CONFIGURED',
    'settings.services.apiKey': 'API Key',
    'settings.services.lastVerified': 'Last verified',
    'settings.services.never': 'Never',
    'settings.video.format': 'Default Format',
    'settings.video.outro': 'Outro Text',
    'settings.video.outroDesc': 'This text will be displayed at the end of each generated video.',
    'settings.video.outroPlaceholder': 'Thanks for watching!',
    'settings.video.outroUrl': 'Final redirect URL',
    'settings.video.vertical': 'Vertical Format (9:16)',
    'settings.video.horizontal': 'Horizontal Format (16:9)',
    'settings.messages.profileSuccess': 'Profile updated successfully!',
    'settings.messages.profileError': 'Error updating profile',
    'settings.messages.preferencesSuccess': 'Preferences saved successfully!',
    'settings.messages.preferencesError': 'Error saving preferences',
    'settings.messages.securitySoon': 'Feature coming soon',
    'settings.placeholders.name': 'Your name',
    'settings.placeholders.bio': 'Tell us about yourself...',
    'settings.placeholders.email': 'your@email.com',
    'settings.profile.bioDesc': 'Describe your activity and interests',
    'settings.appearance.removeLogo': 'Remove logo',
    'settings.configLabel': 'CONFIGURATION',
    'auth.login': 'Login',
    'auth.register': 'Register',
    'auth.email': 'Email',
    'auth.name': 'Name',
    'auth.bio': 'Bio',
    'auth.password': 'Password',
    'auth.signIn': 'Sign In',
    'auth.signUp': 'Sign Up',
    'auth.logout': 'Logout',
    'auth.userPlaceholder': 'User',
    'auth.passwordsDoNotMatch': 'Passwords do not match',
    'auth.passwordTooShort': 'Password must be at least 8 characters long',
    'common.loading': 'Loading...',
    'common.error': 'Error',
    'common.success': 'Success',
    'common.save': 'Save',
    'common.cancel': 'Cancel',
    'common.delete': 'Delete',
    'common.edit': 'Edit',
    'common.search': 'Search',
    'common.filter': 'Filter',
    'common.duplicate': 'Duplicate',
    'common.back': 'Back',
    'common.next': 'Next',
    'projects.modal.create.title': 'New Project',
    'projects.modal.create.nameLabel': 'Project Name',
    'projects.modal.create.namePlaceholder': 'Ex: My company video',
    'projects.modal.create.descLabel': 'Description',
    'projects.modal.create.descOptional': '(optional)',
    'projects.modal.create.descPlaceholder': 'Briefly describe your project...',
    'projects.modal.create.submit': 'Create Project',
    'projects.modal.create.submitting': 'Creating...',
    'projects.modal.create.error.nameRequired': 'Project name is required',
    'projects.modal.create.error.platformRequired': 'Choose a target platform',
    'projects.modal.create.error.generic': 'Error creating project',
    'projects.loading': 'Loading projects...',
    'projects.errorLoading': 'Unable to load projects.',
    'projects.checkBackend': 'Check that the backend is running on port 8000',
    'common.retry': 'Retry',
    'common.clearSearch': 'Clear search',
    'projects.create.step.ingestion': 'Ingestion',
    'projects.create.step.script': 'Script',
    'projects.create.step.message': 'Terms & Message',
    'projects.create.step.video': 'Video',
    'projects.create.step.publication': 'Publication',
    'projects.create.source.title': 'Content Source',
    'projects.create.source.upload.title': 'Drag & drop your files',
    'projects.create.source.upload.desc': 'PDF, DOCX, TXT up to 25MB',
    'projects.create.source.url.label': 'Import from URL',
    'projects.create.source.url.placeholder': 'https://example.com/article',
    'projects.create.source.idea.label': 'Enter raw idea',
    'projects.create.source.idea.placeholder': 'Describe the subject of your video, key points to cover...',
    'projects.create.config.title': 'Project Configuration',
    'projects.create.config.platforms': 'Target Platform',
    'projects.create.config.duration': 'Target duration',
    'projects.create.config.style': 'Editorial style',
    'projects.create.config.objective': 'Marketing objective',
    'projects.create.config.format': 'Video Format',
    'projects.create.config.format.landscape': 'Landscape (16:9)',
    'projects.create.config.format.portrait': 'Portrait (9:16)',
    'projects.create.footer.button': 'Analyze and generate script',

    // Nouveaux ajouts : Video History
    'videoHistory.searchPlaceholder': 'Search for a video...',
    'videoHistory.filter.allStatuses': 'All statuses',
    'videoHistory.filter.ready': 'Ready',
    'videoHistory.filter.processing': 'Processing',
    'videoHistory.filter.pending': 'Pending',
    'videoHistory.filter.failed': 'Failed',
    'videoHistory.table.video': 'Video',
    'videoHistory.table.duration': 'Duration',
    'videoHistory.table.format': 'Format',
    'videoHistory.table.quality': 'Quality',
    'videoHistory.table.status': 'Status',
    'videoHistory.table.actions': 'Actions',
    'videoHistory.empty.noResults': 'No videos found',
    'videoHistory.format.landscape': 'Landscape',
    'videoHistory.format.portrait': 'Portrait',
    'videoHistory.format.square': 'Square',
    'videoHistory.time.justNow': 'Just now',
    'videoHistory.toast.retrySuccess': 'New AI sequence launched successfully',
    'videoHistory.toast.retryError': 'Failed to generate new video',
    'videoHistory.toast.deleteSuccess': 'Video deleted successfully',
    'videoHistory.toast.deleteError': 'Failed to delete video. Try again.',
    'videoHistory.modal.delete.title': 'Delete video',
    'videoHistory.modal.delete.warning': 'Are you sure you want to permanently delete this video?',
    'videoHistory.actions.view': 'View',
    'videoHistory.actions.download': 'Download',
    'videoHistory.actions.retry': 'Retry',

    // Nouveaux ajouts : Publication History
    'pubHistory.searchPlaceholder': 'Search for a publication...',
    'pubHistory.filter.all': 'All',
    'pubHistory.status.scheduled': 'Scheduled',
    'pubHistory.status.published': 'Published',
    'pubHistory.status.failed': 'Failed',
    'pubHistory.table.project': 'Project',
    'pubHistory.table.platforms': 'Platforms',
    'pubHistory.table.status': 'Status',
    'pubHistory.table.date': 'Date',
    'pubHistory.table.engagement': 'Engagement',
    'pubHistory.empty.noResults': 'No publications found',
    'pubHistory.date.now': 'Now',
    'pubHistory.date.tomorrow': 'Tomorrow',
    'pubHistory.date.today': 'Today',
    'pubHistory.project.untitled': 'Untitled',
    'pubHistory.project.noDescription': 'No description',

    // Nouveaux ajouts : Composer
    'composer.errorUpload': "Error uploading file.",
    'composer.errorSend': "Error sending data.",
    'composer.addFiles': "Add files",
    'composer.idea': "IDEA",
    'composer.attach': "ATTACH",
    'composer.disclaimer': "MegaFlow Video AI can make mistakes. Verify important information.",
  }
};

interface LanguageContextType {
  language: Language;
  setLanguage: (lang: Language) => void;
  t: (key: TranslationKey) => string;
  availableLanguages: { code: Language; label: string }[];
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

export const LanguageProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  // Charger la langue depuis localStorage ou détecter celle du navigateur
  const getInitialLanguage = (): Language => {
    const saved = localStorage.getItem('language') as Language;
    if (saved && (saved === 'fr' || saved === 'en')) return saved;

    const browserLang = navigator.language.split('-')[0];
    return browserLang === 'fr' ? 'fr' : 'en';
  };

  const [language, setLanguageState] = useState<Language>(getInitialLanguage());

  const setLanguage = (lang: Language) => {
    setLanguageState(lang);
    localStorage.setItem('language', lang);
  };

  const t = (key: TranslationKey): string => {
    return translations[language][key] || translations['fr'][key] || key;
  };

  const availableLanguages: { code: Language; label: string }[] = [
    { code: 'fr', label: 'Français' },
    { code: 'en', label: 'English' }
  ];

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t, availableLanguages }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useTranslation = () => {
  const context = useContext(LanguageContext);
  if (context === undefined) {
    throw new Error('useTranslation must be used within a LanguageProvider');
  }
  return context;
};
