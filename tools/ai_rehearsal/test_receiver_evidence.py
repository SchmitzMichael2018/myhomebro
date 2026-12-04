import json
import unittest
from receiver_evidence import FIXED, GATES, MAX_BYTES, InvalidEvidence, validate

class EvidenceTests(unittest.TestCase):
    def fixture(self):
        # Entirely synthetic, including host-isolation assertions.
        return dict(FIXED, completed_utc='2026-12-04T15:00:00Z',
                    python_version='3.13.5', sqlite_version='3.46.1',
                    gates=dict.fromkeys(GATES, True))

    def check(self, obj):
        return validate(json.dumps(obj).encode())

    def test_synthetic_shape_only(self):
        self.assertEqual(self.check(self.fixture()), 'FORMAT_VALID_UNVERIFIED')

    def test_missing_or_extra_field(self):
        for key in self.fixture():
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                obj = self.fixture(); del obj[key]; self.check(obj)
        obj = self.fixture(); obj['raw_log'] = 'synthetic not permitted'
        with self.assertRaises(InvalidEvidence): self.check(obj)

    def test_every_fixed_claim_must_match(self):
        for key in FIXED:
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                obj = self.fixture(); obj[key] = 'wrong'; self.check(obj)

    def test_failed_or_missing_gate(self):
        for key in GATES:
            for val in (False, 1, 'true', None):
                with self.subTest(key=key, val=val), self.assertRaises(InvalidEvidence):
                    obj = self.fixture(); obj['gates'][key] = val; self.check(obj)
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                obj = self.fixture(); del obj['gates'][key]; self.check(obj)
        obj = self.fixture(); obj['gates']['extra'] = True
        with self.assertRaises(InvalidEvidence): self.check(obj)

    def test_strict_numbers_and_booleans(self):
        for key, value in (('first_jobs', True), ('tests_run', 36.0), ('usage_cents', False), ('disabled_unchanged', 1)):
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                obj = self.fixture(); obj[key] = value; self.check(obj)

    def test_duplicate_keys_even_nested(self):
        for raw in (b'{"schema":1,"schema":1}', b'{"gates":{"x":true,"x":true}}'):
            with self.assertRaisesRegex(InvalidEvidence, 'duplicate_key'): validate(raw)

    def test_bad_input_and_size(self):
        for raw in (b'', b'\xff', b'[]', b'{', b' ' * (MAX_BYTES + 1), b'[' * 1500 + b']' * 1500):
            with self.subTest(length=len(raw)), self.assertRaises(InvalidEvidence): validate(raw)

    def test_timestamp_version_no_free_text(self):
        for key, value in (('completed_utc', '2026-02-30T00:00:00Z'), ('completed_utc', '2026-12-04T15:00:00+00:00'), ('python_version', '3.13.5 extra'), ('sqlite_version', ['3.46.1'])):
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                obj = self.fixture(); obj[key] = value; self.check(obj)

if __name__ == '__main__':
    unittest.main()
