# Contributing to Stareo

Thanks for your interest in Stareo. The project is still being set up, so please open an issue to discuss a change before you send a large pull request.

## Sign off your commits

Every commit in a pull request must be signed off under the [Developer Certificate of Origin 1.1](https://developercertificate.org/) (DCO). In short, signing off certifies that:

- you created the change, or received it under a compatible license, and you have the right to submit it under the license that applies to the files it touches;
- you understand that your contribution and sign-off, including your name and email address, are public and kept permanently.

To keep your email address private, set Git's `user.email` to the noreply address that GitHub lists under Settings > Emails (`git config user.email` followed by that address) before you commit. The commit's author and its sign-off then both use it.

Sign off a commit with:

```bash
git commit -s
```

This adds a line such as `Signed-off-by: Your Name <you@example.com>` to the commit message, with the same name and email address as the commit's author. On every pull request, the Commit checks job in CI requires each commit to have a sign-off whose email address matches its author's. Commits that Dependabot makes in its own pull requests are exempt. To sign off commits you have already made, run `git rebase --signoff HEAD~N`, where N is the number of commits in your pull request, then run `git push --force-with-lease`. Pull requests with commits that aren't signed off won't be merged.

## How contributions are licensed

A contribution is licensed the same way as the files it adds or changes:

- Code, the customizer's `.scad` files and documentation are under the MIT License.
- Print files (3MF projects, 3D model files, sample SVGs, the platform check's SVGs and photos of prints) are under CC BY-NC-SA 4.0, except the printer settings inside a Bambu Studio project 3MF.
- Files made by others keep their own license: `models/3DBenchy.stl` is CC0, and the Bambu Studio presets in `python/src/stareo/data/`, like the printer settings inside Bambu Studio project 3MFs, are AGPL 3.0.

A Bambu Studio project 3MF needs its own annotation at the end of `REUSE.toml`, with `precedence = "aggregate"`, Bambu Lab among its copyright holders and `CC-BY-NC-SA-4.0 AND AGPL-3.0-only` as its license. With `aggregate`, the copyright line in the 3MF's `.license` file is added to Bambu Lab's instead of replacing it. Without one, `reuse lint` still passes but labels the whole file CC BY-NC-SA 4.0, which leaves out the AGPL printer settings inside it.

`REUSE.toml` gives the license for each path. You keep the copyright in your contribution. If you add a new file, put your own copyright line in it: a comment such as <!-- REUSE-IgnoreStart -->`SPDX-FileCopyrightText: 2026 Your Name`<!-- REUSE-IgnoreEnd --> for a text file, or a `<filename>.license` file next to an image or a 3MF file containing that line. The license still comes from `REUSE.toml`.

Please don't add files made by someone else unless their license allows it. If you do add one:

- add an annotation for it at the end of `REUSE.toml` with its original copyright holder and license (the last matching annotation wins);
- if its license isn't in `LICENSES/` yet, add the text with `reuse download <SPDX-ID>`;
- run `reuse lint` to check.

## Tests

The Python reference's tests and the customizer's tests and checks run on every pull request. [python/README.md](python/README.md#run-the-tests) says how to run the Python tests, and [customizer/README.md](customizer/README.md#run-the-tests) says how to run the customizer's tests, lint and platform check, with an installed OpenSCAD or one of CI's pinned Docker images.

The customizer's published parameters are permanent: a parameter never takes away a value it accepted. Don't rename or remove a parameter, change its type, drop an option value, narrow its range, change a slider's step so that its old values fall off the grid, or limit a free text or number parameter with options, a range or a text limit. `customizer/tests/data/parameters.json` is a snapshot of them. The tests fail on a change to the declarations in the snapshot that breaks the rule, and on a top-level `assert` that refuses a published option value or either end of a published range. Check any other new `assert` against the rule yourself. If your change adds a parameter, an option or a wider range, moves a parameter to another group or renames a group, regenerate the snapshot with `python customizer/tests/update_parameters.py` and commit it with the change.

Some generated files are committed, because the tests and the other parts of Stareo compare against them: `fixtures/`, `customizer/samples/benchy-atlas.svg` and `customizer/platform-check/benchy-with-marker.svg`. If your change alters what the Python reference writes, regenerate them from the repository root and commit them with the change:

```bash
python -m stareo fixtures
python -m stareo atlas customizer/samples/benchy-atlas.svg
python -m stareo atlas customizer/platform-check/benchy-with-marker.svg --marker
```

`python/tests/data/printed-patterns.json` records a SHA-256 digest of each printed pattern the package rebuilds. Don't edit it to make a test pass: a change there means the printed designs would change.

## Pull requests

- Keep each pull request to one change, and explain why it's needed.
- Pull requests are merged by rebasing their commits onto `main`, so each commit should make sense on its own and be signed off. To bring your branch up to date, rebase it on `main` instead of merging `main` into it.
- Don't commit generated output, such as built apps or sliced printer files, unless the change is about that output. The committed fixtures and Benchy SVGs above are the exception.
- Remove location data from photos before adding them (for example `exiftool -gps:all= -xmp:geotag= photo.jpg`), and check a 3MF project's metadata for names, paths, account details and printer connection settings (print host, API key, access code) before committing it.
- CI fails on paths to personal folders, local host names, email addresses and printer connection settings in committed files, including the text inside 3MF projects. It also fails on local working files, such as editor or assistant settings and planning notes. The Commit checks job applies the same checks to the lines and files that each commit of a pull request adds, so remove such a line or file with `git rebase -i` from the commit that adds it, not in a later commit. Check new files before committing them with `python .github/scripts/check_personal_paths.py --untracked` and `python .github/scripts/check_local_files.py --untracked`.
- Report security problems privately, as [SECURITY.md](SECURITY.md) describes, not in an issue or pull request.
