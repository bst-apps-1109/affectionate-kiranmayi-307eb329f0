import os
import httpx
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class ResourceType(str, Enum):
    STORAGE = "storage"
    DATABASE = "database"
    CACHE = "cache"
    MESSAGE_QUEUE = "message_queue"

class ResourceManager:
    """Generic Resource Manager for all resource types in generated applications"""

    def __init__(self):
        self.platform_base_url = os.getenv("BACKSTRACT_PLATFORM_URL",  "https://app.mayson.dev")
        self.auth_token = self._load_auth_token()
        self._credentials = {}  # One-time fetch on startup for user-provisioned resources
        self._client = None
        self._initialized = False

    def _load_auth_token(self) -> Optional[str]:
        """Load BST token from environment variable or K8s secret mount"""
        # Priority 1: Environment variable (current behavior)
        token = os.getenv("BACKSTRACT_AUTH_TOKEN")
        if token:
            return token

        # Priority 2: K8s secret mount (new secure method)
        secret_paths = [
            "/var/run/secrets/bst-token/token",  # Standard K8s secret mount
            "/etc/secrets/bst/token",           # Custom mount path
        ]

        for secret_path in secret_paths:
            try:
                with open(secret_path, 'r') as f:
                    token = f.read().strip()
                    if token:
                        logger.info(f"Loaded BST token from {secret_path}")
                        return token
            except (FileNotFoundError, PermissionError, IOError):
                continue

        logger.warning("No BST token found in environment or secret mounts")
        return None

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with proper configuration"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                limits=httpx.Limits(max_keepalive_connections=10, max_connections=50)
            )
        return self._client

    async def initialize(self):
        """Initialize ResourceManager - fetch all credentials once at startup"""
        if self._initialized:
            return

        logger.info("Initializing ResourceManager...")

        # Log environment and configuration details
        masked_url = self.platform_base_url
        masked_token = f"***{self.auth_token[-8:]}" if self.auth_token else "NOT_SET"
        logger.info(f"Platform URL: {masked_url}")
        logger.info(f"Auth Token: {masked_token}")
        logger.info(f"Resource config: {RESOURCE_CONFIG}")
        logger.info(f"Used resources: {USED_RESOURCES}")

        # Validate token is available for user-provisioned resources
        has_user_provisioned = any(
            config.get("provider_type", "user_provisioned") == "user_provisioned"
            for config in RESOURCE_CONFIG.values()
        )

        if has_user_provisioned and not self.auth_token:
            error_msg = "BACKSTRACT_AUTH_TOKEN not found but required for user-provisioned resources"
            logger.error(error_msg)
            raise ValueError(error_msg)

        try:
            client = await self._get_http_client()
            headers = {"Authorization": f"Bearer {self.auth_token}"}

            # Fetch credentials for all user-provisioned resources at startup
            for alias, config in RESOURCE_CONFIG.items():
                provider_type = config.get("provider_type", "user_provisioned")
                if provider_type == "user_provisioned":
                    resource_id = config["resource_id"]

                    try:
                        response = await client.get(
                            f"{self.platform_base_url}/api/v1/resources/{resource_id}/credentials",
                            headers=headers
                        )

                        if response.status_code == 200:
                            data = response.json()
                            credentials = data.get("value", {}).get("credentials", {})
                            self._credentials[resource_id] = credentials
                            logger.info(f"Loaded credentials for resource {alias} ({resource_id})")
                        elif response.status_code == 404:
                            logger.warning(f"No credentials found for resource {alias} ({resource_id})")
                            self._credentials[resource_id] = {}
                        else:
                            logger.error(f"Failed to fetch credentials for {alias}: {response.status_code}")
                            self._credentials[resource_id] = {}
                    except Exception as e:
                        logger.error(f"Error fetching credentials for {alias}: {str(e)}")
                        self._credentials[resource_id] = {}

            self._initialized = True
            logger.info("ResourceManager initialization complete")

        except Exception as e:
            logger.error(f"Failed to initialize ResourceManager: {str(e)}")
            raise

    def get_resource_info(self, resource_alias: str) -> Tuple[str, ResourceType]:
        """Get resource ID and type from alias (synchronous lookup)"""
        if resource_alias not in RESOURCE_CONFIG:
            raise ValueError(f"Resource alias '{resource_alias}' not found")

        config = RESOURCE_CONFIG[resource_alias]
        return config["resource_id"], ResourceType(config["type"])

    def is_platform_provisioned(self, resource_alias: str) -> bool:
        """Check if resource is platform-provisioned"""
        if resource_alias not in RESOURCE_CONFIG:
            return False

        config = RESOURCE_CONFIG[resource_alias]
        provider_type = config.get("provider_type", "user_provisioned")
        return provider_type == "platform_provisioned"

    def get_credentials(self, resource_alias: str) -> Dict[str, str]:
        """Get credentials for user-provisioned resource (from startup cache)"""
        if not self._initialized:
            raise RuntimeError("ResourceManager not initialized. Call initialize() first.")

        if self.is_platform_provisioned(resource_alias):
            return {}  # No credentials needed for platform-provisioned

        resource_id, _ = self.get_resource_info(resource_alias)
        return self._credentials.get(resource_id, {})

    def get_resource_by_alias(self, resource_alias: str) -> Dict[str, Any]:
        """Get complete resource information including credentials by alias"""
        resource_id, resource_type = self.get_resource_info(resource_alias)
        is_platform = self.is_platform_provisioned(resource_alias)
        credentials = self.get_credentials(resource_alias)

        return {
            "resource_id": resource_id,
            "resource_type": resource_type.value,
            "alias": resource_alias,
            "is_platform_provisioned": is_platform,
            "credentials": credentials,
            "api_base_path": self.get_api_base_path(resource_type)
        }

    async def execute_platform_operation(
        self,
        resource_alias: str,
        operation: str,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        """Execute operation on platform-provisioned resource via API proxy"""
        if not self.is_platform_provisioned(resource_alias):
            raise ValueError(f"Resource {resource_alias} is not platform-provisioned")

        if not self.auth_token:
            error_msg = "BACKSTRACT_AUTH_TOKEN not found but required for platform operations"
            logger.error(error_msg)
            raise ValueError(error_msg)

        try:
            resource_id, resource_type = self.get_resource_info(resource_alias)
            client = await self._get_http_client()
            headers = {"Authorization": f"Bearer {self.auth_token}"}

            base_path = self.get_api_base_path(resource_type)

            # Map operations to HTTP methods and endpoints
            operation_mapping = {
                # Storage operations
                "upload": ("POST", "/files"),
                "download": ("GET", "/files"),
                "delete": ("DELETE", "/files"),
                "list": ("GET", "/files"),
                "get_info": ("GET", "/files/info"),

                # Cache operations
                "get": ("GET", "/get"),
                "set": ("POST", "/set"),
                "delete_key": ("DELETE", "/delete"),
                "expire": ("POST", "/expire"),

                # Database operations
                "query": ("POST", "/query"),
                "execute": ("POST", "/execute"),

                # Generic operations
                "validate": ("POST", "/validate"),
                "metrics": ("GET", "/usage/metrics"),
            }

            if operation not in operation_mapping:
                raise ValueError(f"Unknown operation: {operation}")

            method, endpoint = operation_mapping[operation]
            url = f"{self.platform_base_url}/sigma{base_path}/{resource_id}{endpoint}"

            request_kwargs = {"headers": headers}
            if method in ["POST", "PUT", "PATCH"] and kwargs:
                request_kwargs["json"] = kwargs
            elif method == "GET" and kwargs:
                request_kwargs["params"] = kwargs

            # Enhanced logging for debugging
            masked_headers = {k: v if k != "Authorization" else f"Bearer ***{v[-8:]}" for k, v in headers.items()}
            logger.info(f"Platform API call: {method} {url}")
            logger.info(f"Headers: {masked_headers}")
            if kwargs:
                logger.info(f"Request data: {kwargs}")

            response = await client.request(method, url, **request_kwargs)

            # Log response details
            logger.info(f"Response status: {response.status_code}")

            if response.status_code >= 200 and response.status_code < 300:
                try:
                    response_data = response.json()
                    logger.info(f"Response data: {response_data}")
                    return response_data
                except Exception as json_error:
                    logger.warning(f"Could not parse JSON response: {json_error}")
                    logger.info(f"Raw response: {response.text[:500]}...")
                    return {"status": "success", "status_code": response.status_code}
            else:
                logger.error(f"Platform API call failed: {method} {url} - {response.status_code}")
                try:
                    error_body = response.text
                    logger.error(f"Error response body: {error_body[:1000]}...")
                except:
                    logger.error("Could not read error response body")
                return None

        except Exception as e:
            logger.error(f"Error in platform operation {operation}: {str(e)}")
            return None

    def get_api_base_path(self, resource_type: ResourceType) -> str:
        """Get the API base path for any resource type"""
        resource_paths = {
            ResourceType.STORAGE: "/api/v1/resources/storage",
            ResourceType.DATABASE: "/api/v1/resources/database",
            ResourceType.CACHE: "/api/v1/resources/cache",
            ResourceType.MESSAGE_QUEUE: "/api/v1/resources/queue"
        }

        return resource_paths.get(resource_type, "/api/v1/resources")

    async def get_platform_auth_headers(self) -> Dict[str, str]:
        """Get headers for platform API authentication"""
        return {"Authorization": f"Bearer {self.auth_token}"}

    async def cleanup(self):
        """Clean up HTTP client"""
        if self._client:
            await self._client.aclose()
            self._client = None

# Platform configuration
platform_base_url = os.getenv("BACKSTRACT_PLATFORM_URL",  "https://app.mayson.dev")
auth_token = os.getenv("BACKSTRACT_AUTH_TOKEN")

# Resource configuration - maps aliases to resource IDs, types, and provisioning info
# In real implementation, this would be populated at generation time
RESOURCE_CONFIG = {"resource_cache_7e85adbe7fe44004a9a7bd7bac2c8382": {"provider": "redis", "resource_id": "resource_cache_7e85adbe7fe44004a9a7bd7bac2c8382", "type": "cache"}, "resource_storage_d119e76bf83143a2809ed4775a19fa31": {"provider": "aws_s3", "resource_id": "resource_storage_d119e76bf83143a2809ed4775a19fa31", "type": "storage"}, "resource_storage_e3fe0857b61b410db2afc3f44f5f3426": {"provider": "aws_s3", "resource_id": "resource_storage_e3fe0857b61b410db2afc3f44f5f3426", "type": "storage"}}

# Resource aliases used in this application
USED_RESOURCES = ["resource_storage_e3fe0857b61b410db2afc3f44f5f3426", "resource_storage_d119e76bf83143a2809ed4775a19fa31", "resource_cache_7e85adbe7fe44004a9a7bd7bac2c8382"]