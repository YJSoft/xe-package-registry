"""Render the public, script-free package catalogue from reviewed metadata."""
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote

from catalogue_markdown import render_readme

SITE = Path(__file__).resolve().parent / 'site'
GROUPS = (
    ('modules', '모듈', {'module': '모듈'}),
    ('layouts', '레이아웃', {'layout': '레이아웃', 'mobile_layout': '모바일 레이아웃'}),
    ('skins', '스킨과 스타일', {
        'module_skin': '모듈 스킨', 'mobile_module_skin': '모바일 모듈 스킨', 'widget_skin': '위젯 스킨',
        'editor_style': '에디터 스타일', 'editor_skin': '에디터 스킨',
    }),
    ('widgets', '위젯', {'widget': '위젯'}),
    ('addons', '애드온', {'addon': '애드온'}),
)


def template(filename):
    return Template((SITE / filename).read_text(encoding='utf-8'))


def package_route(package):
    return 'packages/' + quote(package['id'], safe='') + '/'


def available_releases(package):
    return [r for r in reversed(package['releases']) if not r['withdrawn']]


def thumbnail(package, root):
    if not package.get('thumbnail'):
        return ''
    return (f'<img class="thumb" src="{root}v1/thumbnails/{escape(package["thumbnail"])}" '
            'width="96" height="72" alt="">')


def download_link(package, release, root):
    name, title, version = (escape(x) for x in (package['id'], package['title'], release['version']))
    return (f'<a class="download" href="{root}v1/files/{release["sha256"]}.zip" download="{name}-{version}.zip" '
            f'aria-label="{title} {version} ZIP 다운로드"><span>{version}</span> ZIP 다운로드</a>')


def dependency_list(package, by_id, root):
    items = []
    for name in package.get('requires', []):
        dep = by_id[name]
        items.append(f'<li><a href="{root}{package_route(dep)}">{escape(dep["title"])}</a></li>')
    return '<ul>' + ''.join(items) + '</ul>' if items else ''


def package_row(package, by_id):
    name, title = escape(package['id']), escape(package['title'])
    downloads = [download_link(package, r, '') for r in available_releases(package)]
    download_links = downloads[0] if downloads else '현재 내려받을 수 있는 버전이 없습니다.'
    if len(downloads) > 1:
        download_links += (f'<details class="history"><summary>이전 버전 {len(downloads) - 1}개</summary>'
                           + ''.join(downloads[1:]) + '</details>')
    dependencies = dependency_list(package, by_id, '')
    required = f'<div class="requirements"><strong>함께 설치할 자료</strong>{dependencies}</div>' if dependencies else ''
    description = f'<p>{escape(package["description"])}</p>' if package.get('description') else ''
    href = package_route(package)
    thumb = thumbnail(package, '')
    if thumb:
        thumb = f'<a class="thumb-link" href="{href}" aria-hidden="true" tabindex="-1">{thumb}</a>'
    return f'''<li class="entry" id="{name}">
      <div class="package">{thumb}<div class="details"><h3><a href="{href}">{title}</a></h3>
      {description}<div class="meta"><span>{escape(package['author'])}</span><span>{escape(package['license'])}</span></div>{required}</div></div>
      <div class="downloads">{download_links}</div>
    </li>'''


def page(title, description, content, schema, route=''):
    root = '../' * route.count('/')
    return template('page.html').substitute(title=escape(title), description=escape(description), content=content,
        route=route, root=root, home=root or './', current='location' if route else 'page', schema=schema).encode()


def render(packages, by_id, schema):
    links, sections = [], []
    for anchor, title, types in GROUPS:
        members = [p for p in packages if p['type'] in types]
        if not members:
            continue
        links.append(f'<a href="#group-{anchor}"><span>{title}</span><span>{len(members)}개</span></a>')
        rows = ''.join(package_row(p, by_id) for p in members)
        sections.append(f'<section class="group" aria-labelledby="group-{anchor}">'
                        f'<h2 id="group-{anchor}">{title}</h2><ul class="entries">{rows}</ul></section>')
    content = template('index.html').substitute(total=len(packages), category_links='\n'.join(links),
        sections='\n'.join(sections) or '<p>등록된 자료가 없습니다.</p>')
    return page('엑스나루 공식 자료실', '엑스나루 쉬운설치용 모듈, 레이아웃, 스킨, 위젯과 애드온의 버전과 의존성을 확인하고 ZIP 파일을 내려받으세요.', content, schema)


def release_history(package, releases):
    rows = []
    for index, release in enumerate(releases):
        version = escape(release['version'])
        notes = f'<p>{escape(release["notes"])}</p>' if release.get('notes') else ''
        more = ''
        if index:
            more = (f'<p class="release-env">XE / 엑스나루 {escape(release["core"])} 이상'
                    f' · PHP {escape(release["php"])} 이상</p>' + download_link(package, release, '../../'))
        rows.append(f'<li><h3>{version}</h3>{notes}{more}</li>')
    if not rows:
        return ''
    return '<section><h2>배포 이력</h2><ol class="release-list">' + ''.join(rows) + '</ol></section>'


def render_package(package, by_id, schema, install_path, readme):
    group, group_title, types = next(group for group in GROUPS if package['type'] in group[2])
    description = package.get('description', '')
    releases = available_releases(package)
    facts = [('자료 유형', escape(types[package['type']]))]
    source = 'https://github.com/' + package['repo']
    download = '<p>현재 내려받을 수 있는 버전이 없습니다.</p>'
    document = ''
    if releases:
        current = releases[0]
        facts.extend([('배포 버전', escape(current['version'])), ('최소 XE / 엑스나루 버전', escape(current['core'])),
                      ('최소 PHP 버전', escape(current['php']))])
        download = download_link(package, current, '../../')
        repo = current.get('source_repo', package['repo'])
        revision = current['revision']
        folder = package.get('source_path', '')
        directory = '/' + quote(folder) if folder else ''
        source = f'https://github.com/{repo}/tree/{revision}{directory}'
        if readme:
            filename, data = readme
            source_file = f'{folder}/{filename}' if folder else filename
            markdown = render_readme(data, repo, revision, source_file)
            if markdown:
                original = f'https://github.com/{repo}/blob/{revision}/{quote(source_file)}'
                document = (f'<section><div class="doc-heading"><h2>README</h2><a href="{original}">원문 보기</a></div>'
                            f'<article class="markdown" aria-label="README">{markdown}</article></section>')
    facts.extend([('설치 경로', f'<code>{escape(install_path)}/</code><small>CMS 설치 폴더 기준</small>'), ('제작자', escape(package['author'])),
                  ('라이선스', escape(package['license']))])
    dependencies = dependency_list(package, by_id, '../../')
    if dependencies:
        dependencies = f'<section class="package-deps"><h2>함께 설치할 자료</h2>{dependencies}</section>'
    content = template('package.html').substitute(group=group, group_title=group_title, title=escape(package['title']),
        thumbnail=thumbnail(package, '../../'), summary=f'<p>{escape(description)}</p>' if description else '',
        download=download, source=escape(source), facts=''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in facts),
        dependencies=dependencies, readme=document, history=release_history(package, releases))
    return page(f'{package["title"]} · 엑스나루 공식 자료실', description, content, schema, package_route(package))
