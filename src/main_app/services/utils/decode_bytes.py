
def coerce_bytes(v):
    if isinstance(v, str):
        return v.encode('utf-8')
    return v
