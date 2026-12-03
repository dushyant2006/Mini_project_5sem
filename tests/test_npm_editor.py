import json
import pytest

from codedrift.updates.npm_editor import (
    update_package_json,
    npm_constraint,
)
from codedrift.updates.manifest_editor import UpdateError


@pytest.mark.parametrize("constraint,expected", [
    ("^18.2.0", "^19.2.0"),
    ("~18.2.0", "~19.2.0"),
    ("18.2.0", "19.2.0"),
])
def test_npm_constraint(constraint, expected):
    assert npm_constraint(
        constraint, "19.2.0"
    ) == expected


def sample_update():
    return {
        "name": "react",
        "group": "runtime",
        "constraint": "^18.2.0",
        "old_version": "18.2.0",
        "new_version": "19.2.0",
    }


def test_update_package_json():
    content = json.dumps({
        "name": "dashboard",
        "dependencies": {
            "react": "^18.2.0",
            "axios": "^1.6.0",
        },
        "scripts": {
            "start": "react-scripts start"
        },
    })

    result = json.loads(
        update_package_json(
            content, [sample_update()]
        )
    )

    assert result["dependencies"]["react"] == "^19.2.0"
    assert result["dependencies"]["axios"] == "^1.6.0"
    assert result["scripts"]["start"] == "react-scripts start"


def test_changed_declaration():
    content = '{"dependencies":{"react":"^19.0.0"}}'

    with pytest.raises(UpdateError):
        update_package_json(
            content, [sample_update()]
        )


def test_reject_unsupported_constraint():
    with pytest.raises(UpdateError):
        npm_constraint("workspace:*", "19.2.0")


def test_reject_downgrade():
    item = sample_update()
    item["new_version"] = "17.0.0"

    with pytest.raises(UpdateError):
        update_package_json(
            '{"dependencies":{"react":"^18.2.0"}}',
            [item]
        )
