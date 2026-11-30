from unittest import mock
from urllib.parse import unquote

import pytest
from example_data import get_sample_example_data, get_ymir_example_data
from yuos_query.data_classes import User
from yuos_query.exceptions import UnknownInstrumentException
from yuos_query.proposal_system_scicat import ProposalRequester

YMIR_UUID = "ebfb7106-b885-4eda-b414-3f6fb80443e4"
DREAM_UUID = "554e7fe2-a16e-11ed-bafb-f34f3b09d136"
KNOWN_PROPOSAL_ID = "711730"

INSTRUMENT_INFO_RESPONSE = [
    {"name": "YMIR", "id": YMIR_UUID},
    {"name": "DREAM", "id": DREAM_UUID},
]


def _make_mock_response(data, status_code=200):
    response = mock.Mock()
    response.status_code = status_code
    response.json.return_value = data
    response.raise_for_status = mock.Mock()
    return response


def _url_based_get(url, **kwargs):
    if "/api/v3/instruments" in url:
        return _make_mock_response(INSTRUMENT_INFO_RESPONSE)
    elif "/api/v3/proposals" in url:
        return _make_mock_response(get_ymir_example_data())
    elif "/api/v3/samples" in url:
        return _make_mock_response([])
    raise ValueError(f"Unexpected URL: {url}")


def test_gets_proposal_information():
    with mock.patch("requests.get", side_effect=_url_based_get):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposals = system.get_proposals_for_instrument("ymir")

    assert len(proposals) == 10
    assert (
        proposals[KNOWN_PROPOSAL_ID].title
        == "Spin Dynamics in Kagome Quantum Spin Liquids"
    )
    assert proposals[KNOWN_PROPOSAL_ID].id == KNOWN_PROPOSAL_ID
    assert proposals[KNOWN_PROPOSAL_ID].proposer == User(
        firstname="Jekabs",
        lastname="Karklins",
        fed_id="jekabskarklins",
        organisation="",
        email="sisixa1543@gxuzi.com",
    )
    assert proposals[KNOWN_PROPOSAL_ID].users == []


def test_ignore_instrument_name_case():
    with mock.patch("requests.get", side_effect=_url_based_get):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposals = system.get_proposals_for_instrument("yMiR")

    assert len(proposals) == 10


def test_unrecognised_instrument_raises():
    with mock.patch("requests.get", side_effect=_url_based_get):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})

        with pytest.raises(UnknownInstrumentException):
            system.get_proposals_for_instrument("NOT AN INSTRUMENT")


def test_get_proposal_by_id():
    single_proposal = [
        p for p in get_ymir_example_data() if p["proposalId"] == KNOWN_PROPOSAL_ID
    ]
    single_sample = [
        s for s in get_sample_example_data() if s["proposalId"] == KNOWN_PROPOSAL_ID
    ]

    def _get_by_id(url, **kwargs):
        if "/api/v3/proposals" in url:
            return _make_mock_response(single_proposal)
        elif "/api/v3/samples" in url:
            return _make_mock_response(single_sample)
        raise ValueError(f"Unexpected URL: {url}")

    with mock.patch("requests.get", side_effect=_get_by_id):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id(KNOWN_PROPOSAL_ID)

    assert proposal is not None
    assert proposal.id == KNOWN_PROPOSAL_ID
    assert proposal.title == "Spin Dynamics in Kagome Quantum Spin Liquids"
    assert proposal.proposer == User(
        firstname="Jekabs",
        lastname="Karklins",
        fed_id="jekabskarklins",
        organisation="",
        email="sisixa1543@gxuzi.com",
    )
    assert proposal.users == []


def test_extracts_sample_id_and_name():
    proposal_with_sample = {
        "proposalId": KNOWN_PROPOSAL_ID,
        "title": "Sample metadata",
        "samples": [
            {
                "_id": "262e2b02-be1a-4dd8-8152-8ba9f1a37188",
                "sampleId": "262e2b02-be1a-4dd8-8152-8ba9f1a37188",
                "sampleName": "cathode coin cell (Charged)",
            }
        ],
    }

    def _get_by_id(url, **kwargs):
        if "/api/v3/proposals" in url:
            return _make_mock_response([proposal_with_sample])
        elif "/api/v3/samples" in url:
            return _make_mock_response([])
        raise ValueError(f"Unexpected URL: {url}")

    with mock.patch("requests.get", side_effect=_get_by_id):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id(KNOWN_PROPOSAL_ID)

    assert len(proposal.samples) == 1
    sample = proposal.samples[0]
    assert sample.id == "262e2b02-be1a-4dd8-8152-8ba9f1a37188"
    assert sample.name == "cathode coin cell (Charged)"


def test_get_proposal_by_id_returns_none_when_not_found():
    with mock.patch("requests.get", return_value=_make_mock_response([])):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id("000000")

    assert proposal is None


def _meta(value):
    return {"value": value}


