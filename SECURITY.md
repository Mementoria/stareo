# Security policy

Please report security problems privately, not in a public issue or pull request.

To report one, use GitHub's [private vulnerability reporting form](https://github.com/Mementoria/stareo/security/advisories/new) for this repository. Only you, the maintainers and anyone they invite to help with a fix can see the report until an advisory is published.

If the form isn't available, open an issue that asks for a private contact, and don't include any details of the problem.

## Scope

Stareo has no server of its own. The project site is a static page on GitHub Pages, and the web app, once built, is designed to run entirely in your browser. The most likely problems are in code that reads model, image or SVG files, in any part of the project, and in the repository's GitHub workflows. All reports about Stareo's own code are welcome, including its `.scad` files and Python scripts.

Problems in MakerWorld itself should go to Bambu Lab, and problems with GitHub Pages hosting should go to GitHub.

Only the latest version on the `main` branch is supported.
