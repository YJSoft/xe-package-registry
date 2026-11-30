#!/usr/bin/env python3
"""Validate reviewed GitHub source archives and build the XE package registry v1."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LIMIT = 32 * 1024 * 1024
CATALOG_SCHEMA = 6
REPOSITORY = re.compile(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-]+')
ENTRYPOINTS = {'module': '{id}.class.php', 'widget': '{id}.class.php', 'addon': '{id}.addon.php', 'layout': 'layout.html', 'mobile_layout': 'layout.html'}
RESERVED = {
    'module': 'addon admin adminlogging autoinstall board comment communication counter document editor file importer install integration_search krzip layout member menu message module packageinstaller page point poll rss seo session spamfilter tag trash widget',
    'addon': 'adminlogging autolink captcha captcha_member counter member_communication member_extra_info oembed point_level_icon resize_image',
    'widget': 'content counter_status language_select login_info mcontent',
    'layout': 'default user_layout xedition',
    'mobile_layout': 'default simplegray colorcode',
}


# Only nested component locations reviewed for this installer are accepted.
SKIN_PARENTS = {
    'module_skin': {'modules/board/skins', 'modules/member/skins', 'modules/communication/skins', 'modules/upgletyle/skins'},
    'mobile_module_skin': {'modules/board/m.skins', 'modules/member/m.skins', 'modules/communication/m.skins', 'modules/upgletyle/m.skins'},
    'editor_style': {'modules/editor/styles'},
    'editor_skin': {'modules/editor/skins'},
    'widget_skin': {'widgets/content/skins', 'widgets/login_info/skins', 'widgets/language_select/skins'},
}
BUILTIN_SKINS = {'default', 'ckeditor_light', 'ckeditor_recommend', 'dreditor', 'xestyle', 'xestyleblack'}
# Skins that ship inside a core module or an installed package; another package may not replace them.
BUNDLED_SKINS = {
    'modules/board/skins/xedition', 'modules/board/m.skins/simplegray',
    'modules/editor/skins/ckeditor', 'modules/editor/skins/xpresseditor',
    'modules/upgletyle/skins/darknoise', 'modules/upgletyle/skins/happyletter', 'modules/upgletyle/skins/simpleblack',
    'modules/upgletyle/skins/simpleline', 'modules/upgletyle/skins/zen',
    'modules/upgletyle/m.skins/default', 'modules/upgletyle/m.skins/simplegrey',
}
DIRECTORIES = {'module': 'modules', 'addon': 'addons', 'layout': 'layouts', 'mobile_layout': 'm.layouts', 'widget': 'widgets'}


def install_path(package):
    kind, name = package['type'], package['id']
    if kind in SKIN_PARENTS:
        path = package.get('source_path', '')
        if kind == 'editor_skin' and 'source_path' not in package:
            path = 'modules/editor/skins/' + name[len('editor_skin_'):]
        parent, _, folder = path.rpartition('/')
        require(parent in SKIN_PARENTS[kind] and re.fullmatch(r'[a-z][a-z0-9_]{0,63}', folder)
                and folder not in BUILTIN_SKINS and path.lower() not in BUNDLED_SKINS, 'invalid skin destination')
        category = {'editor_style': 'style', 'mobile_module_skin': 'mskin'}.get(kind, 'skin')
        require(name == '_'.join([parent.split('/')[1], category, folder]), 'skin identity mismatch')
        return parent + '/' + folder
    if kind == 'mobile_layout':
        match = re.fullmatch(r'mobile_layout_([a-z][a-z0-9_]*)', name)
        require(match and 'source_path' in package, 'invalid mobile layout identity')
        name = match[1]
    require(kind in DIRECTORIES and name not in RESERVED[kind].split(), 'reserved installation path')
    folder = 'cafeXE' if kind == 'layout' and name == 'cafexe' else name
    target = DIRECTORIES[kind] + '/' + folder
    require(package.get('source_path', target) == target, 'component source path mismatch')
    return target


def first_catalog(package, path):
    minimum = package.get('min_catalog', 1)
    require(type(minimum) is int and 1 <= minimum <= CATALOG_SCHEMA, 'invalid minimum catalogue version')
    kind = package['type']
    if path.startswith(('modules/upgletyle/skins/', 'modules/upgletyle/m.skins/')):
        return max(minimum, 6)
    if path == 'layouts/cafeXE' or path.startswith(('widgets/login_info/skins/', 'widgets/language_select/skins/')):
        return max(minimum, 5)
    if kind == 'editor_skin':
        return max(minimum, 4)
    if kind in ('mobile_layout', 'mobile_module_skin') or path.startswith('modules/board/skins/'):
        return max(minimum, 3)
    if 'source_path' in package or package.get('requires'):
        return max(minimum, 2)
    return minimum


def serialized(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_release(package, release, archive):
    require(len(archive) == release['size'] and digest(archive) == release['sha256'], 'ZIP digest or size mismatch')
    prefix = package.get('source_path', package['repo'].split('/')[1] + '-' + release['revision']) + '/'
    entries = {}
    readme = None
    seen = set()
    size = 0
    with ZipFile(io.BytesIO(archive)) as z:
        require(len(z.infolist()) <= 8192, 'too many entries')
        for item in z.infolist():
            require(item.filename.startswith(prefix), 'unexpected ZIP root')
            path = item.filename[len(prefix):]
            if not path:
                continue
            parts = path.rstrip('/').split('/')
            require(all(re.fullmatch(r'[-a-zA-Z0-9_.@+ ]+', x) and x not in ('.', '..') for x in parts), 'unsafe ZIP path')
            key = path.rstrip('/').lower()
            require(key not in seen, 'duplicate ZIP path')
            seen.add(key)
            size += item.file_size
            kind = stat.S_IFMT(item.external_attr >> 16)
            require(size <= LIMIT and item.file_size <= 8 * 1024 * 1024 and kind in (0, stat.S_IFDIR, stat.S_IFREG), 'invalid ZIP entry')
            if item.is_dir():
                entries[path] = '-'
            else:
                data = z.read(item)
                entries[path] = digest(data)
                if path.casefold() == 'readme.md':
                    readme = (path, data)
        skin = package['type'] in SKIN_PARENTS
        descriptor = 'skin.xml' if skin else 'conf/info.xml'
        if package['type'] == 'editor_skin':
            require('editor.html' in entries, 'missing editor template')
        if not skin:
            require(ENTRYPOINTS[package['type']].format(id=package['id']) in entries, 'missing package entry point')
        info = ET.fromstring(z.read(prefix + descriptor))
        expected_tag = 'skin' if skin else package['type']
        if expected_tag == 'mobile_layout':
            expected_tag = 'layout'
        require(info.tag == expected_tag, 'package type mismatch')
        require(info.findtext('version') == release['version'], 'module version mismatch')
    tree = b''.join((name + '\0' + entries[name] + '\n').encode() for name in sorted(entries))
    require(digest(tree) == release['tree'], 'installed tree digest mismatch')
    return readme


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)


def check_history(old, packages):
    current = {p['id']: p for p in packages}
    for before in old:
        after = current.get(before['id'])
        require(after and before.get('type', 'module') == after['type']
                and before.get('source_path') == after.get('source_path')
                and (before['repo'] == after['repo'] or before.get('source_path')),
                'registered package identity changed')
        versions = {r['version']: r for r in after['releases']}
        for r in before['releases']:
            new = versions.get(r['version'])
            require(new and all(new[k] == r[k] for k in ('revision','size','sha256','tree')), 'published artifact changed or disappeared')
            require(r.get('source_repo', before['repo']) == new.get('source_repo', after['repo']),
                    'published release source changed')


def validate_dependencies(packages):
    by_id = {p['id']: p for p in packages}
    done = set()

    def visit(name, visiting):
        require(name in by_id and name not in visiting, 'missing or cyclic package dependency: ' + name)
        if name in done:
            return
        required = by_id[name].get('requires', [])
        require(isinstance(required, list) and all(isinstance(i, str) for i in required)
                and len(required) == len(set(required)), 'invalid dependency list')
        for dependency in required:
            visit(dependency, visiting | {name})
        done.add(name)

    for name in by_id:
        visit(name, set())
    return by_id


def build(output, key, baseline):
    from catalogue import SITE, package_route, render, render_package

    packages = json.loads((HERE / 'packages.json').read_text())
    if baseline:
        check_history(json.loads(baseline.read_text()), packages)
    by_id = validate_dependencies(packages)
    catalogs = {v: {} for v in range(1, CATALOG_SCHEMA + 1)}
    for p in packages:
        name = p['id']
        target = install_path(p)
        require(re.fullmatch(r'[a-z][a-z0-9_]{0,63}', name) and name not in catalogs[CATALOG_SCHEMA], 'invalid or duplicate module id')
        require(REPOSITORY.fullmatch(p['repo']), 'invalid repository')
        versions = set()
        readme = None
        for r in p['releases']:
            if 'source_repo' in r:
                require(p.get('source_path') and REPOSITORY.fullmatch(r['source_repo']), 'invalid component release repository')
            require(re.fullmatch(r'[0-9a-f]{40}', r['revision']) and 0 < r['size'] <= LIMIT, 'invalid revision or size')
            require(r['version'] not in versions and isinstance(r['withdrawn'], bool), 'duplicate or invalid release')
            versions.add(r['version'])
            require(re.fullmatch(r'[0-9a-f]{64}', r['sha256']), 'invalid archive hash')
            path = HERE / 'archives' / (r['sha256'] + '.zip')
            require(path.is_file() and path.stat().st_size == r['size'], 'approved ZIP missing')
            archive = path.read_bytes()
            release_readme = verify_release(p, r, archive)
            if not r['withdrawn']:
                readme = release_readme
            atomic_write(output / 'v1/files' / (r['sha256'] + '.zip'), archive)
        require(versions, 'empty release list')
        detail = serialized(p)
        detail_hash = digest(detail)
        location = 'v1/details/' + detail_hash + '.json'
        atomic_write(output / location, detail)
        for v in range(first_catalog(p, target), CATALOG_SCHEMA + 1):
            catalogs[v][name] = detail_hash
        if 'thumbnail' in p:
            filename = p['thumbnail']
            require(re.fullmatch(r'[a-z][a-z0-9_-]{0,63}\.png', filename), 'invalid thumbnail filename')
            image = (HERE / 'thumbnails' / filename).read_bytes()
            require(image.startswith(b'\x89PNG\r\n\x1a\n') and len(image) <= 512 * 1024, 'invalid PNG thumbnail')
            atomic_write(output / 'v1/thumbnails' / filename, image)
        atomic_write(output / package_route(p) / 'index.html', render_package(p, by_id, CATALOG_SCHEMA, target, readme))
    # Older clients reject an entire index if any package uses an unknown destination.
    for catalog in catalogs.values():
        while True:
            missing = [name for name in catalog if any(dep not in catalog for dep in by_id[name].get('requires', []))]
            if not missing:
                break
            for name in missing:
                del catalog[name]
    for filename in ('catalog.css', 'logo-light.png', 'logo-dark.png', 'favicon-light.png', 'favicon-dark.png'):
        atomic_write(output / 'assets' / filename, (SITE / filename).read_bytes())
    atomic_write(output / 'index.html', render(packages, by_id, CATALOG_SCHEMA))
    if key:
        now = int(time.time())
        public = subprocess.check_output(['openssl','pkey','-in',key,'-pubout'])
        require(public == (HERE / 'registry.pem').read_bytes(), 'signing key mismatch')
        for schema, catalog in catalogs.items():
            filename = 'index.json' if schema == 1 else f'index-v{schema}.json'
            payload = serialized(dict(schema=schema, generation=now, issued=now, expires=now + 21 * 86400, packages=catalog))
            sig = subprocess.run(['openssl','dgst','-sha256','-sign',key], input=payload, capture_output=True, check=True).stdout
            atomic_write(output / 'v1' / filename, serialized(dict(payload=base64.b64encode(payload).decode(), signature=base64.b64encode(sig).decode())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--baseline', type=Path, help='previously published packages.json')
    parser.add_argument('--key', help='PEM private key, for a trusted production build')
    args = parser.parse_args()
    build(args.output, args.key, args.baseline)
