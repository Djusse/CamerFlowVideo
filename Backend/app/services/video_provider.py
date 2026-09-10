"""
Fabrique de fournisseurs vidéo.

Stack V2 : seul le rendu local (VideoComposer / MoviePy) est utilisé en
production. Le MockVideoProvider reste disponible pour les scénarios de test
et de simulation.
"""
from .video_generation.base import BaseVideoProvider
from .video_generation.mock import MockVideoProvider


def get_video_provider_by_name(provider_name: str) -> BaseVideoProvider:
    """
    Retourne une instance du fournisseur vidéo simulé (Mock).

    Conservé pour compatibilité avec le WorkflowOrchestrator V1 : le rendu réel
    des vidéos est désormais assuré par le Pipeline V2 (VideoComposer local).
    """
    return MockVideoProvider()


def get_video_provider() -> BaseVideoProvider:
    """Fonction usine : retourne le fournisseur vidéo simulé (Mock)."""
    return MockVideoProvider()


# Instance partagée à travers l'application (Singleton)
video_provider = get_video_provider()
