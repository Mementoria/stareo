"""The license texts in python/, which built wheels and sdists carry, match the repository's."""
from __future__ import annotations

import pytest


@pytest.mark.parametrize(('copy', 'original'), [
    ('python/LICENSE', 'LICENSE'),
    ('python/LICENSE.AGPL-3.0-only.txt', 'LICENSES/AGPL-3.0-only.txt'),
])
def test_the_license_copies_match_the_repository_texts(repo, copy, original):
    assert (repo / copy).read_bytes() == (repo / original).read_bytes(), f'copy {original} to {copy}'
