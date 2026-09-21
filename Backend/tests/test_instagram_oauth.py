"""Tests du raccordement Instagram professionnel via Meta OAuth."""

from unittest.mock import MagicMock, patch

from app.services.oauth_service import InstagramOAuthProvider, oauth_manager


def test_instagram_provider_is_registered():
    assert isinstance(oauth_manager.get_provider("instagram"), InstagramOAuthProvider)


def test_instagram_auth_url_requests_business_scopes():
    url = InstagramOAuthProvider().get_auth_url("unused", "state-1")
    assert "instagram_basic" in url
    assert "instagram_content_publish" in url
    assert "pages_show_list" in url


def test_instagram_resolves_business_account_and_page_token():
    response = MagicMock()
    response.json.return_value = {
        "data": [
            {
                "id": "page-1",
                "access_token": "page-token",
                "instagram_business_account": {
                    "id": "ig-123",
                    "username": "megasoft",
                },
            }
        ]
    }
    with patch("app.services.oauth_service.requests.get", return_value=response):
        result = InstagramOAuthProvider().resolve_account("user-token", {"id": "user-1"})

    response.raise_for_status.assert_called_once()
    assert result == {"account_id": "ig-123", "access_token": "page-token"}


def test_instagram_rejects_page_without_business_account():
    response = MagicMock()
    response.json.return_value = {"data": [{"id": "page-1"}]}
    with patch("app.services.oauth_service.requests.get", return_value=response):
        result = InstagramOAuthProvider().resolve_account("user-token", {"id": "user-1"})
    assert result is None
