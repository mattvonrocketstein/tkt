"""hub/rpc: the hub's rpc socket, a relay to the urn service on the host, which streams a plugin rpc call's log."""

from libtkt.compose import host_service


def websocket_config(conf: dict) -> dict:
    """The hub/rpc socket's config: where the urn service is, as the hub's container reaches it."""
    return dict(conf, service=host_service("urn"))
