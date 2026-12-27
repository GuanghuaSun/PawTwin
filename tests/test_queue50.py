"""Check CPU admission and the upload envelope independently of network timing."""
import json
from unittest import TestCase
from unittest.mock import patch

from src.inference29 import InferenceBusy, InferenceGate
from src.run39 import decode_request


class AdmissionTests(TestCase):
    def test_probe_budget_stays_local_to_probes(self):
        gate = InferenceGate(slots=1)
        with patch.object(gate, "acquire", wraps=gate.acquire) as acquire:
            with self.assertRaises(ValueError):
                with gate.explanation():
                    raise ValueError("transient")
            acquire.assert_called_once_with(timeout=8.0)
            with gate:
                acquire.assert_called_with()
            self.assertEqual(gate._timeout, 2.0)

    def test_probes_share_the_bounded_gate(self):
        gate = InferenceGate(slots=1, pending=0)
        with gate.explanation(), self.assertRaises(InferenceBusy):
            with gate:
                self.fail("no free slot")
        with gate, self.assertRaises(InferenceBusy):
            with gate.explanation():
                self.fail("no free slot")

    def test_large_photo_and_small_messages_use_distinct_budgets(self):
        body = dict(type="receive", revision=1, lang="zh", participate=False, photo="u/3+"*2048)
        self.assertEqual(decode_request(json.dumps(body).encode()), body)
        small = dict(op="send", data=dict(message="早安 ☀"))
        self.assertEqual(decode_request(json.dumps(small, ensure_ascii=False).encode()), small)
        for bad in (dict(body, extra="data"), dict(body, type="style"), dict(body, photo=[1]*2048),
                    dict(body, lang="z"*4300), dict(body, revision={"old": 1}), ["list"]):
            with self.subTest(keys=list(bad)[:5]), self.assertRaises(ValueError):
                decode_request(json.dumps(bad).encode())
