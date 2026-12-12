"""Add an original fixture to a throwaway checkout only."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
import sys

version = sys.argv[1]
path = Path('private/composer-packages/demo-pro-' + version + '.zip')
path.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(path, 'w') as archive:
    archive.writestr('demo-pro/demo-pro.php', Path('tests/fixtures/demo-pro.php').read_text().replace('1.0.0', version))
if version == '1.0.0':
    config = json.loads(Path('composer.json').read_text())
    name = 'example/demo-pro'
    config['repositories'].insert(0, {'type': 'package', 'package': {
        'name': name, 'version': version, 'type': 'wordpress-plugin', 'time': '2020-01-01T00:00:00Z',
        'dist': {'type': 'zip', 'url': './' + str(path)}}})
    config['require'][name] = version
    Path('composer.json').write_text(json.dumps(config, indent=2) + '\n')
    Path('private/plugins.json').write_text(json.dumps({name: {
        'slug': 'demo-pro', 'entry': 'demo-pro.php', 'vendor': 'https://example.org',
        'plugin_name': 'Demo Pro', 'advisory_slug': None,
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}}, indent=2) + '\n')
