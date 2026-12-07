"""MkDocs hook: publish repository-root Markdown files alongside Docs/.

The content lives in two places so the repo still reads well on GitHub:
  * Docs/          -> the MkDocs docs_dir
  * repo root      -> README.md (site home page) plus CHANGELOG, LICENSE, etc.

This hook adds the root files to the build without copying them, and rewrites
the README's `Docs/...` links so they resolve inside the site.
"""

from pathlib import Path
import re
import unicodedata

import markdown.extensions.toc as md_toc
from mkdocs.structure.files import File

REPO_ROOT = Path(__file__).resolve().parent.parent

# root file -> path it is served at in the site
ROOT_PAGES = {
    "README.md": "index.md",
    "CHANGELOG.md": "CHANGELOG.md",
    "CONTRIBUTING.md": "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md": "CODE_OF_CONDUCT.md",
    "SECURITY.md": "SECURITY.md",
    "MAINTAINERS.md": "MAINTAINERS.md",
    "ACKNOWLEDGEMENTS.md": "ACKNOWLEDGEMENTS.md",
    "NOTICE.md": "NOTICE.md",
    "LICENSE.md": "LICENSE.md",
    "OGL_LICENSE.md": "OGL_LICENSE.md",
}

_DOCS_LINK = re.compile(r"\]\((?:\./)?Docs/")


def github_slugify(value, separator="-"):
    """Heading anchors exactly as GitHub renders them.

    Lower-case, drop everything except letters, numbers, spaces, '-' and '_',
    then turn each space into '-' (no collapsing), so links written against
    GitHub such as `#step-2a-environment-config-json--configenv-clusterjson`
    resolve on the site too.
    """
    value = value.strip().lower()
    value = "".join(
        c for c in value if c in " -_" or unicodedata.category(c)[0] in "LNM"
    )
    return value.replace(" ", separator)


def _github_unique(id, ids, counters=None):
    """Number repeated headings `name-1`, `name-2` like GitHub (not `name_1`)."""
    base, n = id, 0
    while id in ids or not id:
        n += 1
        id = f"{base}-{n}"
    ids.add(id)
    return id


def on_config(config):
    toc = config.mdx_configs.setdefault("toc", {})
    toc["slugify"] = github_slugify
    md_toc.unique = _github_unique
    return config


def on_files(files, config):
    for src, dest in ROOT_PAGES.items():
        path = REPO_ROOT / src
        if not path.is_file() or files.get_file_from_path(dest):
            continue
        files.append(File.generated(config, dest, abs_src_path=str(path)))
    return files


def on_page_markdown(markdown, page, config, files):
    if page.file.src_uri in ROOT_PAGES.values():
        # Root files link into the docs as `Docs/...`; in the site that
        # folder *is* the root, so drop the prefix.
        markdown = _DOCS_LINK.sub("](", markdown)
        markdown = _DIR_LINK.sub(lambda m: _dir_to_page(m, config), markdown)
    return markdown


# `](some/folder/)` -- GitHub shows a file listing; the site has none.
_DIR_LINK = re.compile(r"\]\(([^)\s#:]+/)\)")


def _dir_to_page(match, config):
    """Point a folder link at the folder's README/index or its first page."""
    folder = Path(config.docs_dir) / match.group(1)
    if not folder.is_dir():
        return match.group(0)
    pages = sorted(folder.glob("*.md"))
    for name in ("index.md", "README.md"):
        if (folder / name).is_file():
            pages = [folder / name]
    if not pages:
        return match.group(0)
    return f"]({match.group(1)}{pages[0].name})"
