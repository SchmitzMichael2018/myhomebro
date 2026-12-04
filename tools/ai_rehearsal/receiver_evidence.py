"""Offline #56 report-shape checker; never authenticates, launches or approves a run."""
import datetime as dt
import json
import re
import sys

PIN = '0176f4ad51b2e24606b16d4bc3c99d092f114956'
HELPER = '4953fa228880e5c28dd6b654f9ecc4d0d272d74c9fb56840980fa2f75d1d0736'
RESULT = '93cfe15cbeb6cda1d06023a94115a5c1c4dfb8fc9c8cc4d7c4efe3e7095c00ae'
MAX_BYTES = 4096
GATES = ('manifest_verified', 'separate_nonroot_identity', 'private_fresh_state',
         'readonly_code', 'cleared_environment_and_fds', 'no_worker_mounts_or_sockets',
         'no_external_network', 'no_listener', 'no_model_executor', 'no_effective_capabilities',
         'no_new_privileges', 'isolated_process_namespace', 'private_tmp',
         'resource_limits_enforced', 'process_group_timeout_enforced', 'host_headroom_verified',
         'no_remaining_children_or_listener', 'ledger_mode_0600',
         'simulator_state_pid_start_config_unchanged', 'customer_state_pid_start_config_unchanged')
FIXED = {'schema': 1, 'source_commit': PIN, 'helper_sha256': HELPER,
         'verified_source_blobs': 11, 'tests_run': 36, 'test_exit': 0,
         'skipped': 0, 'expected_failures': 0, 'first_jobs': 1, 'first_receipts': 1,
         'lock_retry_no_partial_rows': True, 'replay_jobs': 1, 'replay_receipts': 2,
         'first_result_sha256': RESULT, 'replay_result_sha256': RESULT,
         'state': 'review', 'usage_cents': 0, 'draft_pr': None,
         'disabled_http_status': 503, 'disabled_unchanged': True}

class InvalidEvidence(ValueError):
    """Fixed reason codes only; never echo untrusted content."""

def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidEvidence('duplicate_key')
        obj[key] = value
    return obj

def _matches(actual, expected):
    return type(actual) is type(expected) and actual == expected

def validate(raw):
    """Reject malformed/incomplete claimed-pass reports; matching claims are not proof."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise InvalidEvidence('size_or_type')
    try:
        obj = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs)
    except InvalidEvidence:
        raise
    except (ValueError, RecursionError):
        raise InvalidEvidence('invalid_json') from None
    if type(obj) is not dict or set(obj) != set(FIXED) | {'completed_utc', 'python_version', 'sqlite_version', 'gates'}:
        raise InvalidEvidence('unexpected_fields')
    for key, expected in FIXED.items():
        if not _matches(obj[key], expected):
            raise InvalidEvidence('fixed_claim_mismatch')
    gates = obj['gates']
    if type(gates) is not dict or set(gates) != set(GATES) or any(gates[k] is not True for k in GATES):
        raise InvalidEvidence('gate_missing_or_failed')
    stamp = obj['completed_utc']
    if type(stamp) is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', stamp):
        raise InvalidEvidence('invalid_timestamp')
    try:
        dt.datetime.strptime(stamp, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        raise InvalidEvidence('invalid_timestamp') from None
    for key in ('python_version', 'sqlite_version'):
        if type(obj[key]) is not str or not re.fullmatch(r'[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}', obj[key]):
            raise InvalidEvidence('invalid_version')
    return 'FORMAT_VALID_UNVERIFIED'

def main():
    try:
        print(validate(sys.stdin.buffer.read(MAX_BYTES + 1)))
    except InvalidEvidence as exc:
        print('REJECTED:' + str(exc), file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
