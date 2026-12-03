"""Serialize private reports to standard JSON while preserving accounting.
Positive infinity is solely an internal uncapped sentinel, not a numeric result.
"""
import json,math
from pathlib import Path

def standard(x):
    if isinstance(x,float) and not math.isfinite(x):
        if x==float('inf'):return None
        raise ValueError('E405-RELATORIO-NUMERO-INVALIDO')
    if isinstance(x,dict):return {k:standard(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [standard(v) for v in x]
    return x

def write_standard(path,x):
    Path(path).write_text(json.dumps(standard(x),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
