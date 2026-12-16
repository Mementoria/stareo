# Fixtures

Shared test data. The Python reference's tests, the customizer's tests and its
platform check (`customizer/platform-check/check_parts.py`) read it now, and the
web app's tests will once the app is built. The Python reference writes every data
file here (everything except this README); don't edit them by hand. To
regenerate them, run `python -m stareo fixtures` from the repository root.
[python/README.md](../python/README.md#regenerate-the-fixtures) describes each
file, and the Python tests check that these files are exactly what the
package writes.
