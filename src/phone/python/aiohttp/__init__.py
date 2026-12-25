"""MoDocs works offline. The signature library only needs these names to exist; nothing here opens a connection."""


class ClientError(Exception):
    pass


class ClientSession:
    def __init__(self, *_, **__):
        raise ClientError("offline")


class ClientTimeout:
    def __init__(self, *_, **__):
        pass
