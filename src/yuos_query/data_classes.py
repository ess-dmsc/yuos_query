from typing import Dict, List, NamedTuple


class SampleInfo(NamedTuple):
    id: str
    name: str
    characteristics: Dict


class User(NamedTuple):
    firstname: str
    lastname: str
    fed_id: str
    organisation: str
    email: str = ""


class ProposalInfo(NamedTuple):
    id: str
    title: str
    proposer: User
    users: List[User]
    db_id: int
    samples: List[SampleInfo]
    # SciCat experiment (child proposal) id, e.g. "123456-1"; `id` holds
    # the parent proposal id, e.g. "123456".
    experiment_id: str = ""
