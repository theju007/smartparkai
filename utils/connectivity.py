import socket

# URL used to test actual internet connectivity. The check is lightweight:
# we only verify that a TCP connection to a well-known host succeeds.
DEFAULT_TEST_HOST = "8.8.8.8"
DEFAULT_TEST_PORT = 53
DEFAULT_TEST_TIMEOUT = 3


def has_internet(
    host: str = DEFAULT_TEST_HOST,
    port: int = DEFAULT_TEST_PORT,
    timeout: float = DEFAULT_TEST_TIMEOUT,
) -> bool:
    """Return True if the device can reach the internet.

    A raw TCP socket to a public DNS server is used so the check works even
    when no HTTP library / real backend is running (college prototype).
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, socket.error):
        return False


def backend_reachable() -> bool:
    """Return True if the local Flask backend / server can be reached.

    Used to decide whether freshly-created offline payments can (or must)
    wait for a later sync. This is a prototype-friendly check that only looks
    at whether the machine itself can talk to the outside world; whether the
    server database write succeeds is handled separately during sync.
    """
    return has_internet()
