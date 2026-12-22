"""
Test the stack-token endpoint: server-side exchange of the OIDC id token for a
Twake stack (cozy-stack) access token.
"""

# pylint: disable=W0621

import json
from urllib.parse import parse_qsl

from django.conf import settings
from django.utils.crypto import get_random_string

import pytest
import requests
import responses
from rest_framework.test import APIClient

from core.factories import UserFactory
from core.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1.0/stack-token/"
INSTANCE = "bob.twake.app"
EXCHANGE_URL = f"https://{INSTANCE}/auth/token_exchange"
RENEWAL_URL = f"https://{INSTANCE}/auth/access_token"
SECRETS = ("refresh-secret", "client-id-secret", "client-secret-secret")


def login(instance=INSTANCE, id_token="the-id-token", **client_options):
    """A client logged in with a session, holding or not an OIDC id token."""
    user = UserFactory()
    client = APIClient(**client_options)
    client.force_login(user)
    # update() skips the model validation: stored values are untrusted anyway.
    # It comes after the login, whose save() validates the model.
    User.objects.filter(pk=user.pk).update(twake_instance=instance)
    if id_token:
        session = client.session
        session["oidc_id_token"] = id_token
        session.save()
    return client


def stack_body(**extra):
    """What the stack answers, with fields that must never leak."""
    return {
        "access_token": "stack-access",
        "refresh_token": SECRETS[0],
        "client_id": SECRETS[1],
        "client_secret": SECRETS[2],
        **extra,
    }


def assert_no_leak(response):
    """No secret of the stack in the response."""
    text = response.content.decode()
    for secret in SECRETS:
        assert secret not in text


def test_stack_token_anonymous():
    """An anonymous request is refused."""
    response = APIClient().post(URL)
    assert response.status_code in (401, 403)


@responses.activate
def test_stack_token_returns_access_token_only():
    """The id token is exchanged; only access_token and platform_url come back."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)

    response = login().post(URL)

    assert response.status_code == 200
    assert response.json() == {
        "access_token": "stack-access",
        "platform_url": f"https://{INSTANCE}",
    }
    assert_no_leak(response)
    call = responses.calls[0].request
    assert json.loads(call.body) == {
        "id_token": "the-id-token",
        "exchange_type": "app",
    }
    assert call.headers["Accept"] == "application/json"


@responses.activate
def test_stack_token_without_instance():
    """A user with no Twake instance gets a clear conflict, nothing is fetched."""
    response = login(instance=None).post(URL)

    assert response.status_code in (400, 409)
    assert response.json().get("error") or response.json().get("code")
    assert len(responses.calls) == 0


@responses.activate
def test_stack_token_without_id_token_in_session():
    """No id token in the session: unauthorized, nothing is fetched."""
    response = login(id_token=None).post(URL)

    assert response.status_code == 401
    assert len(responses.calls) == 0


@responses.activate
@pytest.mark.parametrize("status", [400, 401, 403])
def test_stack_token_id_token_rejected(status):
    """The stack rejects the id token: 401, the browser must sign in again."""
    responses.post(
        EXCHANGE_URL,
        json={**stack_body(), "detail": "stack-internal-detail"},
        status=status,
    )

    response = login().post(URL)

    assert response.status_code == 401
    assert response.json() == {"error": "id_token_rejected"}
    assert "stack-internal-detail" not in response.content.decode()
    assert "stack-access" not in response.content.decode()
    assert_no_leak(response)


@responses.activate
@pytest.mark.parametrize("status", [404, 500, 502, 503])
def test_stack_token_stack_error(status):
    """Any other non-2xx answer of the stack is a 502, its body is not echoed."""
    responses.post(
        EXCHANGE_URL,
        json={**stack_body(), "detail": "stack-internal-detail"},
        status=status,
    )

    response = login().post(URL)

    assert response.status_code == 502
    assert response.json() == {"error": "stack_exchange_failed"}
    assert "stack-internal-detail" not in response.content.decode()
    assert "stack-access" not in response.content.decode()
    assert_no_leak(response)


@responses.activate
@pytest.mark.parametrize(
    "body",
    ["not json", json.dumps({"refresh_token": "x"}), json.dumps({"access_token": ""})],
)
def test_stack_token_unusable_answer(body):
    """A 200 that is not JSON or has no access_token is a 502, not a sign-in."""
    responses.post(EXCHANGE_URL, body=body, status=200)

    response = login().post(URL)

    assert response.status_code == 502
    assert response.json() == {"error": "stack_exchange_failed"}


@responses.activate
def test_stack_token_stack_timeout():
    """A timeout of the stack is a 502."""
    responses.post(EXCHANGE_URL, body=requests.exceptions.Timeout("slow"))

    response = login().post(URL)

    assert response.status_code == 502
    assert response.json() == {"error": "stack_exchange_failed"}


@responses.activate
@pytest.mark.parametrize(
    "instance",
    [
        "https://bob.twake.app",
        "bob.twake.app/path",
        "bob.twake.app:8443",
        "user:pass@bob.twake.app",
        "evil.com#@bob.twake.app",
        "127.0.0.1",
        "localhost",
        "10.0.0.5",
        "169.254.169.254",
        "[::1]",
    ],
)
def test_stack_token_untrusted_instance_is_never_fetched(instance):
    """An instance that is not a bare public hostname is never requested."""
    # Block any outbound call: an unregistered URL raises ConnectionError.
    response = login(instance=instance).post(URL)

    assert response.status_code in (400, 409)
    assert len(responses.calls) == 0


@responses.activate
def test_stack_token_session_without_csrf_token():
    """A session-authenticated POST without a CSRF token is refused, nothing is exchanged."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)

    response = login(enforce_csrf_checks=True).post(URL)

    assert response.status_code == 403
    assert response.json()["detail"].startswith("CSRF Failed")
    assert len(responses.calls) == 0


