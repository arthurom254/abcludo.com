import msgpack


def pack(message):
    """Every websocket frame is a binary msgpack blob, never readable JSON text."""
    return msgpack.packb(message, use_bin_type=True)


def unpack(data):
    if len(data) > 4096:  # frames from clients are tiny
        raise ValueError("frame too large")
    return msgpack.unpackb(data, raw=False)
