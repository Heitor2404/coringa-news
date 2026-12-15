"""E411 integration: same structural admission used by the canonical bridge.
A declaration is not clearance, and ambiguous version codes are not licenses.
Discovery remains unrestricted; only allocation of acquired media is gated.
"""
from urllib.parse import urlsplit

def admit(c,meta):
    from src.v4.formatos import ponte_cobertura_filme as P
    if not isinstance(c,dict) or not isinstance(meta,dict):return None,"MALFORMED_RECEIPT"
    if not c.get("pagina") or not c.get("credito"):return None,"MISSING_PAGE_OR_CREDIT"
    try:
        u=urlsplit(c["pagina"])
        if u.scheme!="https" or not u.hostname or u.username or u.password:return None,"UNSAFE_SOURCE_PAGE"
        if c.get("fonte")=="inaturalist" and str(c.get("licenca") or "").upper() in ("CC-BY","CC-BY-SA"):
            return None,"PHOTO_LICENSE_VERSION_UNVERIFIED"
        receipt=P.licenca_documental(c,meta)
    except (ValueError,TypeError,KeyError,AttributeError):
        return None,"MALFORMED_CANONICAL_RECEIPT"
    return (receipt,None) if receipt else (None,"CANONICAL_RIGHTS_RECEIPT_PENDING")