@responses.activate
def test_stack_token_session_with_csrf_token():
    """With a valid CSRF token the normal flow still answers 200."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    client = login(enforce_csrf_checks=True)
    csrf_secret = get_random_string(32)
    client.cookies[settings.CSRF_COOKIE_NAME] = csrf_secret

    response = client.post(URL, HTTP_X_CSRFTOKEN=csrf_secret)

    assert response.status_code == 200
    assert response.json()["platform_url"] == f"https://{INSTANCE}"


def renewal(call):
    """What a call to the stack sent as a token renewal."""
    return dict(parse_qsl(call.request.body))


def calls_to(url):
    """The calls made to one URL of the stack."""
    return [call for call in responses.calls if call.request.url == url]


@responses.activate
def test_stack_token_outlives_the_id_token():
    """Once exchanged, the token is renewed with the stack client, not the id token."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(EXCHANGE_URL, json={"error": "expired id token"}, status=400)
    responses.post(RENEWAL_URL, json={"access_token": "stack-renewed"}, status=200)
    client = login()
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 200
    assert response.json() == {
        "access_token": "stack-renewed",
        "platform_url": f"https://{INSTANCE}",
    }
    assert_no_leak(response)
    assert len(calls_to(EXCHANGE_URL)) == 1
    assert renewal(calls_to(RENEWAL_URL)[0]) == {
        "grant_type": "refresh_token",
        "refresh_token": SECRETS[0],
        "client_id": SECRETS[1],
        "client_secret": SECRETS[2],
    }


@responses.activate
def test_stack_token_renewal_gives_a_new_refresh_token():
    """A refresh token the stack replaces is the one sent next."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(
        RENEWAL_URL,
        json={"access_token": "stack-renewed", "refresh_token": "refresh-second"},
        status=200,
    )
    client = login()
    client.post(URL)
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 200
    assert "refresh-second" not in response.content.decode()
    assert renewal(calls_to(RENEWAL_URL)[1])["refresh_token"] == "refresh-second"


@responses.activate
@pytest.mark.parametrize("status", [400, 401, 403])
def test_stack_token_client_ended_by_the_stack(status):
    """A client the stack no longer knows is replaced with the id token."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(
        EXCHANGE_URL,
        json=stack_body(access_token="stack-second", client_id="second-client"),
        status=200,
    )
    responses.post(RENEWAL_URL, json={"error": "invalid client"}, status=status)
    client = login()
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 200
    assert response.json()["access_token"] == "stack-second"
    client.post(URL)
    assert renewal(calls_to(RENEWAL_URL)[1])["client_id"] == "second-client"


@responses.activate
def test_stack_token_client_ended_and_id_token_expired():
    """Neither the client nor the id token is accepted: the browser signs in again."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(EXCHANGE_URL, json={"error": "expired id token"}, status=400)
    responses.post(RENEWAL_URL, json={"error": "invalid client"}, status=400)
    client = login()
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 401
    assert response.json() == {"error": "id_token_rejected"}
    assert_no_leak(response)


@responses.activate
def test_stack_token_renewal_failure_keeps_the_client():
    """A stack that fails to renew is a 502, and the client is tried again."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(RENEWAL_URL, json={"detail": "stack-internal-detail"}, status=503)
    responses.post(RENEWAL_URL, json={"access_token": "stack-renewed"}, status=200)
    client = login()
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 502
    assert response.json() == {"error": "stack_exchange_failed"}
    assert client.post(URL).json()["access_token"] == "stack-renewed"
    assert len(calls_to(EXCHANGE_URL)) == 1


@responses.activate
def test_stack_token_new_sign_in_gets_its_own_client():
    """After another sign-in, the client of the previous one is not used."""
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    client = login()
    client.post(URL)
    session = client.session
    session["oidc_id_token"] = "the-next-id-token"
    session.save()

    response = client.post(URL)

    assert response.status_code == 200
    assert len(calls_to(RENEWAL_URL)) == 0
    assert json.loads(calls_to(EXCHANGE_URL)[1].request.body) == {
        "id_token": "the-next-id-token",
        "exchange_type": "app",
    }


@responses.activate
def test_stack_token_client_secrets_stay_with_their_instance():
    """The client of an instance is never sent to the next instance of the user."""
    other = "eve.twake.app"
    responses.post(EXCHANGE_URL, json=stack_body(), status=200)
    responses.post(
        f"https://{other}/auth/token_exchange",
        json={"access_token": "other-access"},
        status=200,
    )
    client = login()
    client.post(URL)
    User.objects.update(twake_instance=other)

    response = client.post(URL)

    assert response.json() == {
        "access_token": "other-access",
        "platform_url": f"https://{other}",
    }
    sent_to_other = [
        str(call.request.body) for call in responses.calls if other in call.request.url
    ]
    assert len(sent_to_other) == 1
    for secret in SECRETS:
        assert secret not in sent_to_other[0]


@responses.activate
def test_stack_token_stack_without_client():
    """A stack that only gives an access token is asked with the id token each time."""
    responses.post(EXCHANGE_URL, json={"access_token": "stack-access"}, status=200)
    client = login()
    client.post(URL)

    response = client.post(URL)

    assert response.status_code == 200
    assert len(calls_to(EXCHANGE_URL)) == 2
    assert len(calls_to(RENEWAL_URL)) == 0
