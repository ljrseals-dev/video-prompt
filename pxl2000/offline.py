"""
Offline enforcement.

``enforce_offline()`` makes the ML libraries refuse to touch the network (env flags), and
``install_network_guard()`` additionally makes *Python-level* outbound connections to anything
but loopback raise. The guard catches the usual accidents (a library trying to fetch weights
or telemetry). It cannot stop native code that opens its own sockets or a subprocess - for a
true air gap use the OS (no route / firewall / container with ``--network none``).
"""

from __future__ import annotations

import ipaddress
import os
import socket

_OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_DATASETS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "DIFFUSERS_DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
}

_guard_installed = False
_orig_connect = socket.socket.connect
_orig_connect_ex = socket.socket.connect_ex


class OfflineViolation(ConnectionError):
    """An outbound, non-loopback connection was attempted in offline mode."""


def enforce_offline() -> None:
    os.environ.update(_OFFLINE_ENV)


def _is_local(address) -> bool:
    if isinstance(address, (str, bytes)):          # AF_UNIX path
        return True
    host = address[0]
    if isinstance(host, bytes):
        host = host.decode()
    if host in ("localhost", ""):
        return True
    try:
        return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return False                               # a hostname that is not 'localhost'


def install_network_guard() -> None:
    global _guard_installed
    if _guard_installed:
        return

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(address):
            raise OfflineViolation(f"offline mode: blocked outbound connection to {address[0]}")
        return _orig_connect(self, address)

    def guarded_connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(address):
            raise OfflineViolation(f"offline mode: blocked outbound connection to {address[0]}")
        return _orig_connect_ex(self, address)

    socket.socket.connect = guarded_connect
    socket.socket.connect_ex = guarded_connect_ex
    _guard_installed = True


def remove_network_guard() -> None:
    """For tests."""
    global _guard_installed
    socket.socket.connect = _orig_connect
    socket.socket.connect_ex = _orig_connect_ex
    _guard_installed = False
