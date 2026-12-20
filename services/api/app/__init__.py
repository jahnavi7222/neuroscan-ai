"""NeuroScan AI inference API."""

try:  # Trust the OS certificate store (needed behind corporate TLS proxies such as Zscaler).
    import truststore

    truststore.inject_into_ssl()
except ImportError:  # pragma: no cover
    pass
