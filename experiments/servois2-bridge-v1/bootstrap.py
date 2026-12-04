"""Project-local Ubuntu dependency extraction; no sudo or system installation."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256, sha512
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'tools/servois2-runtime-v1'
PKGS = ('ocaml-nox ocaml-dune ocaml-findlib libzarith-ocaml-dev menhir '
        'libctypes-ocaml-dev libbos-ocaml-dev libdune-ocaml-dev z3').split()
YAML_SHA = 'd0a9e0ae2184a69e6d7202bfe3707d10439d31a71241860234b19f020452ecc7'


def plan():
    DEST.mkdir(parents=True, exist_ok=True)
    out = subprocess.check_output(['apt-get', '-s', '--no-install-recommends',
                                   'install', *PKGS], text=True)
    (DEST / 'apt-simulation.txt').write_text(out)
    packages = re.findall(r'^Inst (\S+) \((\S+)', out, re.M)
    assert packages, 'Expected a fresh project-local dependency plan'
    out = subprocess.check_output(['apt-get', '--print-uris', 'download',
                                   *[p + '=' + v for p, v in packages]], text=True)
    (DEST / 'apt-download-uris.txt').write_text(out)
    rows = []
    for line in out.splitlines():
        match = re.fullmatch(r"'([^']+)' (\S+) (\d+) SHA512:([0-9a-f]+)", line)
        assert match, line
        url, name, size, digest = match.groups()
        rows.append(dict(url=url.replace('http:', 'https:', 1), name=name,
                         size=int(size), sha512=digest))
    assert len(rows) == len(packages)
    data = dict(packages=packages, downloads=rows, yaml_sha256=YAML_SHA)
    (DEST / 'dependencies.lock.json').write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps(dict(packages=len(rows), download_bytes=sum(r['size'] for r in rows))))


def fetch():
    deps = json.loads((DEST / 'dependencies.lock.json').read_text())
    downloads = DEST / 'downloads'
    downloads.mkdir(exist_ok=True)

    def one(row):
        path = downloads / row['name']
        if path.exists() and sha512(path.read_bytes()).hexdigest() == row['sha512']:
            return
        subprocess.run(['curl.exe', '-fLsS', '--retry', '1', '--connect-timeout', '10',
                        '--max-time', '180', row['url'], '-o', str(path)], check=True)
        data = path.read_bytes()
        assert len(data) == row['size'] and sha512(data).hexdigest() == row['sha512'], path
        print('verified', row['name'], flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one, deps['downloads']))
    path = downloads / 'yaml-3.1.0.tbz'
    if not path.exists() or sha256(path.read_bytes()).hexdigest() != YAML_SHA:
        subprocess.run(['curl.exe', '-fLsS', '--connect-timeout', '10', '--max-time', '60',
                        'https://opam.ocaml.org/cache/sha256/d0/' + YAML_SHA,
                        '-o', str(path)], check=True)
    assert sha256(path.read_bytes()).hexdigest() == YAML_SHA
    print('all dependencies verified', flush=True)


def build():
    deps = json.loads((DEST / 'dependencies.lock.json').read_text())
    sysroot = DEST / 'sysroot'
    sysroot.mkdir(exist_ok=False)
    for row in deps['downloads']:
        path = DEST / 'downloads' / row['name']
        assert sha512(path.read_bytes()).hexdigest() == row['sha512']
        subprocess.run(['dpkg-deb', '--extract', str(path), str(sysroot)], check=True)
    lib = sysroot / 'usr/lib/ocaml'
    prefix = DEST / 'local'
    prefix.mkdir()
    conf = DEST / 'findlib.conf'
    conf.write_text(f'path="{prefix}/lib:{lib}"\ndestdir="{prefix}/lib"\n')
    env = dict(os.environ, PATH=f'{sysroot}/usr/bin:' + os.environ['PATH'],
               OCAMLLIB=str(lib), OCAMLPATH=f'{prefix}/lib:{lib}',
               OCAMLFIND_CONF=str(conf), CAML_LD_LIBRARY_PATH=str(lib / 'stublibs'),
               LIBRARY_PATH=str(sysroot / 'usr/lib/x86_64-linux-gnu'),
               C_INCLUDE_PATH=f'{sysroot}/usr/include:{sysroot}/usr/include/x86_64-linux-gnu')
    (DEST / 'build-env.json').write_text(json.dumps({k: env[k] for k in (
        'PATH', 'OCAMLLIB', 'OCAMLPATH', 'OCAMLFIND_CONF', 'CAML_LD_LIBRARY_PATH',
        'LIBRARY_PATH', 'C_INCLUDE_PATH')}, indent=2))
    tree = DEST / 'build'
    tree.mkdir()
    archive = DEST / 'downloads/yaml-3.1.0.tbz'
    assert sha256(archive.read_bytes()).hexdigest() == YAML_SHA
    with tarfile.open(archive) as tar:
        for member in tar:
            if not member.isfile():
                continue
            target = (tree / member.name).resolve()
            assert target.is_relative_to(tree.resolve()), member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(member).read())
    yaml_dir, = [p for p in tree.iterdir() if p.is_dir()]
    subprocess.run(['dune', 'build', '-p', 'yaml', '-j', '2'], cwd=yaml_dir, env=env, check=True)
    subprocess.run(['dune', 'install', '--prefix', str(prefix), 'yaml'], cwd=yaml_dir, env=env, check=True)
    source = ROOT / 'references/algorithm-baselines/servois2-atva2023-v1'
    lock = json.loads((source / 'source.lock.json').read_text())
    for p, h in lock['files'].items():
        assert sha256((source / 'source' / p).read_bytes()).hexdigest() == h, p
    author = tree / 'servois2'
    shutil.copytree(source / 'source/servois2', author)
    path = author / 'src/provers.ml'
    before = path.read_bytes()
    after = before.replace(b'"/usr/local/bin/z3"', ('"' + str(sysroot / 'usr/bin/z3') + '"').encode())
    assert before != after
    path.write_bytes(after)
    patch = dict(path='src/provers.ml', before=sha256(before).hexdigest(),
                 after=sha256(after).hexdigest(), change='Only first Z3 executable path points to workspace sysroot')
    (DEST / 'compatibility-patch.json').write_text(json.dumps(patch, indent=2) + '\n')
    subprocess.run(['dune', 'build', '-j', '2'], cwd=author / 'src', env=env, check=True)
    print('BUILD_OK', flush=True)


if __name__ == '__main__':
    {'plan': plan, 'fetch': fetch, 'build': build}[sys.argv[1]]()
