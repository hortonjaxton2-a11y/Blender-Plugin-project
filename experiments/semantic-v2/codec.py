"""Serialization only; no shared evaluation, dependency or decision logic."""
from fractions import Fraction
import json


def plain(value):
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else {'$q': [value.numerator, value.denominator]}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def encode(value):
    return json.dumps(plain(value), sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def decode(text):
    return json.loads(text, object_hook=lambda x: Fraction(*x['$q']) if set(x) == {'$q'} else x)
