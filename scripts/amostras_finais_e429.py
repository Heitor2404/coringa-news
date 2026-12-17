"""Frame-accurate private sampling of an E418 CFR master in a single pass."""
from pathlib import Path
import math
import subprocess
from tempfile import TemporaryDirectory


def extract_many(video, times):
    times = list(times)
    if not times or any(not math.isfinite(t) or not 0 <= t < 360 for t in times):
        raise ValueError('E429_INVALID_TIME')
    # sample_times rounds to microseconds. Use the displayed frame at time t.
    lookup = {t: math.floor(t*30 + .000016) for t in times}
    numbers = sorted(set(lookup.values()))
    select = '+'.join(f'eq(n\\,{n})' for n in numbers)
    with TemporaryDirectory() as folder:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video),
            '-map','0:v:0','-an','-vf','select='+select,'-vsync','0',
            '-frames:v',str(len(numbers)),'-c:v','mjpeg','-q:v','3',
            str(Path(folder)/'%06d.jpg')],check=True,timeout=480)
        paths = sorted(Path(folder).glob('*.jpg'))
        if len(paths)!=len(numbers):
            raise ValueError('E429_MISSING_SAMPLE')
        images = {n:p.read_bytes() for n,p in zip(numbers,paths)}
    if any(not b.startswith(b'\xff\xd8') or not b.endswith(b'\xff\xd9') for b in images.values()):
        raise ValueError('E429_TRUNCATED_SAMPLE')
    return {t:images[n] for t,n in lookup.items()}
