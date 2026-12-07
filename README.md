<div align="center">

# RepoScape

**Turn any repository into an interactive neon 3D code city.**

RepoScape maps directories to raised districts, files to buildings, and lines of code to height.
The result is a single portable HTML file with a real-time 3D skyline, instant search, and a
built-in source inspector.

[![Python 3.10+](https://img.shields.io/badge/Python%203.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/ASCTeam-prog/reposcape?style=for-the-badge&logo=github&color=ff2bd6)](https://github.com/ASCTeam-prog/reposcape/releases)
[![GitHub stars](https://img.shields.io/github/stars/ASCTeam-prog/reposcape?style=for-the-badge&logo=github&color=00f0ff)](https://github.com/ASCTeam-prog/reposcape/stargazers)

[![RepoScape 3D code city preview](docs/demo.png)](https://github.io)

</div>

## Why RepoScape?

Reading a directory tree tells you what a project contains. Seeing it as a city tells you how it
is built: where the weight sits, which modules dominate, how the architecture spreads across
districts, and which files deserve a closer look.

RepoScape is designed for that first, fast impression. Point it at a local folder or a public
GitHub repository and get a shareable visualization in seconds, without a server, database, or
account.

## Highlights

- **A real 3D architecture.** Nested directories become illuminated terraces, streets separate
  platforms, and every file becomes a building.
- **Shape carries meaning.** Large modules rise as stepped skyscrapers, tests become hexagonal
  towers, interface files become octagonal towers, and docs or configs stay low in armored
  bunkers.
- **Language-colored neon.** Plotly mesh geometry, glowing outlines, floor beacons, and a live
  legend make the skyline readable at a glance.
- **Click-to-inspect.** Click any tower to open a side panel with its path, language, district,
  LOC share, and the first 80 lines of source. Jump directly to GitHub or VS Code.
- **Instant search.** Press `/`, filter by file name or path, and fly the camera to the matching
  building.
- **One portable artifact.** The output is a static HTML file. Add `--self-contained` to embed
  Plotly and use it completely offline.
- **Fast GitHub mode.** Most repositories require only one or two REST API calls. Exact LOC mode
  streams the source archive from `codeload.github.com`, which does not consume REST quota.
- **Local-first privacy.** Local scans stay local. No code is uploaded anywhere, and an optional
  `GITHUB_TOKEN` is read only from the environment.

## Quick Start

### Download a binary

Prebuilt executables are attached to every [GitHub release](https://github.com/ASCTeam-prog/reposcape/releases):

| Platform | Asset |
| --- | --- |
| Windows x64 | `reposcape-windows-amd64.exe` |
| Linux x64 | `reposcape-linux-amd64` |
| macOS Intel + Apple Silicon | `reposcape-macos-universal` |

```bash
chmod +x reposcape-linux-amd64
./reposcape-linux-amd64 .

chmod +x reposcape-macos-universal
./reposcape-macos-universal .
```

The macOS binary is unsigned. If Gatekeeper blocks it, allow the file in **System Settings >
Privacy & Security**, or remove the quarantine flag after verifying the download:

```bash
xattr -d com.apple.quarantine ./reposcape-macos-universal
```

### Install with pip

```bash
pip install git+https://github.com/ASCTeam-prog/reposcape.git
reposcape --version
```

### Run from source

```bash
git clone https://github.com/ASCTeam-prog/reposcape.git
cd reposcape
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux and macOS
source .venv/bin/activate
```

Then install RepoScape and start a city:

```bash
pip install -e ".[dev]"
reposcape .
```

Python 3.10 or newer is required when installing from source.

## Usage

```bash
# Local project
reposcape .

# Public GitHub repository
reposcape https://github.com/octocat/Hello-World

# Exact GitHub LOC, custom output, open when ready
reposcape https://github.com/psf/requests --loc-mode exact -o requests-city.html --open

# Exclude generated or low-signal paths
reposcape . --exclude "docs/**" --exclude "*.lock"

# Embed Plotly for fully offline use
reposcape . --self-contained
```

By default, RepoScape writes `reposcape_<name>.html` in the current directory. Open that file in
any modern browser directly from disk; no web server is required.

### CLI reference

| Option | Description | Default |
| --- | --- | --- |
| `SOURCE` | Local directory, GitHub URL, or GitHub URL with a ref/subpath | required |
| `-o, --output PATH` | Output HTML file | `reposcape_<name>.html` |
| `--ref REF` | GitHub branch, tag, or commit | repository default |
| `--loc-mode MODE` | `auto`, `estimate`, or `exact` LOC counting | `auto` |
| `--max-files N` | Maximum files included in the city | `10000` |
| `--max-file-mb MB` | Maximum size of one file | `2` |
| `--max-archive-mb MB` | Maximum GitHub archive download | `100` |
| `--max-total-mb MB` | Maximum total downloaded content | `200` |
| `--exclude GLOB` | Exclude a path glob; repeatable | none |
| `--include GLOB` | Include only matching path globs; repeatable | all |
| `--district-depth N` | District nesting depth, `1` to `3` | `3` |
| `--height-metric METRIC` | Height by `loc` or `bytes` | `loc` |
| `--theme NAME` | Visual theme | `neon` |
| `--top-languages N` | Languages shown separately in the legend | `14` |
| `--min-height N` | Minimum building height | `0.7` |
| `--max-height N` | Maximum building height | `22` |
| `--self-contained` | Embed Plotly for offline use | off |
| `--open / --no-open` | Open the result in the default browser | `--no-open` |
| `-q, --quiet` | Suppress progress and summary output | off |
| `--debug` | Show tracebacks for unexpected errors | off |
| `--version` | Print the installed version | |

Set `GITHUB_TOKEN` in the environment to raise the GitHub REST limit from 60 to 5,000 requests
per hour. RepoScape never writes the token to the generated HTML or to logs.

## Reading the City

| Element | Meaning |
| --- | --- |
| Raised neighborhood | Nested directory level |
| Building height | File LOC, or file size with `--height-metric bytes` |
| Building color | Dominant language |
| Stepped tower | Source file with more than 150 LOC |
| Hex tower | Test file |
| Octagonal tower | UI, frontend, or interface module |
| Low bunker | Configuration or documentation |
| Classic tower | Any other source file |
| Glowing floor beacons | Hover targets with file metadata |
| Left HUD title | Repository name, LOC, language, and district counts |

Hover a tower's beacons for a quick summary. Click anywhere on the tower to open the inspector.
Search results focus the camera on the selected building and open the same panel.

## How It Works

1. **Snapshot the source.** Local directories are walked directly. GitHub repositories use the
   REST metadata and Git Trees APIs to resolve the branch and file sizes.
2. **Filter the noise.** Binary files, lock files, minified assets, generated directories
   including `*.egg-info` and `*.dist-info`, and other low-signal paths are removed.
3. **Lay out districts.** A squarified treemap packs nested directory districts and files without
   overlaps. Parent directories receive raised platforms and wide streets.
4. **Build the skyline.** File roles select the building silhouette. Plotly merges geometry into
   one mesh per display language and adds a glowing edge mesh around each outline.
5. **Add interaction.** The scene gets floor-level hover beacons, district annotations, a search
   beacon, a legend, and a mesh-pick click handler.
6. **Write one file.** The Plotly scene, metadata payload, HUD, keyboard shortcuts, and inspector
   are embedded into a standalone HTML document.

For GitHub sources, `estimate` mode derives LOC from blob sizes. `exact` mode streams the
repository archive, counts physical non-empty lines, and embeds short source previews. The active
mode is shown in the HUD and summary.

## Privacy and Limits

- Local analysis sends no repository data anywhere.
- Generated HTML embeds file paths and up to 80 lines from each file. Treat a generated city like
  the source it visualizes, and do not publish sensitive output.
- For GitHub sources, only the repository archive and GitHub API responses are fetched.
- Default limits are 10,000 files, 2 MB per file, and a 100 MB GitHub archive. All are adjustable.
- LOC means non-empty physical lines. Comments and string literals are not excluded, so this is
  not SLOC.
- `estimate` mode cannot show source previews because GitHub's tree response does not include file
  contents. Use `--loc-mode exact` when previews matter.
- Private GitHub repositories are not guaranteed to work with the current public API flow.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
```

The generated HTML can be checked locally by opening the output file in a browser. The release
workflow in [`.github/workflows/release.yml`](.github/workflows/release.yml) builds PyInstaller
one-file executables for Windows, Linux, and macOS on every `v*` tag.

## License

RepoScape is open source under the [MIT License](LICENSE).

Copyright (c) 2026 ASCTeam-prog.
