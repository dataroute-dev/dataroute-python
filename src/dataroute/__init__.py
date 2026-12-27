"""Official zero-dependency Python SDK for DataRoute (https://dataroute.dev)."""

from .client import Artifact, DEFAULT_BASE_URL, DataRouteClient, ENV_API_KEY
from .exceptions import DataRouteError

__version__ = "0.1.0"

__all__ = [
    "Artifact",
    "DEFAULT_BASE_URL",
    "DataRouteClient",
    "DataRouteError",
    "ENV_API_KEY",
    "__version__",
]
