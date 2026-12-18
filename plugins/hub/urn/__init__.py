"""hub/urn: the hub's urn socket, a relay to the urn service on the host, which libtkt.hub.runner serves."""

from libtkt.compose import host_service


def websocket_config(conf: dict) -> dict:
    """The hub/urn socket's config: where the urn service is, as the hub's container reaches it."""
    return dict(conf, service=host_service("urn"))
