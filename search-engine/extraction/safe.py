import http.client
import ipaddress
import socket
import urllib.request


def safe_connection(address, timeout, source=None):
    """Find the real address of the site. Connect only if it is on the public internet."""
    host, port = address
    for answer in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        ip = answer[4][0]
        if not ipaddress.ip_address(ip).is_global:
            raise OSError(f"blocked: {host} is {ip}, which is not on the public internet")
    return socket.create_connection((ip, port), timeout, source)


class SafeHTTP(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = safe_connection


class SafeHTTPS(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = safe_connection


class HTTPDoor(urllib.request.HTTPHandler):
    def http_open(self, request):
        return self.do_open(SafeHTTP, request)


class HTTPSDoor(urllib.request.HTTPSHandler):
    def https_open(self, request):
        return self.do_open(SafeHTTPS, request)


opener = urllib.request.OpenerDirector()
for part in (HTTPDoor, HTTPSDoor, urllib.request.HTTPRedirectHandler, urllib.request.HTTPErrorProcessor,
             urllib.request.HTTPDefaultErrorHandler, urllib.request.UnknownHandler):
    opener.add_handler(part())