PROPOSAL_WITH_USERS = {
    "proposalId": "259600",
    "pi_email": "junjie.quan@ess.eu",
    "title": "Sample testing 2026/06/10",
    "samples": [],
    "metadata": {
        "pi_firstname": _meta("Junjie"),
        "pi_lastname": _meta("Quan"),
        "pi_affiliation": _meta("European Spallation Source ERIC (ESS)"),
        "pi_orcid": _meta("junjiequan"),
        "visitor_1_firstname": _meta("junjie"),
        "visitor_1_lastname": _meta("quan"),
        "visitor_1_email": _meta("junjie@example.com"),
        "visitor_1_orcid": _meta("junjiequan"),
        "visitor_2_firstname": _meta("Yoganandan"),
        "visitor_2_lastname": _meta("Pandiyan"),
        "visitor_2_email": _meta("yoganandan@example.com"),
        "visitor_2_orcid": _meta("yoganandanpandiyan"),
        "visitor_3_firstname": _meta("Jekabs"),
        "visitor_3_lastname": _meta("Karklins"),
        "visitor_3_email": _meta("jekabs@example.com"),
        "visitor_3_orcid": _meta("jekabskarklins"),
    },
}


def test_extracts_visitors_as_users():
    def _get_by_id(url, **kwargs):
        if "/api/v3/proposals" in url:
            return _make_mock_response([PROPOSAL_WITH_USERS])
        elif "/api/v3/samples" in url:
            return _make_mock_response([])
        raise ValueError(f"Unexpected URL: {url}")

    with mock.patch("requests.get", side_effect=_get_by_id):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id("259600")

    assert proposal.users == [
        User(
            firstname="junjie",
            lastname="quan",
            fed_id="junjiequan",
            organisation="",
            email="junjie@example.com",
        ),
        User(
            firstname="Yoganandan",
            lastname="Pandiyan",
            fed_id="yoganandanpandiyan",
            organisation="",
            email="yoganandan@example.com",
        ),
        User(
            firstname="Jekabs",
            lastname="Karklins",
            fed_id="jekabskarklins",
            organisation="",
            email="jekabs@example.com",
        ),
    ]


PROPOSAL_WITH_PI_IN_METADATA = {
    "proposalId": "722882-1",
    "parentProposalId": "722882",
    "title": "Bifrost cold commissioning - 722882-1",
    "samples": [],
    "metadata": {
        "pi_firstname": _meta("Jonas"),
        "pi_lastname": _meta("Petersson"),
        "pi_email": _meta("jonas.petersson@ess.eu"),
        "pi_orcid": _meta("0000-0001-2345-6789"),
        "pi_affiliation": _meta("European Spallation Source ERIC (ESS)"),
        "number_of_visitors": _meta(0),
    },
}


def test_extracts_proposer_from_metadata():
    def _get_by_id(url, **kwargs):
        if "/api/v3/proposals" in url:
            return _make_mock_response([PROPOSAL_WITH_PI_IN_METADATA])
        elif "/api/v3/samples" in url:
            return _make_mock_response([])
        raise ValueError(f"Unexpected URL: {url}")

    with mock.patch("requests.get", side_effect=_get_by_id):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id("722882")

    assert proposal.proposer == User(
        firstname="Jonas",
        lastname="Petersson",
        fed_id="0000-0001-2345-6789",
        organisation="European Spallation Source ERIC (ESS)",
        email="jonas.petersson@ess.eu",
    )


def test_populates_proposer_organisation_from_metadata():
    def _get_by_id(url, **kwargs):
        if "/api/v3/proposals" in url:
            return _make_mock_response([PROPOSAL_WITH_USERS])
        elif "/api/v3/samples" in url:
            return _make_mock_response([])
        raise ValueError(f"Unexpected URL: {url}")

    with mock.patch("requests.get", side_effect=_get_by_id):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id("259600")

    assert proposal.proposer == User(
        firstname="Junjie",
        lastname="Quan",
        fed_id="junjiequan",
        organisation="European Spallation Source ERIC (ESS)",
        email="junjie.quan@ess.eu",
    )


def _experiment(experiment_id, parent_id, title):
    return {
        "proposalId": experiment_id,
        "parentProposalId": parent_id,
        "title": title,
        "samples": [],
        "metadata": {},
    }


# Deliberately unsorted.
SIBLING_EXPERIMENTS = [
    _experiment("530878-3", "530878", "Third"),
    _experiment("530878-1", "530878", "First"),
    _experiment("530878-2", "530878", "Second"),
]


def test_experiment_id_is_populated():
    with mock.patch("requests.get", side_effect=_url_based_get):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposals = system.get_proposals_for_instrument("ymir")

    assert proposals[KNOWN_PROPOSAL_ID].experiment_id == KNOWN_PROPOSAL_ID


def test_lowest_experiment_wins_for_instrument_query():
    def _get(url, **kwargs):
        if "/api/v3/instruments" in url:
            return _make_mock_response(INSTRUMENT_INFO_RESPONSE)
        return _make_mock_response(SIBLING_EXPERIMENTS)

    with mock.patch("requests.get", side_effect=_get):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposals = system.get_proposals_for_instrument("ymir")

    assert list(proposals) == ["530878"]
    assert proposals["530878"].id == "530878"
    assert proposals["530878"].experiment_id == "530878-1"
    assert proposals["530878"].title == "First"


def test_lowest_experiment_wins_for_lookup_by_id():
    with mock.patch(
        "requests.get", return_value=_make_mock_response(SIBLING_EXPERIMENTS)
    ):
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        proposal = system.get_proposal_by_id("530878")

    assert proposal.id == "530878"
    assert proposal.experiment_id == "530878-1"


def test_lookup_by_id_only_asks_for_active_experiments():
    with mock.patch("requests.get", return_value=_make_mock_response([])) as mock_get:
        system = ProposalRequester("https://scicat.example.com", ":: token ::", {})
        system.get_proposal_by_id("530878")

    assert "status_experiment.value" in unquote(mock_get.call_args.args[0])
