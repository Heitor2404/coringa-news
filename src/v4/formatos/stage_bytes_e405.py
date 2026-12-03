"""Bounded-memory, verified atomic staging of already acquired media."""
import hashlib,os,shutil,tempfile
from pathlib import Path
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preservar(dest,expected,*,source=None,data=None):
    dest=Path(dest)
    if dest.is_symlink():raise ValueError('E405-STAGE-SYMLINK')
    if dest.exists():
        if not dest.is_file() or digest(dest)!=expected:raise ValueError('E405-STAGE-CACHE-HASH')
        return
    fd,name=tempfile.mkstemp(prefix='.stage-',dir=dest.parent);os.close(fd)
    tmp=Path(name)
    try:
        if source is not None:
            with Path(source).open('rb') as a,tmp.open('wb') as b:shutil.copyfileobj(a,b,length=1024*1024)
        elif isinstance(data,bytes):tmp.write_bytes(data)
        else:raise ValueError('E405-STAGE-NO-BYTES')
        if digest(tmp)!=expected:raise ValueError('E405-STAGE-HASH')
        # Atomic publish; content-addressed cache must match even on reuse.
        if dest.exists():
            if dest.is_symlink() or digest(dest)!=expected:raise ValueError('E405-STAGE-CACHE-HASH')
        else:os.replace(tmp,dest)
    finally:tmp.unlink(missing_ok=True)
