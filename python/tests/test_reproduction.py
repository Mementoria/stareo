"""The reference pipeline rebuilds exactly the patterns that the September 2026 prototype made."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from print_checks import load_rows

DATA = Path(__file__).resolve().parent / 'data'
PRINTED = json.loads((DATA / 'printed-patterns.json').read_text())['patterns']

# Each printed pattern: the design, whether its depth is reversed, and the pattern file.
BUILDS = {
    'sphere': ('sphere', False, 'pattern.json'),
    'sphere-reversed': ('sphere', True, 'pattern.json'),
    'benchy-drawn-opposite': ('benchy-drawn', True, 'pattern.json'),
    'sunset-benchy': ('sunset-benchy', False, 'pattern.json'),
    'sunset-benchy-four-color': ('sunset-benchy', False, 'pattern-four-color.json'),
    'benchy-model': ('benchy-model', False, 'pattern.json'),
    'spiral': ('spiral', False, 'pattern.json'),
}


# Builds that weren't printed, each with its design, whether its depth is
# reversed, and the SHA-256 of the pattern the September 2026 prototype made for it.
UNPRINTED = {
    'benchy-drawn': ('benchy-drawn', False, '942fc243cd3d6d08cfb2589243f4abcd089799de4b87eb67810de89c2fed967f'),
    'benchy-model-opposite': ('benchy-model', True,
                              '283853003471457253815ee972a5cbfa9c8456502c615d94593e140b35ca3ef3'),
    'spiral-opposite': ('spiral', True, '88db0d4075968a793cae42012580ae498dea8fe11e5b7d75f929ac22cc6c0773'),
}


def pattern_sha256(rows) -> str:
    """SHA-256 of rows of [start, end, level], boundaries rounded to 0.00001 mm, as compact JSON."""
    canonical = [[[round(a, 5), round(b, 5), level] for a, b, level in row] for row in rows]
    return hashlib.sha256(json.dumps(canonical, separators=(',', ':')).encode()).hexdigest()


def test_every_printed_pattern_has_a_build():
    assert set(BUILDS) == set(PRINTED)


def test_the_hash_ignores_noise_below_the_rounding():
    rows = [[(0., 31.68, 2), (31.68, 199.68, 0)]]
    noisy = [[[0., 31.680000001, 2], [31.679999999, 199.68, 0]]]
    assert pattern_sha256(noisy) == pattern_sha256(rows)
    assert pattern_sha256([[(0., 31.6801, 2), (31.6801, 199.68, 0)]]) != pattern_sha256(rows)


@pytest.mark.slow
@pytest.mark.parametrize('name', sorted(BUILDS))
def test_the_build_matches_the_printed_pattern(name, build_print):
    design, opposite_depth, pattern = BUILDS[name]
    rows = load_rows(build_print(design, opposite_depth) / pattern)
    assert pattern_sha256(rows) == PRINTED[name], f'{name} no longer matches the printed pattern'


@pytest.mark.slow
@pytest.mark.parametrize('name', sorted(UNPRINTED))
def test_the_unprinted_builds_are_unchanged(name, build_print):
    design, opposite_depth, digest = UNPRINTED[name]
    rows = load_rows(build_print(design, opposite_depth) / 'pattern.json')
    assert pattern_sha256(rows) == digest, f'{name} has changed'
