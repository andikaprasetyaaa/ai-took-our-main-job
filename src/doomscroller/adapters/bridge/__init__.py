"""Loopback-only HTTP bridge connecting the MV3 Web Extension to the Python core."""

from .http_bridge import BridgeState, LocalBridgeServer, create_bridge_server

__all__ = ["BridgeState", "LocalBridgeServer", "create_bridge_server"]
