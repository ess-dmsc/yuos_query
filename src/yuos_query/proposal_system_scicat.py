import json
import requests
from typing import Dict, Optional
from urllib.parse import quote, urljoin

from yuos_query.data_classes import ProposalInfo, SampleInfo, User
from yuos_query.exceptions import (
    ConnectionException,
    InvalidTokenException,
    ServerException,
    UnknownInstrumentException,
)

# valueSI and unitSI are copies that SciCat adds to fields with a value and a unit
HIDDEN_CHARACTERISTIC_KEYS = {"is_scientific_metadata", "valueSI", "unitSI"}


class ProposalRequester:
    """
    SciCat REST implementation of ProposalRequester.
    Acts as a drop-in replacement for the GraphQL-based ProposalRequester.
    """

    def __init__(self, url: str, token: str, proxies: dict):
        self.url = url
        self.token = token
        self.proxies = proxies

    def _execute_get(self, endpoint: str):
        try:
            headers = {
                "accept": "application/json",
                "Authorization": f"Bearer {self.token}",
            }
            url = urljoin(self.url, endpoint)
            response = requests.get(
                url,
                headers=headers,
                proxies=self.proxies,
                timeout=10.0,
                verify=True,
            )
            if response.status_code in (401, 403):
                raise InvalidTokenException("Invalid or missing token")
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as error:
            raise ServerException(error) from error
        except requests.exceptions.RequestException as error:
            raise ConnectionException(error) from error

    def _get_instrument_id(self, name: str) -> str:
        data = self._execute_get("/api/v3/instruments")
        for inst in data:
            # SciCat stores 'User Office Short Code' in customMetadata, or fallback to 'name'
            short_code = (
                inst.get("customMetadata", {})
                .get("User Office Short Code", {})
                .get("value")
            )
            if not short_code:
                short_code = inst.get("name")

            if short_code and str(short_code).lower() == name.lower():
                # Prefer 'id', fallback to '_id' or 'pid'
                return inst.get("id") or inst.get("_id") or inst.get("pid")

        raise UnknownInstrumentException(f"Unknown instrument {name}")

    @staticmethod
    def _meta_value(metadata: dict, key: str, default: str = "") -> str:
        return metadata.get(key, {}).get("value", default)

    def _extract_proposer(self, prop: dict, metadata: dict) -> User:
        """
        Decode the PI from the proposal metadata.
        """
        first = str(self._meta_value(metadata, "pi_firstname") or "").strip()
        last = str(self._meta_value(metadata, "pi_lastname") or "").strip()
        affiliation = str(self._meta_value(metadata, "pi_affiliation") or "").strip()
        orcid = str(self._meta_value(metadata, "pi_orcid") or "").strip()
        email = str(
            self._meta_value(metadata, "pi_email") or prop.get("pi_email") or ""
        ).strip()
        return User(first, last, orcid, affiliation, email)

    def _extract_users(self, metadata: dict) -> list:
        """
        Decode visitors from the proposal metadata.

        Visitors are stored as flat, indexed keys such as
        ``visitor_1_firstname``, ``visitor_1_lastname``, ``visitor_1_email``,
        ``visitor_1_orcid``.

        :param metadata: The ``metadata`` block of a SciCat proposal.
        :return: List of User objects, one per visitor.
        """
        visitor_indices = set()
        for key in metadata.keys():
            if not key.startswith("visitor_"):
                continue

            parts = key.split("_")
            if len(parts) < 3:
                continue

            try:
                visitor_indices.add(int(parts[1]))
            except ValueError:
                continue

        users = []
        for i in sorted(visitor_indices):
            first = str(self._meta_value(metadata, f"visitor_{i}_firstname")).strip()
            last = str(self._meta_value(metadata, f"visitor_{i}_lastname")).strip()
            fed_id = str(self._meta_value(metadata, f"visitor_{i}_orcid")).strip()
            affiliation = str(
                self._meta_value(metadata, f"visitor_{i}_affiliation")
            ).strip()
            email = str(self._meta_value(metadata, f"visitor_{i}_email")).strip()
            users.append(User(first, last, fed_id, affiliation, email))
        return users

    def _extract_sample_id(self, sample: dict) -> str:
        return (
            sample.get("sampleId") or sample.get("_id") or sample.get("description", "")
        )

    @staticmethod
    def _extract_characteristics(sample: dict) -> dict:
        """
        Leave out characteristics marked as not scientific, such as internal ids.

        Characteristics without the mark are kept: they can be added by others
        than the connector, which is the only one known to set it.
        """
        characteristics = sample.get("sampleCharacteristics") or {}
        return {
            key: {k: v for k, v in entry.items() if k not in HIDDEN_CHARACTERISTIC_KEYS}
            for key, entry in characteristics.items()
            if isinstance(entry, dict)
            and entry.get("is_scientific_metadata") is not False
        }

    def _extract_samples(self, prop: dict) -> list:
        return [
            SampleInfo(
                id=self._extract_sample_id(s),
                name=s.get("sampleName", ""),
                characteristics=self._extract_characteristics(s),
            )
            for s in prop.get("samples", [])
        ]

    def get_proposals_for_instrument(self, name: str) -> Dict[str, ProposalInfo]:
        """
        Fetch proposals for a given instrument from SciCat, including samples.

        :param name: The short name of the instrument.
        :return: Dictionary of ProposalInfo objects keyed by proposal ID.
        """
        instrument_id = self._get_instrument_id(name)

        filter_query = json.dumps(
            {
                "where": {
                    "instrumentIds": instrument_id,
                    "type": "Experiment",
                    "metadata.status_experiment.value": "ACTIVE",
                },
                "include": [{"relation": "samples"}],
            }
        )
        proposals_data = self._execute_get(
            f"/api/v3/proposals?filters={quote(filter_query)}"
        )

        result = {}
        for prop in proposals_data:
            prop_id = prop.get("parentProposalId", "")
            metadata = prop.get("metadata") or {}
            result[prop_id] = ProposalInfo(
                id=prop_id,
                title=prop.get("title", ""),
                proposer=self._extract_proposer(prop, metadata),
                users=self._extract_users(metadata),
                db_id=0,
                samples=self._extract_samples(prop),
            )

        return result

    def get_proposal_by_id(self, proposal_id: str) -> Optional[ProposalInfo]:
        """
        Fetch a single proposal by its ID from SciCat.

        :param proposal_id: The proposal ID to look up.
        :return: ProposalInfo if found, None otherwise.
        """
        filter_query = json.dumps(
            {
                "where": {"parentProposalId": proposal_id, "type": "Experiment"},
                "include": [{"relation": "samples"}],
            }
        )
        proposals_data = self._execute_get(
            f"/api/v3/proposals?filters={quote(filter_query)}"
        )

        if not proposals_data:
            return None

        # TODO - handle multiple proposals with the same parent proposal ID
        prop = proposals_data[0]
        prop_id = prop.get("parentProposalId", "")
        metadata = prop.get("metadata") or {}

        samples = self._extract_samples(prop)
        return ProposalInfo(
            id=prop_id,
            title=prop.get("title", ""),
            proposer=self._extract_proposer(prop, metadata),
            users=self._extract_users(metadata),
            db_id=0,
            samples=samples,
        )
