import os
from codedrift.updates.npm_pipeline import prepare_npm_update
from codedrift.updates.manifest_editor import is_requirements_manifest
from codedrift.dependency.text_encoding import decode_manifest, encode_manifest
from codedrift.updates.github_app_auth import GitHubAppAuth, NoRedirectHandler
import json
import base64
import html

from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from uuid import uuid4

from codedrift.repository.github_client import validate_github_url
from codedrift.updates.manifest_editor import (
    update_requirement,
    is_requirements_manifest,
    UpdateError,
)


class GitHubWriter:

    def __init__(self, repository_url, user_token=None):

        self.auth = GitHubAppAuth()
        if user_token is not None:
            if not user_token:
                raise UpdateError("GitHub user authorization required.")

            self.token = user_token
        else:
            if os.getenv("CODEDRIFT_MULTI_USER") == "1":
                raise UpdateError("GitHub user authorization required.")

            self.token = self.auth.get_installation_token(repository_url)
        self.opener = build_opener(NoRedirectHandler())

        safe_url = validate_github_url(repository_url)

        self.repository = (
            safe_url
            .removeprefix("https://github.com/")
            .removesuffix(".git")
        )

        self.base_url = (
            f"https://api.github.com/repos/{self.repository}"
        )

    def request(self, method, path="", data=None):

        body = (
            json.dumps(data).encode("utf-8")
            if data is not None
            else None
        )

        request = Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "CodeDrift",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

        try:
            with self.opener.open(request, timeout=30) as response:
                content = response.read(10_000_001)

                if len(content) > 10_000_000:
                    raise UpdateError(
                        "GitHub response exceeds size limit."
                    )

                return (
                    json.loads(content)
                    if content
                    else {}
                )

        except HTTPError as error:
            raise UpdateError(
                f"GitHub API request failed: HTTP {error.code}"
            ) from None

        except URLError:
            raise UpdateError(
                "Unable to connect to GitHub."
            ) from None

    def get_repository(self):

        return self.request("GET")

    def get_default_branch(self):

        repository = self.get_repository()

        return repository["default_branch"]

    def get_branch_sha(self, branch):

        result = self.request(
            "GET",
            f"/git/ref/heads/{quote(branch, safe='/')}",
        )

        return result["object"]["sha"]

    def create_branch(self, branch, sha):

        return self.request(
            "POST",
            "/git/refs",
            {
                "ref": f"refs/heads/{branch}",
                "sha": sha,
            },
        )

    def delete_branch(self, branch):

        return self.request(
            "DELETE",
            f"/git/refs/heads/{quote(branch, safe='/')}",
        )

    def get_file(self, path, ref):

        result = self.request(
            "GET",
            f"/contents/{quote(path, safe='/')}"
            f"?ref={quote(ref, safe='')}",
        )

        if (
            not isinstance(result, dict)
            or result.get("type") != "file"
            or result.get("encoding") != "base64"
        ):
            raise UpdateError(
                "Unsupported dependency file."
            )

        content = base64.b64decode(
            result["content"]
        )

        try:
            decoded, encoding = decode_manifest(content)
        except UnicodeError:
            raise UpdateError("Unsupported manifest encoding.") from None

        return {
            "content": decoded,
            "encoding": encoding,
            "sha": result["sha"],
        }

    def update_file(self, path, content, sha, branch, encoding="utf-8"):

        encoded = base64.b64encode(
            encode_manifest(content, encoding)
        ).decode("ascii")

        return self.request(
            "PUT",
            f"/contents/{quote(path, safe='/')}",
            {
                "message": f"CodeDrift: Update {path}",
                "content": encoded,
                "sha": sha,
                "branch": branch,
            },
        )

    def create_pull_request(
        self,
        branch,
        base_branch,
        updates,
    ):

        changes = "\n".join(
            f"- {item['name']}: "
            f"{item['old_version']} -> "
            f"{item['new_version']} "
            f"({item['source']})"
            for item in updates
        )

        def safe(value):
            return html.escape(str(value)).replace(
                "@", "&#64;"
            ).replace("\n", " ").replace("|", "&#124;")

        evidence = [
            "| Package | Candidate security | API findings | Risk | Recommendation |",
            "| --- | --- | --- | --- | --- |",
        ]

        for item in updates:
            evidence.append(
                "| " + " | ".join(
                    safe(value) for value in (
                        item["name"],
                        item.get("candidate_security_status", "unknown"),
                        item.get("breaking_count"),
                        item.get("risk_level", "UNKNOWN"),
                        item.get("recommendation", "unverified"),
                    )
                ) + " |"
            )

        evidence_text = "\n".join(evidence)

        body = (
            "## CodeDrift Dependency Updates\n\n"
            "The following updates were approved:\n\n"
            f"{changes}\n\n"
            "## Analysis evidence\n\n"
            f"{evidence_text}\n\n"
            "Static analysis and vulnerability checks do not "
            "guarantee runtime compatibility.\n\n"
            "## Verification\n\n"
            "Review breaking changes and run compatibility "
            "tests before merging.\n\n"
            "Generated by CodeDrift."
        )

        return self.request(
            "POST",
            "/pulls",
            {
                "title": "Update dependencies using CodeDrift",
                "head": branch,
                "base": base_branch,
                "body": body,
            },
        )

    def get_pull_request(self, number):

        return self.request(
            "GET",
            f"/pulls/{int(number)}",
        )

    def apply_updates(self, updates):

        if not updates:
            raise UpdateError("No updates selected.")

        if len(updates) > 100:
            raise UpdateError(
                "Too many updates in one request."
            )

        repository = self.get_repository()

        base_branch = repository["default_branch"]

        base_sha = self.get_branch_sha(base_branch)

        branch = (
            f"codedrift/dependency-updates-"
            f"{uuid4().hex[:12]}"
        )

        grouped = {}

        for item in updates:
            path = item["source"]
            parts = path.split("/")

            if (
                path.startswith("/")
                or "\\" in path
                or any(part in ("", ".", "..") for part in parts)
            ):
                raise UpdateError("Invalid manifest path.")

            ecosystem = item.get("ecosystem", "pypi")

            python_supported = (
                ecosystem == "pypi"
                and is_requirements_manifest(path)
            )

            npm_supported = (
                ecosystem == "npm"
                and parts[-1] == "package.json"
                and os.getenv("CODEDRIFT_ENABLE_LOCAL_NPM") == "1"
            )

            if not (python_supported or npm_supported):
                raise UpdateError("Unsupported manifest path.")

            grouped.setdefault(path, []).append(item)

        prepared = {}

        for path, items in grouped.items():
            original = self.get_file(path, base_sha)
            content = original["content"]

            if path.split("/")[-1] == "package.json":

                prefix = path.rsplit("/", 1)[0] + "/" if "/" in path else ""

                lock_path = prefix + "package-lock.json"

                for conflict in (
                    "npm-shrinkwrap.json",
                    "pnpm-lock.yaml",
                    "yarn.lock",
                ):
                    try:
                        self.get_file(prefix + conflict, base_sha)
                    except UpdateError as error:
                        if str(error) != "GitHub API request failed: HTTP 404":
                            raise
                    else:
                        raise UpdateError(
                            "Conflicting lockfile requires manual review."
                        )

                lockfile = self.get_file(lock_path, base_sha)

                result = prepare_npm_update(
                    content,
                    lockfile["content"],
                    items,
                )

                prepared[path] = {
                    "content": result["package.json"],
                    "sha": original["sha"],
                    "encoding": original.get("encoding", "utf-8"),
                }

                prepared[lock_path] = {
                    "content": result["package-lock.json"],
                    "sha": lockfile["sha"],
                    "encoding": lockfile.get("encoding", "utf-8"),
                }

            else:
                for item in items:
                    content = update_requirement(
                        content,
                        item["name"],
                        item["old_version"],
                        item["new_version"],
                    )

                prepared[path] = {
                    "content": content,
                    "sha": original["sha"],
                    "encoding": original.get("encoding", "utf-8"),
                }

        if self.get_branch_sha(base_branch) != base_sha:
            raise UpdateError(
                "Repository changed. Please rescan."
            )

        self.create_branch(branch, base_sha)

        try:

            for path, file in prepared.items():

                self.update_file(
                    path,
                    file["content"],
                    file["sha"],
                    branch,
                    file["encoding"],
                )

        except Exception:

            try:
                self.delete_branch(branch)
            except UpdateError:
                pass

            raise

        pull_request = self.create_pull_request(
            branch,
            base_branch,
            updates,
        )

        return {
            "repository": self.repository,
            "branch": branch,
            "base_branch": base_branch,
            "pull_request_number": pull_request["number"],
            "pull_request_url": pull_request["html_url"],
            "status": "pending_merge",
            "updates_count": len(updates),
            "updates": updates,
        }