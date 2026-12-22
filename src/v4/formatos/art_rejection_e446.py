"""Durable owner veto on an EXACT generated/rendered artifact.
A provenance or technical pass cannot overrule it. An original source is not
rejected merely because a transformation of it was rejected. Never treat
a different hash as human approval; it still needs independent review.
"""
from __future__ import annotations
import json,re
from pathlib import Path

SCHEMA='coringa.art.rejections.e446.v1'
REGISTRY=Path(__file__).resolve().parents[3]/'benchmarks/e446/rejected_artifacts.json'
HEX=re.compile(r'^[a-f0-9]{64}$')
SCOPES={'GENERATED_MASTER_ONLY','RENDERED_MAP_ONLY'}

def index(path=None):
    try:
        data=json.loads(Path(path or REGISTRY).read_text(encoding='utf8'))
        if (data.get('schema')!=SCHEMA or data.get('publish') is not False or
            not isinstance(data.get('entries'),list) or not data['entries']):
            raise ValueError('schema')
        out={}
        for row in data['entries']:
            if (not isinstance(row,dict) or row.get('scope') not in SCOPES
                or not row.get('reason_code') or not row.get('reason')
                or not isinstance(row.get('delivery_message_id'),int)
                or not row.get('source') or not row.get('date')):
                raise ValueError('entry')
            for key in ('artifact_sha256','received_sha256'):
                h=row.get(key)
                if not isinstance(h,str) or not HEX.fullmatch(h) or h in out:
                    raise ValueError('sha')
                out[h]=row
        return out
    except (OSError,ValueError,TypeError,AttributeError) as e:
        raise ValueError('E446_ART_REJECTION_REGISTRY_INVALID') from e

def rejection(sha256):
    return index().get(sha256) if isinstance(sha256,str) else None

def is_rejected(sha256):
    return rejection(sha256) is not None

def require_not_rejected(sha256):
    row=rejection(sha256)
    if row:
        raise ValueError('E446_ART_REJECTED:'+row['reason_code'])
