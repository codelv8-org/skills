#!/usr/bin/env python3
"""Lossless indexed animation sidecar. No geometry, native playback or physics changes."""
import argparse
import hashlib
import json
import platform
import statistics
import time
import zipfile
from pathlib import Path

import numpy as np

KEYS = ('dense_m', 'guides_m', 'head_matrices', 'radius_m', 'fps')
DTYPES = dict(zip(KEYS, ('<f4', '<f4', '<f8', '<f4', '<i4')))
MAX_FRAME_BYTES = 64 * 1024**2
MAX_TOTAL_BYTES = 512 * 1024**2
MAX_FRAMES = 240
DEV2_SHA = 'dce5628438047ae7941db9cbd83d8cc6ab620cef46e8f898fd8b9dfb9c031429'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def shape_contract(shapes):
    require(set(shapes) == set(KEYS), 'unexpected array keys')
    d, g, h, r, fps = (shapes[k] for k in KEYS)
    require(all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for s in shapes.values() for n in s), 'invalid shape')
    require(len(d) == len(g) == 4 and d[3] == g[3] == 3 and 1 <= d[0] <= MAX_FRAMES, 'invalid position shape')
    require(g[0] == d[0] and 0 < g[1] <= d[1] and g[2] == d[2] and d[2] >= 2, 'guide shape mismatch')
    require(h == (d[0], 3, 4) and r == d[1:3] and fps == (), 'metadata shape mismatch')
    # Python integers avoid overflow in adversarial manifest dimensions.
    import math
    sizes = {k: math.prod(s) * np.dtype(DTYPES[k]).itemsize for k, s in shapes.items()}
    require(sum(sizes.values()) <= MAX_TOTAL_BYTES, 'cache too large')
    require(sum(sizes[k] // d[0] for k in KEYS[:3]) <= MAX_FRAME_BYTES, 'frame too large')
    return d[0], sizes


def load_source(path, expected_sha):
    require(digest(path) == expected_sha, 'source SHA-256 mismatch')
    # The source must be trusted and hash-pinned; reject oversized member expansion.
    with zipfile.ZipFile(path) as z:
        info = z.infolist()
        require(len(info) == len(KEYS) and {i.filename for i in info} == {k+'.npy' for k in KEYS}, 'unexpected NPZ members')
        require(sum(i.file_size for i in info) <= MAX_TOTAL_BYTES + 65536, 'NPZ expansion too large')
    with np.load(path, allow_pickle=False) as src:
        a = {k: src[k] for k in KEYS}
    shape_contract({k: x.shape for k, x in a.items()})
    for k, x in a.items():
        require(x.dtype.str == DTYPES[k] and np.isfinite(x).all(), 'invalid dtype or nonfinite data: '+k)
    require(np.all(a['radius_m'] > 0) and 0 < int(a['fps']) <= 240, 'invalid radius/fps')
    require(np.array_equal(a['dense_m'][:, :a['guides_m'].shape[1]], a['guides_m']), 'guide prefix mismatch')
    return a


def shuffle(x):
    raw = x.tobytes(order='C')
    return np.frombuffer(raw, np.uint8).reshape(-1, x.dtype.itemsize).T.copy().tobytes()


def unshuffle(raw, dtype, shape):
    dt = np.dtype(dtype)
    return np.frombuffer(raw, np.uint8).reshape(dt.itemsize, -1).T.copy().view(dt).reshape(shape)


def layout(shapes):
    n, _ = shape_contract(shapes)
    entries = []
    for i in range(n):
        for k in KEYS[:3]:
            entries.append((f'frames/{i:04d}/{k}.bin', k, i, shapes[k][1:]))
    for k in KEYS[3:]:
        entries.append((f'static/{k}.bin', k, None, shapes[k]))
    return entries


def write_index(source, target, expected_sha):
    a = load_source(source, expected_sha)
    shapes = {k: x.shape for k, x in a.items()}
    target = Path(target)
    # Exclusive creation. Never overwrite a baseline or existing candidate.
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        manifest = {'schema': 1, 'codec': 'byte-shuffle+deflate', 'source_sha256': expected_sha,
                    'shapes': shapes, 'dtypes': DTYPES, 'entries': {}}
        for name, key, i, shape in layout(shapes):
            x = a[key] if i is None else a[key][i]
            raw = shuffle(x)
            manifest['entries'][name] = {'bytes': len(raw), 'sha256': sha(raw)}
            z.writestr(zipfile.ZipInfo(name), raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        z.writestr(zipfile.ZipInfo('manifest.json'), json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())
    require(digest(source) == expected_sha, 'source mutated')


class IndexedCache:
    def __init__(self, path, expected_sha):
        self.z = zipfile.ZipFile(path)
        try:
            names = self.z.namelist()
            require(len(names) == len(set(names)) and 'manifest.json' in names, 'duplicate or missing ZIP entries')
            require(self.z.getinfo('manifest.json').file_size <= 512 * 1024, 'manifest too large')
            m = json.loads(self.z.read('manifest.json'))
            require(m['schema'] == 1 and m['codec'] == 'byte-shuffle+deflate' and m['source_sha256'] == expected_sha and m['dtypes'] == DTYPES, 'manifest contract mismatch')
            self.shapes = {k: tuple(s) for k, s in m['shapes'].items()}
            self.frames, self.sizes = shape_contract(self.shapes)
            self.entries = m['entries']
            spec = layout(self.shapes)
            require(set(names) == {'manifest.json'} | {x[0] for x in spec} and set(self.entries) == set(names)-{'manifest.json'}, 'unexpected entry layout')
            for name, key, i, _ in spec:
                size = self.sizes[key] if i is None else self.sizes[key] // self.frames
                require(self.z.getinfo(name).file_size == self.entries[name]['bytes'] == size, 'entry size mismatch')
                require(self.z.getinfo(name).compress_type == zipfile.ZIP_DEFLATED, 'unexpected codec')
        except BaseException:
            self.z.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.z.close()

    def _read(self, name, key, shape):
        raw = self.z.read(name)
        require(sha(raw) == self.entries[name]['sha256'], 'entry SHA-256 mismatch')
        return unshuffle(raw, DTYPES[key], shape)

    def frame(self, i):
        require(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < self.frames, 'frame out of range')
        return {k: self._read(f'frames/{i:04d}/{k}.bin', k, self.shapes[k][1:]) for k in KEYS[:3]}

    def static(self):
        return {k: self._read(f'static/{k}.bin', k, self.shapes[k]) for k in KEYS[3:]}


def exact(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def audit(source, target, expected_sha):
    a = load_source(source, expected_sha)
    with IndexedCache(target, expected_sha) as c:
        require(all(exact(a[k], x) for k, x in c.static().items()), 'static readback mismatch')
        rows = []
        for i in range(c.frames):
            f = c.frame(i)
            require(all(exact(a[k][i], v) for k, v in f.items()), 'frame readback mismatch')
            rows.append({'frame': i, 'sha256': {k: sha(v.tobytes()) for k, v in f.items()}})
    require(len(rows) == a['dense_m'].shape[0], 'frame count mismatch')
    return a, rows


def sample(fn, count=3):
    times = []
    for _ in range(count):
        t = time.perf_counter(); fn(); times.append(time.perf_counter()-t)
    return {'median_s': statistics.median(times), 'samples_s': times}


def preview(a, candidate, expected_sha, output):
    """Actual orthographic centerline raster; not strand shading or beauty render."""
    from PIL import Image, ImageDraw
    size = 420
    ids = (0, len(a['dense_m'])//2, len(a['dense_m'])-1)
    ids = tuple(dict.fromkeys(ids))
    sheet = Image.new('RGB', (size*len(ids), size*2+48), (22, 29, 41))
    d = ImageDraw.Draw(sheet)
    d.text((8, 7), 'NPZ baseline | exact decoded sidecar (same geometry, camera, poses)', fill='white')
    hashes = []
    yaw = np.radians(145); pitch = np.radians(18)
    view = np.array([np.sin(yaw)*np.cos(pitch), -np.cos(yaw)*np.cos(pitch), np.sin(pitch)])
    right = np.cross([0, 0, 1.], view); right /= np.linalg.norm(right); up = np.cross(view, right)
    def render(points, pose):
        p = points @ pose[:, :3].T + pose[:, 3]; center = np.array([0., .025, .04])
        xy = (p-center) @ np.stack([right, -up], axis=1) * (size/.48) + size/2
        im = Image.new('RGB', (size, size), (17, 22, 32)); draw = ImageDraw.Draw(im)
        for row in np.rint(xy).astype(int):
            draw.line([tuple(x) for x in row], fill=(143, 166, 191), width=1)
        return im
    with IndexedCache(candidate, expected_sha) as c:
        for j, i in enumerate(ids):
            f = c.frame(i)
            base = render(a['dense_m'][i], a['head_matrices'][i]); new = render(f['dense_m'], f['head_matrices'])
            require(base.tobytes() == new.tobytes(), 'centerline pixels changed')
            hashes.append({'frame': i, 'baseline_pixels_sha256': sha(base.tobytes()), 'indexed_pixels_sha256': sha(new.tobytes())})
            sheet.paste(base, (j*size, 24)); sheet.paste(new, (j*size, size+24))
            d.text((j*size+8, size*2+30), f'Frame {i+1} | identical raster', fill='white')
    sheet.save(output)
    return hashes


def benchmark(source, output, expected_sha, render=True):
    source = Path(source); output = Path(output); output.mkdir(parents=True, exist_ok=False)
    target = output/'indexed-cache.zip'
    t = time.perf_counter(); write_index(source, target, expected_sha); encode_s = time.perf_counter()-t
    a, rows = audit(source, target, expected_sha)
    n = len(rows); requests = [int(i) for i in np.random.default_rng(905).integers(0, n, size=12)]
    # Same logical frame payload and same static attributes. NPZ arrays load as whole members.
    def open_npz():
        with np.load(source, allow_pickle=False) as z:
            return {k: z[k] for k in KEYS[:3]}
    def random_npz():
        for i in requests:
            full = open_npz(); _ = tuple(full[k][i] for k in KEYS[:3]); del full, _
    def random_index():
        with IndexedCache(target, expected_sha) as c:
            for i in requests: _ = c.frame(i)
    def sequential_npz():
        full = open_npz()
        for i in range(n): _ = tuple(full[k][i] for k in KEYS[:3])
    def sequential_index():
        with IndexedCache(target, expected_sha) as c:
            for i in range(n): _ = c.frame(i)
    # Keep preloaded NPZ baseline as a separate useful comparison, not hidden.
    def eager_random():
        for i in requests: _ = tuple(a[k][i] for k in KEYS[:3])
    times = {k: sample(fn) for k, fn in [('npz_reload_random', random_npz), ('indexed_random', random_index), ('npz_eager_random', eager_random), ('npz_load_once_sequential', sequential_npz), ('indexed_sequential', sequential_index)]}
    full_bytes = sum(a[k].nbytes for k in KEYS[:3]); frame_bytes = full_bytes//n
    ratio = target.stat().st_size/source.stat().st_size
    random_ratio = times['indexed_random']['median_s']/times['npz_reload_random']['median_s']
    sequential_ratio = times['indexed_sequential']['median_s']/times['npz_load_once_sequential']['median_s']
    # Sequential latency is a tradeoff, not a selection gate for a random-access specialization.
    gates = {'all_array_bits_exact': True, 'storage_ratio_le_1_05': ratio <= 1.05,
             'random_reload_ratio_le_half': random_ratio <= .5, 'frame_payload_le_one_tenth': frame_bytes <= full_bytes/10}
    images = preview(a, target, expected_sha, output/'comparison.png') if render else []
    report = {'schema': 1, 'scope': 'CPU local file random-access specialization; warm OS cache; no GPU or RSS claim',
              'decision': 'ACCEPT_SCOPED_RANDOM_ACCESS' if all(gates.values()) else 'ROLLBACK',
              'source_sha256': expected_sha, 'candidate_sha256': digest(target), 'source_bytes': source.stat().st_size, 'candidate_bytes': target.stat().st_size,
              'storage_ratio': ratio, 'random_ratio': random_ratio, 'sequential_ratio': sequential_ratio,
              'logical_full_dynamic_array_bytes': full_bytes, 'logical_single_frame_bytes': frame_bytes,
              'encode_s': encode_s, 'timings': times, 'requests': requests, 'gates': gates,
              'frames': n, 'curves': a['dense_m'].shape[1], 'points_per_curve': a['dense_m'].shape[2],
              'frame_audit': rows, 'render_audit': images, 'environment': {'python': platform.python_version(), 'numpy': np.__version__, 'platform': platform.platform()},
              'unchanged_baseline': digest(source)==expected_sha, 'visual_gate': 'REVIEW_REQUIRED', 'contact_gate': 'UNCHANGED_FAIL_SCOPED_SAMPLE',
              'native_playback': 'NOT_TESTED_INDEXED_READER', 'hardware': 'NOT_TESTED', 'independent_agent': 'NOT_TESTED'}
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path); parser.add_argument('output', type=Path)
    parser.add_argument('--expected-sha', required=True)
    args = parser.parse_args()
    print(json.dumps({k:v for k,v in benchmark(args.source,args.output,args.expected_sha).items() if k not in ('frame_audit','render_audit','timings')},indent=2))
