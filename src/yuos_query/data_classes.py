from typing import Dict, List, NamedTuple


class SampleInfo(NamedTuple):
    sample_id: str
    name: str
    characteristics: Dict

    @property
    def id(self) -> str:
        """Deprecated: use sample_id instead."""
        return self.sample_id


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
