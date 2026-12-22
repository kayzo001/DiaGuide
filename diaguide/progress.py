"""Request-local progress. No generated text crosses this channel."""
from contextvars import ContextVar
from concurrent.futures import CancelledError

listener = ContextVar("listener", default=None)


def stage(name=None):
    callback = listener.get()
    if callback is not None and not callback(name):
        raise CancelledError()

