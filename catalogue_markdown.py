"""Render a package README using links from its pinned source revision."""
from html import unescape
import re
from urllib.parse import quote, urljoin

import mistune
from mistune.util import striptags


class ReadmeRenderer(mistune.HTMLRenderer):
    def __init__(self, repo, revision, filename):
        super().__init__(escape=True)
        self.blob = f'https://github.com/{repo}/blob/{revision}'
        self.raw = f'https://raw.githubusercontent.com/{repo}/{revision}'
        self.document = '/' + quote(filename)
        self.anchors = set()

    def source_link(self, url, base):
        if url.startswith('//') or re.match(r'^[a-zA-Z][a-zA-Z0-9+.\-]*:', url):
            return url
        # A leading slash in a GitHub README refers to the repository root.
        return base + urljoin(self.document, url)

    def link(self, text, url, title=None):
        target = '#readme-' + url[1:] if url.startswith('#') else self.source_link(url, self.blob)
        return super().link(text, target, title)

    def image(self, text, url, title=None):
        return super().image(text, self.source_link(url, self.raw), title)

    def heading(self, text, level, **attrs):
        slug = re.sub(r'[^\w -]', '', unescape(striptags(text)).lower()).replace(' ', '-')
        anchor = slug
        suffix = 0
        while anchor in self.anchors:
            suffix += 1
            anchor = f'{slug}-{suffix}'
        self.anchors.add(anchor)
        return super().heading(text, min(level + 2, 6), id='readme-' + anchor)


def render_readme(data, repo, revision, filename):
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        # Legacy XE packages also shipped Korean READMEs in EUC-KR / CP949.
        text = data.decode('cp949', errors='replace')
    renderer = ReadmeRenderer(repo, revision, filename)
    markdown = mistune.create_markdown(renderer=renderer, plugins=['table', 'strikethrough', 'task_lists', 'url'])
    return markdown(text).strip()
