"""Cooperative cancellation primitives for Foldorg scans."""
from threading import Event

class ScanCancelled(Exception):
    """Raised when the user cancels an active scan."""

def raise_if_cancelled(cancel_event: Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise ScanCancelled("Scan cancelled by user.")
