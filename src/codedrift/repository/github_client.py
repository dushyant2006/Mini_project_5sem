
import os
import re
import shutil
import subprocess
import json
from urllib.request import Request, build_opener, HTTPRedirectHandler
from pathlib import Path
from urllib.parse import urlparse


class RepositoryError(Exception):
    pass


def validate_github_url(url: str) -> str:
    parsed = urlparse(url.strip())

    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.port is not None
        or parsed.username
        or parsed.password
    ):
        raise RepositoryError("Only HTTPS GitHub URLs are supported")

    if parsed.query or parsed.fragment:
        raise RepositoryError("Query parameters are not supported")

    parts = parsed.path.strip("/").split("/")

    if len(parts) != 2:
        raise RepositoryError(
            "Expected https://github.com/owner/repository"
        )

    owner, repo = parts
    repo = repo.removesuffix(".git")

    pattern = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}"

    if not re.fullmatch(pattern, owner):
        raise RepositoryError("Invalid GitHub owner")

    if not re.fullmatch(pattern, repo):
        raise RepositoryError("Invalid repository name")

    return f"https://github.com/{owner}/{repo}.git"


class NoRepositoryRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def verify_public_repository(url):

    repository = (
        validate_github_url(url)
        .removeprefix("https://github.com/")
        .removesuffix(".git")
    )

    request = Request(
        f"https://api.github.com/repos/{repository}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "CodeDrift-Guard",
        },
    )

    try:
        opener = build_opener(NoRepositoryRedirect())

        with opener.open(request, timeout=20) as response:
            raw = response.read(1000001)

        if len(raw) > 1000000:
            raise ValueError("Response too large")

        details = json.loads(raw)

    except Exception:
        raise RepositoryError(
            "Unable to verify public GitHub repository."
        ) from None

    if (
        details.get("private") is not False
        or details.get("disabled")
        or details.get("full_name", "").lower() != repository.lower()
    ):
        raise RepositoryError(
            "Only accessible public repositories are supported."
        )


def clone_repository(url: str, destination: str | Path) -> Path:
    safe_url = validate_github_url(url)

    if os.getenv("CODEDRIFT_MULTI_USER") == "1":
        verify_public_repository(safe_url)
    destination = Path(destination).resolve()

    if destination.exists():
        raise RepositoryError("Destination already exists")

    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"
    environment["GIT_LFS_SKIP_SMUDGE"] = "1"

    try:
        subprocess.run(
            [
                "git",
                "-c", "protocol.file.allow=never",
                "-c", "http.followRedirects=false",
                "-c", "credential.helper=",
                "-c", "core.hooksPath=/dev/null",
                "clone",
                "--depth", "1",
                "--single-branch",
                "--no-tags",
                safe_url,
                str(destination),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
            env=environment,
        )
    except (
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        FileNotFoundError,
    ) as error:
        shutil.rmtree(destination, ignore_errors=True)
        raise RepositoryError(
            f"Unable to clone repository: {type(error).__name__}"
        ) from error

    if os.getenv("CODEDRIFT_MULTI_USER") == "1":
        for item in destination.rglob("*"):
            if item.is_symlink():
                shutil.rmtree(destination, ignore_errors=True)
                raise RepositoryError(
                    "Repositories containing symbolic links are not supported."
                )

    return destination
