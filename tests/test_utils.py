import json

from tests.test_yuos_client import VALID_PROPOSAL_DATA
from yuos_query.data_classes import ProposalInfo, SampleInfo, User
from yuos_query.utils import (
    deserialise_proposals_from_json,
    serialise_proposals_to_json,
)


def test_converting_proposals_to_json_and_back():
    proposal_json = serialise_proposals_to_json(VALID_PROPOSAL_DATA)
    proposals = deserialise_proposals_from_json(proposal_json)
    assert proposals["471120"].id == VALID_PROPOSAL_DATA["471120"].id
    assert proposals["471120"].title == VALID_PROPOSAL_DATA["471120"].title
    assert proposals["471120"].proposer == VALID_PROPOSAL_DATA["471120"].proposer
    assert proposals["471120"].users == VALID_PROPOSAL_DATA["471120"].users
    assert proposals["471120"].db_id == VALID_PROPOSAL_DATA["471120"].db_id

    assert (
        proposals["471120"].samples[0].sample_id
        == VALID_PROPOSAL_DATA["471120"].samples[0].sample_id
    )
    assert (
        proposals["471120"].samples[0].name
        == VALID_PROPOSAL_DATA["471120"].samples[0].name
    )


def test_reading_cache_without_email_gives_empty_email():
    cache_without_email = json.dumps(
        {
            "123456": {
                "id": "123456",
                "title": "A test proposal",
                "proposer": ["John", "Doe", "johndoe", "ESS"],
                "users": [["Jane", "Doe", "janedoe", "ESS"]],
                "db_id": 0,
                "samples": [],
            }
        }
    )

    proposals = deserialise_proposals_from_json(cache_without_email)

    assert proposals["123456"].proposer == User("John", "Doe", "johndoe", "ESS", "")
    assert proposals["123456"].users == [User("Jane", "Doe", "janedoe", "ESS", "")]


def test_deprecated_sample_id_attribute_still_works():
    sample = VALID_PROPOSAL_DATA["471120"].samples[0]

    assert sample.id == sample.sample_id == "262e2b02-be1a-4dd8-8152-8ba9f1a37188"


def test_cache_has_sample_id_under_both_old_and_new_key():
    cache = json.loads(serialise_proposals_to_json(VALID_PROPOSAL_DATA))

    sample = cache["471120"]["samples"][0]

    assert sample["sample_id"] == "262e2b02-be1a-4dd8-8152-8ba9f1a37188"
    assert sample["id"] == sample["sample_id"]


def test_reading_cache_with_only_old_sample_id_key():
    old_cache = json.loads(serialise_proposals_to_json(VALID_PROPOSAL_DATA))
    for sample in old_cache["471120"]["samples"]:
        del sample["sample_id"]

    proposals = deserialise_proposals_from_json(json.dumps(old_cache))

    assert (
        proposals["471120"].samples[0].sample_id
        == "262e2b02-be1a-4dd8-8152-8ba9f1a37188"
    )


def test_parent_sample_id_is_in_cache_only_when_set():
    proposals = {
        "123456": ProposalInfo(
            id="123456",
            title="A test proposal",
            proposer=User("John", "Doe", "johndoe", "ESS"),
            users=[],
            db_id=0,
            samples=[
                SampleInfo("instance-1", "AIR", {}, parent_sample_id="class-1"),
                SampleInfo("class-1", "AIR", {}),
            ],
        )
    }

    cache = serialise_proposals_to_json(proposals)
    with_parent, without_parent = json.loads(cache)["123456"]["samples"]
    samples = deserialise_proposals_from_json(cache)["123456"].samples

    assert with_parent["parent_sample_id"] == "class-1"
    assert "parent_sample_id" not in without_parent
    assert [s.parent_sample_id for s in samples] == ["class-1", None]
