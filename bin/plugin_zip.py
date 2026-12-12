"""Inspect a WordPress archive without extracting or executing its contents."""
import hashlib
import re
import stat
from zipfile import ZipFile


def inspect(path, entry):
    if path.stat().st_size > 95 * 1024**2:
        raise ValueError('Archive exceeds 95 MiB')
    slug = entry['slug']
    files = {}
    seen = set()
    header = ''
    with ZipFile(path) as archive:
        items = archive.infolist()
        if len(items) > 10000 or sum(item.file_size for item in items) > 256 * 1024**2:
            raise ValueError('Too many files or too much expanded data')
        for item in items:
            name = item.filename
            parts = name.removesuffix('/').split('/')
            if (name != item.orig_filename or parts[0] != slug or
                    any(part in ('', '.', '..') for part in parts) or
                    re.search(r'[\\:\x00-\x1f]', name) or name.casefold() in seen or
                    stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError('Unexpected archive path or file type')
            seen.add(name.casefold())
            if item.is_dir():
                continue
            with archive.open(item) as stream:
                if name == slug + '/' + entry['entry']:
                    header = stream.read(8192).decode('utf-8', 'replace')
                    stream.seek(0)
                files[name] = hashlib.file_digest(stream, 'sha256').hexdigest()

    def field(key):
        matches = re.findall(r'^[ \t/*#@]*' + key + r':[ \t]*(.+?)\s*$', header, re.I | re.M)
        if len(matches) != 1:
            raise ValueError('Missing or ambiguous ' + key)
        return matches[0].strip()

    if field('Plugin Name') != entry['plugin_name']:
        raise ValueError('Wrong plugin identity')
    version = field('Version')
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}', version):
        raise ValueError('Expected a numeric version')
    return version, files


def compare(old, new):
    return (len(new.keys() - old.keys()), len(old.keys() - new.keys()),
            sum(old[k] != new[k] for k in old.keys() & new.keys()))
