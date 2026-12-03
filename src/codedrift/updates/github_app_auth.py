import os
import time
import json

from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

import jwt

from codedrift.repository.github_client import validate_github_url
from codedrift.updates.manifest_editor import UpdateError


class GitHubAPIError(UpdateError):

    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(
            f"GitHub API request failed: HTTP {status_code}"
        )


class NoRedirectHandler(HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHubAppAuth:

    def __init__(self):

        self.app_id = os.getenv("CODEDRIFT_GITHUB_APP_ID")
        self.key_path = os.getenv(
            "CODEDRIFT_GITHUB_APP_PRIVATE_KEY_PATH"
        )

        self.api_url = "https://api.github.com"
        self.opener = build_opener(NoRedirectHandler())

    def is_configured(self):

        return bool(
            self.app_id
            and self.key_path
            and Path(self.key_path).is_file()
        )

    def generate_jwt(self):

        if not self.is_configured():
            raise UpdateError(
                "GitHub App credentials are not configured."
            )

        try:
            private_key = Path(self.key_path).read_bytes()

            now = int(time.time())

            payload = {
                "iat": now - 60,
                "exp": now + 540,
                "iss": self.app_id,
            }

            return jwt.encode(
                payload,
                private_key,
                algorithm="RS256",
            )

        except Exception:
            raise UpdateError(
                "Unable to generate GitHub App JWT. "
                "Check the private key configuration."
            ) from None

    def request(self, method, path, token, data=None):

        body = (
            json.dumps(data).encode("utf-8")
            if data is not None
            else None
        )

        request = Request(
            self.api_url + path,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "CodeDrift",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

        try:
            with self.opener.open(request, timeout=20) as response:

                content = response.read(10_000_001)

                if len(content) > 10_000_000:
                    raise UpdateError(
                        "GitHub response exceeds size limit."
                    )

                return json.loads(content) if content else {}

        except HTTPError as error:
            raise GitHubAPIError(error.code) from None

        except (URLError, TimeoutError):
            raise UpdateError(
                "Unable to connect to GitHub."
            ) from None

    def repository_name(self, repository_url):

        return (
            validate_github_url(repository_url)
            .removeprefix("https://github.com/")
            .removesuffix(".git")
        )

    def get_installation(self, repository_url):

        repository = self.repository_name(repository_url)

        try:
            return self.request(
                "GET",
                f"/repos/{repository}/installation",
                self.generate_jwt(),
            )

        except GitHubAPIError as error:

            if error.status_code == 404:
                return None

            raise

    def has_write_permissions(self, installation):

        permissions = installation.get("permissions", {})

        return (
            not installation.get("suspended_at")
            and permissions.get("contents") == "write"
            and permissions.get("pull_requests") == "write"
        )

    def get_repository_access(self, repository_url):

        repository = self.repository_name(repository_url)

        result = {
            "repository": repository,
            "authorized": False,
            "mode": "read_only",
            "installation_id": None,
            "installation_url": (
                "https://github.com/apps/"
                "codedrift-guard/installations/new"
            ),
        }

        if not self.is_configured():

            result["status"] = "not_configured"
            result["message"] = (
                "GitHub App credentials are not configured."
            )

            return result

        try:
            installation = self.get_installation(repository_url)

            if installation is None:

                result["status"] = "not_installed"
                result["message"] = (
                    "Install CodeDrift Guard on this repository "
                    "to enable automated dependency updates."
                )

                return result

            result["installation_id"] = installation["id"]

            if not self.has_write_permissions(installation):

                result["status"] = "insufficient_permissions"
                result["message"] = (
                    "The installation is suspended or lacks "
                    "required repository write permissions."
                )

                return result

            result.update({
                "authorized": True,
                "mode": "read_write",
                "status": "authorized",
                "message": (
                    "CodeDrift Guard is authorized to "
                    "create dependency update pull requests."
                ),
            })

        except UpdateError as error:

            result["status"] = "authorization_error"
            result["message"] = str(error)

        return result

    def get_installation_token(self, repository_url):

        repository = self.repository_name(repository_url)
        installation = self.get_installation(repository_url)

        if installation is None:
            raise UpdateError(
                "CodeDrift Guard is not installed "
                "on this repository."
            )

        if not self.has_write_permissions(installation):
            raise UpdateError(
                "GitHub App write permissions are required."
            )

        installation_id = int(installation["id"])
        repository_name = repository.split("/", 1)[1]

        result = self.request(
            "POST",
            f"/app/installations/{installation_id}/access_tokens",
            self.generate_jwt(),
            {
                "repositories": [repository_name],
                "permissions": {
                    "contents": "write",
                    "pull_requests": "write",
                },
            },
        )

        token = result.get("token")

        if not token:
            raise UpdateError(
                "GitHub did not return an installation token."
            )

        return token
