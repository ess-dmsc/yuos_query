from typing import Dict, List, NamedTuple, Optional


class SampleInfo(NamedTuple):
    sample_id: str
    name: str
    characteristics: Dict
    # For a Sample Instance, the id of the Sample Class it was made from
    parent_sample_id: Optional[str] = None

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
