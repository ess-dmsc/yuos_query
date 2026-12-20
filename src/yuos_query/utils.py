import json

from yuos_query.data_classes import ProposalInfo, SampleInfo, User


def serialise_proposals_to_json(proposals):
    json_proposals = {}
    for id, proposal in proposals.items():
        json_proposal = proposal._asdict()
        json_proposal["samples"] = [
            _serialise_sample(sample) for sample in proposal.samples
        ]
        json_proposals[id] = json_proposal

    return json.dumps(json_proposals, indent=4)


def _serialise_sample(sample):
    # "id" is deprecated, but clients up to 0.5.0 cannot read the cache without it
    json_sample = {"id": sample.sample_id, **sample._asdict()}
    if sample.parent_sample_id is None:
        del json_sample["parent_sample_id"]
    return json_sample


def deserialise_proposals_from_json(json_proposals):
    proposals = {}
    for id, value in json.loads(json_proposals).items():
        proposal = ProposalInfo(
            id=value["id"],
            title=value["title"],
            proposer=User(*value["proposer"]),
            users=[User(*user) for user in value["users"]],
            db_id=value["db_id"],
            samples=[
                SampleInfo(
                    # Cache files written by 0.5.0 and earlier only have "id"
                    sample_id=sample.get("sample_id") or sample["id"],
                    name=sample["name"],
                    characteristics=sample["characteristics"],
                    parent_sample_id=sample.get("parent_sample_id"),
                )
                for sample in value["samples"]
            ],
        )
        proposals[id] = proposal

    return proposals
