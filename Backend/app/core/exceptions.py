"""
Hiérarchie d'exceptions personnalisées.
AppError (base), ConfigurationError, ProviderError.
Spécialisations : AIProviderError, VideoGenerationError, SocialPublishingError.
Gestion centralisée des erreurs avec codes HTTP appropriés.
"""

class AppError(Exception):
    """Classe d'exception de base pour les erreurs de l'application."""
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)

class ConfigurationError(AppError):
    """Soulevée lorsqu'un service externe ou un fournisseur est mal configuré."""
    def __init__(self, message: str):
        super().__init__(message, status_code=500)

class ProviderError(AppError):
    """Soulevée lorsqu'un fournisseur externe (IA, Vidéo, Social) échoue de manière inattendue."""
    def __init__(self, message: str, provider_name: str):
        super().__init__(f"Erreur API {provider_name} : {message}", status_code=502)

class AIProviderError(ProviderError):
    pass

class VideoGenerationError(ProviderError):
    pass

class SocialPublishingError(ProviderError):
    pass

class ResourceNotFoundError(AppError):
    """Soulevée lorsqu'une entité de base de données spécifique ou une ressource externe est introuvable."""
    def __init__(self, resource_type: str, resource_id: str):
        super().__init__(f"{resource_type} avec l'ID {resource_id} introuvable.", status_code=404)
