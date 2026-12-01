"""Reference outputs from BioETL d6967ae0."""

import tempfile
import unittest
from pathlib import Path

from research_devkit.evidence import serialization


class EvidenceCompatibilityTests(unittest.TestCase):
    def test_reference_digests(self) -> None:
        payload = {"nested": [True, None, "\u0430"], "x": 1}
        policy = {
            "claims": {"local": {"required_evidence": ["b", "a"]}},
            "evidence_kinds": {"a": 1, "b": 2},
        }
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "bytes"
            artifact.write_bytes(bytes(range(256)))
            self.assertEqual(serialization.file_digest(artifact),
                             "40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880")
        self.assertEqual(serialization.canonical_digest(payload),
                         "36389a7849333ba302abe7d9c530a9b02288a41a1f3c550b03536636c6688acd")
        self.assertEqual(serialization.command_set_hash(policy, "local"),
                         "fb500edb45b6472a54f678e8f818c290a422a3aca177fccb36bdd34e80dcb011")
        self.assertEqual(serialization.file_digest(None),
                         "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
