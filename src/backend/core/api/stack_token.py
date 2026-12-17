"""Give the browser an access token of the user's Twake stack."""

import hashlib
import ipaddress
import logging

import requests
from rest_framework import permissions, response, status, views

from core.models import User
from core.services.twake_drive import clean_instance

logger = logging.getLogger(__name__)

EXCHANGE_TIMEOUT = 5
# The stack refuses what it was sent, as opposed to failing to answer.
REJECTED_STATUSES = (400, 401, 403)
# The OAuth client the stack made at the exchange, kept in the session. It
# never leaves the backend: the session must stay on the server side.
SESSION_KEY = "twake_stack_client"
CLIENT_FIELDS = ("client_id", "client_secret", "refresh_token")


class StackRejected(Exception):
    """The stack refuses the id token, or the client it once gave."""


class StackFailed(Exception):
    """The stack did not answer an access token."""


def public_hostname(value):
    """`value` as a bare public FQDN, or None (IP literal, localhost, one label)."""
    host = clean_instance(value)
    if not host or "." not in host or host == "localhost":
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return host
    return None


def sign_in_mark(id_token):
    """What tells a sign-in from another, without keeping its id token twice."""
    return hashlib.sha256((id_token or "").encode()).hexdigest()


def ask_stack(url, **body):
    """The JSON object the stack answers to a POST, holding an access token."""
    try:
        answer = requests.post(
            url,
            headers={"Accept": "application/json"},
            timeout=EXCHANGE_TIMEOUT,
            allow_redirects=False,
            **body,
        )
        answer.raise_for_status()
        tokens = answer.json()
        access_token = tokens["access_token"]
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        raise (StackRejected if code in REJECTED_STATUSES else StackFailed) from exc
    if not access_token or not isinstance(access_token, str):
        raise StackFailed
    return tokens


def kept_client(session, instance, id_token):
    """The stack client of this sign-in on `instance`, or None."""
    client = session.get(SESSION_KEY)
    if not isinstance(client, dict):
        return None
    # Its secrets only go back to the stack that gave them, and a new sign-in
    # gets its own client: the stack ends it with that SSO session.
    if client.get("instance") != instance or client.get("sign_in") != sign_in_mark(
        id_token
    ):
        del session[SESSION_KEY]
        return None
    return client


def keep_client(session, instance, id_token, tokens):
    """Keep what renews the access token, when the stack gave all of it."""
    client = {field: tokens.get(field) for field in CLIENT_FIELDS}
    if not all(value and isinstance(value, str) for value in client.values()):
        return
    session[SESSION_KEY] = {
        **client,
        "instance": instance,
        "sign_in": sign_in_mark(id_token),
    }


class StackTokenView(views.APIView):
    """POST: an access token of the user's Twake instance."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        """Renew the access token with the stack client of the session.

        Without one, exchange the id token of the session: it is only good for
        an hour or so, the session much longer.
        """
        # Re-read: the stored value is untrusted, never the cached request.user.
        stored = (
            User.objects.filter(pk=request.user.pk)
            .values_list("twake_instance", flat=True)
            .first()
        )
        if not stored:
            return response.Response(
                {"error": "no_twake_instance"}, status=status.HTTP_409_CONFLICT
            )
        instance = public_hostname(stored)
        if not instance:
            return response.Response(
                {"error": "invalid_twake_instance"}, status=status.HTTP_400_BAD_REQUEST
            )

        session = request.session
        id_token = session.get("oidc_id_token")
        try:
            tokens = self.renew(session, instance, id_token) or self.exchange(
                session, instance, id_token
            )
        except StackRejected:
            logger.warning("Stack token exchange refused for %s", instance)
            return response.Response(
                {"error": "id_token_rejected"}, status=status.HTTP_401_UNAUTHORIZED
            )
        except StackFailed:
            logger.warning("Stack token exchange failed for %s", instance)
            return response.Response(
                {"error": "stack_exchange_failed"}, status=status.HTTP_502_BAD_GATEWAY
            )
        if tokens is None:
            return response.Response(
                {"error": "no_id_token"}, status=status.HTTP_401_UNAUTHORIZED
            )

        return response.Response(
            {
                "access_token": tokens["access_token"],
                "platform_url": f"https://{instance}",
            }
        )

    @staticmethod
    def renew(session, instance, id_token):
        """New tokens from the client of the session, None without a usable one."""
        client = kept_client(session, instance, id_token)
        if not client:
            return None
        try:
            tokens = ask_stack(
                f"https://{instance}/auth/access_token",
                data={
                    "grant_type": "refresh_token",
                    **{field: client[field] for field in CLIENT_FIELDS},
                },
            )
        except StackRejected:
            # The stack ended the client (SSO logout, revocation): the id token
            # may still be good for a new one.
            del session[SESSION_KEY]
            return None
        if isinstance(tokens.get("refresh_token"), str) and tokens["refresh_token"]:
            session[SESSION_KEY] = {**client, "refresh_token": tokens["refresh_token"]}
        return tokens

    @staticmethod
    def exchange(session, instance, id_token):
        """Tokens for the id token of the session, None without id token."""
        if not id_token:
            return None
        tokens = ask_stack(
            f"https://{instance}/auth/token_exchange",
            json={"id_token": id_token, "exchange_type": "app"},
        )
        keep_client(session, instance, id_token, tokens)
        return tokens
