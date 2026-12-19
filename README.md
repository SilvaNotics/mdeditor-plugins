# Official MDEditor plugins

These plugins are installed separately from MDEditor. Each directory has its own manifest,
pyproject.toml, uv.lock and tests, and produces a standalone ZIP. The desktop and terminal use the
same MDEditor document-plugin protocol v1.

| Plugin | Operation |
| --- | --- |
| [Paper PDF](paper-pdf/README.md) | Journal-inspired PDF export with paged preview |

Build one plugin with `python tools/build-plugin.py paper-pdf`. The first build downloads font assets into an ignored repository cache and checks every file against `paper-pdf/fonts/assets.lock.json`; the resulting ZIP remains fully offline at runtime. Each plugin owns its `pyproject.toml`, virtual environment and tests. Generated ZIPs go to the ignored repository-level `dist/` directory. Install the ZIP from MDEditor's Settings →
Plugins, or with `mdeditor plugin install dist/io.mdeditor.paper-pdf-0.2.7.zip`. Enable the plugin after installation. The desktop editor prepares a private runtime. The CLI
can reuse a runtime already prepared by the desktop editor in the same data directory. An update requires enabling the new code
again. See the plugin README for the dependencies and example CLI use.

## Releases

Each plugin has its own version in its manifest and pyproject.toml. Release Paper PDF with
the annotated tag `paper-pdf/v<version>`; the workflow verifies that tag against the plugin
metadata, builds and tests one portable ZIP on Windows, then attaches it to a GitHub release.
The same ZIP installs on Windows, macOS and Linux; Python dependencies are provisioned
privately for the destination platform by the editor. Browser-backed plugins use the Microsoft
Edge or Google Chrome already installed on that machine; MDEditor does not download a browser.
Font binaries are downloaded and hash checked during packaging, never committed.
