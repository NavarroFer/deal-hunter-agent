"""Contador anónimo de personas."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import people


class PeopleTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "people.txt"
        env = patch.dict(os.environ, {"AGENT_SEED": "test-seed", "PEOPLE_FILE": str(self.path)})
        env.start()
        self.addCleanup(env.stop)

    def codes(self) -> list[str]:
        return self.path.read_text(encoding="utf-8").split() if self.path.exists() else []

    def test_counts_each_person_once(self) -> None:
        for sender in ("agent1qana", "agent1qbeto", "agent1qana"):
            people.record_person(sender)
        self.assertEqual(len(self.codes()), 2)
        self.assertNotIn("agent1q", self.path.read_text(encoding="utf-8"))

    def test_without_seed_or_sender_writes_nothing(self) -> None:
        people.record_person("   ")
        with patch.dict(os.environ, {"AGENT_SEED": ""}):
            people.record_person("agent1qana")
        self.assertEqual(self.codes(), [])

    def test_a_write_error_does_not_raise(self) -> None:
        with patch.dict(os.environ, {"PEOPLE_FILE": str(self.path.parent / "no" / "people.txt")}):
            people.record_person("agent1qana")


if __name__ == "__main__":
    unittest.main()
