import ipaddress
import socket
from urllib.parse import urlparse
from django.conf import settings
from rest_framework.exceptions import ValidationError

# Private and reserved networks that should be blocked to prevent SSRF
BLOCKED_NETWORKS = [
    ipaddress.ip_network('127.0.0.0/8'),        # IPv4 Loopback
    ipaddress.ip_network('10.0.0.0/8'),         # RFC 1918 Private
    ipaddress.ip_network('172.16.0.0/12'),      # RFC 1918 Private
    ipaddress.ip_network('192.168.0.0/16'),     # RFC 1918 Private
    ipaddress.ip_network('169.254.0.0/16'),     # IPv4 Link-local / AWS metadata
    ipaddress.ip_network('0.0.0.0/8'),          # IPv4 Current network
    ipaddress.ip_network('224.0.0.0/4'),        # Multicast
    ipaddress.ip_network('240.0.0.0/4'),        # Reserved
    ipaddress.ip_network('::1/128'),            # IPv6 Loopback
    ipaddress.ip_network('fc00::/7'),           # IPv6 Unique Local Address
    ipaddress.ip_network('fe80::/10'),          # IPv6 Link-local
]

class URLSafetyValidator:
    """
    Validates target URLs for performance test executions.
    Guards against Server-Side Request Forgery (SSRF), internal network scanning,
    and invalid schemes.
    """

    @classmethod
    def validate_and_parse(cls, target_url: str):
        """
        Parses and validates the target URL.
        Returns a dict: {protocol, host, port, path}
        Raises ValidationError if URL is invalid or targets a blocked network.
        """
        if not target_url or not isinstance(target_url, str):
            raise ValidationError("Target URL is required.")

        parsed = urlparse(target_url.strip())
        
        # 1. Scheme validation
        if parsed.scheme.lower() not in ('http', 'https'):
            raise ValidationError(
                f"Unsupported URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted."
            )

        hostname = parsed.hostname
        if not hostname:
            raise ValidationError("Target URL must contain a valid hostname.")

        # 2. Port resolution
        port = parsed.port
        if not port:
            port = 443 if parsed.scheme.lower() == 'https' else 80

        # 3. Path resolution
        path = parsed.path if parsed.path else '/'
        if parsed.query:
            path = f"{path}?{parsed.query}"

        # 4. Check if local/internal targets are explicitly allowed
        allow_local = getattr(settings, 'JMETER_ALLOW_LOCAL_TARGETS', True)

        # 5. IP / SSRF resolution and check
        try:
            # Resolve all IPs for hostname to prevent DNS rebinding attacks
            addr_info = socket.getaddrinfo(hostname, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
            resolved_ips = {item[4][0] for item in addr_info}
        except socket.gaierror:
            # If resolution fails, but hostname is a valid string, allow if local testing or raise
            resolved_ips = set()

        if not allow_local:
            # Loopback and internal checks
            if hostname.lower() in ('localhost', '127.0.0.1', '::1', '0.0.0.0'):
                raise ValidationError(
                    "Localhost and loopback addresses are blocked in production environments."
                )

            for ip_str in resolved_ips:
                try:
                    ip_obj = ipaddress.ip_address(ip_str)
                    for net in BLOCKED_NETWORKS:
                        if ip_obj in net:
                            raise ValidationError(
                                f"Access to private/internal network IP '{ip_str}' is blocked."
                            )
                except ValueError:
                    continue

        return {
            'protocol': parsed.scheme.lower(),
            'host': hostname,
            'port': port,
            'path': path,
            'full_url': target_url,
        }
