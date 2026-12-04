"""Synthetic GitHub response normalization only; no transport or authority."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import re

from signal_fixture import Grant, Signal, MAX_BODY, REPO_ID, ISSUE_NUMBER, claim

REPO_URL = 'https://api.github.com/repos/SchmitzMichael2018/myhomebro'
ISSUE_URL = f'{REPO_URL}/issues/{ISSUE_NUMBER}'
MAX_RESPONSE = 131072


@dataclass(frozen=True)
class Response:
    # These are fixture assertions, not authenticated transport metadata.
    url: str
    status: int
    body: bytes


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def _bad_constant(_):
    raise ValueError('invalid constant')


def _object(response, url):
    if (type(response) is not Response or type(response.url) is not str
            or response.url != url or type(response.status) is not int
            or response.status != 200 or type(response.body) is not bytes
            or len(response.body) > MAX_RESPONSE):
        raise ValueError('invalid response')
    value = json.loads(response.body.decode('utf-8'), object_pairs_hook=_pairs,
                       parse_constant=_bad_constant)
    if type(value) is not dict:
        raise ValueError('not an object')
    return value


def _epoch(value):
    if type(value) is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value):
        raise ValueError('invalid timestamp')
    parsed = datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return (parsed - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(seconds=1)


def claim_responses(db, grant, repository, comment, now, *, enabled=False):
    """Only claim a simulation marker from two bounded, synthetic responses.

    The caller must independently establish transport, grant and clock trust
    in any future real design. Neither response can supply the grant or URL.
    Invalid or unavailable input leaves the ledger untouched; DB errors surface.
    """
    if enabled is not True or type(grant) is not Grant:
        return False
    if type(grant.comment_id) is not int or not 0 < grant.comment_id < 2**63:
        return False
    comment_url = f'{REPO_URL}/issues/comments/{grant.comment_id}'
    try:
        repo = _object(repository, REPO_URL)
        data = _object(comment, comment_url)
        if (type(repo.get('id')) is not int or repo['id'] != REPO_ID
                or repo.get('full_name') != 'SchmitzMichael2018/myhomebro'
                or repo.get('url') != REPO_URL
                or data.get('url') != comment_url or data.get('issue_url') != ISSUE_URL
                or type(data.get('id')) is not int or data['id'] != grant.comment_id
                or type(data.get('body')) is not str
                or len(data['body'].encode('utf-8')) > MAX_BODY):
            return False
        signal = Signal(repo['id'], ISSUE_NUMBER, data['id'], data['body'],
                        _epoch(data.get('created_at')), _epoch(data.get('updated_at')))
    except (ValueError, RecursionError, OverflowError):
        return False
    return claim(db, grant, signal, now, enabled=True)
