"""Self-contained exact Fraction/JSON codec, binary32 helpers, and SHA-256 digest for CoDesign 0.2."""
from fractions import Fraction
import hashlib
import json
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', float(value)))[0]


def canonical_f32(value):
    return round(f32(value), 6)


def finite_number(x, limit=1e6):
    if isinstance(x, bool):
        return False
    if isinstance(x, Fraction):
        return abs(x) <= Fraction(int(limit))
    return isinstance(x, (int, float)) and math.isfinite(x) and abs(x) <= limit


def to_fraction(x):
    if isinstance(x, bool):
        raise ValueError('布尔值不能作为数值参数')
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, str):
        return Fraction(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError('浮点参数必须有限')
        # Convert UI float cleanly via short decimal representation when exact decimal was typed (e.g. 0.1, 0.25)
        return Fraction(repr(x))
    raise ValueError(f'不支持的数值类型: {type(x).__name__}')


def plain(value):
    if isinstance(value, Fraction):
        return {'$q': [value.numerator, value.denominator]}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def _hook(obj):
    if len(obj) == 1 and '$q' in obj:
        pair = obj['$q']
        if isinstance(pair, list) and len(pair) == 2 and all(type(v) is int for v in pair):
            return Fraction(pair[0], pair[1])
    return obj


def encode(value):
    return json.dumps(plain(value), sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def decode(text):
    if isinstance(text, (bytes, bytearray)):
        text = text.decode('utf-8')
    return json.loads(text, object_hook=_hook)


def digest(value):
    return hashlib.sha256(encode(value).encode('utf-8')).hexdigest()
