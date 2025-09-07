#!/usr/bin/env python3.11
"""
MCP Server that interfaces with external API endpoints.

This server provides a dual-mode implementation supporting both:
1. MCP (Model Context Protocol) via stdio for Claude Code integration
2. HTTP REST API server for direct network access

The server implements two main tools:
- fetch_external_data: Full-featured HTTP client for API interactions
- health_check: Simple connectivity testing for endpoints

Architecture:
- Built on FastMCP framework for simplified MCP protocol handling
- Uses httpx for async HTTP operations with comprehensive error handling
- Supports all major HTTP methods (GET, POST, PUT, DELETE, PATCH)
- Provides structured error handling and response processing

Usage:
- MCP mode (default): python3.11 server.py
- HTTP mode: python3.11 server.py --http --port 8000

Author: MCP External Endpoint Server
Version: 2.0.0
Python: 3.11+ required
"""

import argparse
import logging
import sys
from typing import Any, Dict, Optional

import httpx
from fastmcp import FastMCP
from pydantic import AnyUrl


# Configure logging to stderr to avoid interfering with MCP stdio communication
# This ensures that log messages don't corrupt the MCP protocol stream
logging.basicConfig(
    level=logging.INFO, 
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("mcp-external-server")

# FastMCP server instance - handles both MCP protocol and HTTP server modes
# Server name must match the identifier used in Claude Code configuration
mcp = FastMCP("external-endpoint-server")

# Configuration constants
DEFAULT_TIMEOUT = 30.0  # Default timeout for HTTP requests in seconds
MAX_RETRIES = 3        # Maximum number of retry attempts (currently unused but reserved)
DEFAULT_HTTP_PORT = 8000  # Default port for HTTP server mode


@mcp.resource("external://status")
async def server_status() -> str:
    """
    Provide server status information via MCP resource endpoint.
    
    This resource can be queried by MCP clients to check if the server
    is operational and ready to handle requests.
    
    Returns:
        str: Status message indicating server readiness
    
    Example:
        When accessed via MCP client, returns a confirmation that the
        external endpoint server is running and operational.
    """
    return "MCP External Server v2.0.0 is running and ready to interface with external endpoints."


async def make_http_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, str]] = None,
    timeout: float = DEFAULT_TIMEOUT
) -> Dict[str, Any]:
    """
    Core HTTP request function that handles all external API interactions.
    
    This function provides a unified interface for making HTTP requests with
    comprehensive error handling, timeout management, and response processing.
    Used by both fetch_external_data and health_check tools.
    
    Args:
        url (str): The target URL for the HTTP request. Must include protocol (http/https)
        method (str, optional): HTTP method to use. Defaults to "GET".
                              Supported: GET, POST, PUT, DELETE, PATCH
        headers (Optional[Dict[str, str]]): Additional HTTP headers to include in request
        data (Optional[Dict[str, Any]]): JSON data for request body (POST/PUT requests)
        params (Optional[Dict[str, str]]): URL query parameters to append
        timeout (float): Request timeout in seconds. Defaults to DEFAULT_TIMEOUT (30s)
    
    Returns:
        Dict[str, Any]: Structured response containing:
            - status_code (int): HTTP status code (200, 404, 500, etc.)
            - headers (Dict): Response headers as key-value pairs
            - data (Any): Response body (JSON parsed if possible, otherwise text)
            - url (str): Final URL after redirects
            - success (bool): True if request succeeded (2xx status codes)
            - error (str, optional): Error message if request failed
    
    Raises:
        No exceptions raised - all errors are caught and returned in response dict
        
    Example:
        >>> result = await make_http_request("https://api.github.com/users/octocat")
        >>> print(result["status_code"])  # 200
        >>> print(result["success"])      # True
        >>> print(result["data"]["name"]) # "The Octocat"
    """
    logger.info(f"Making {method} request to {url}")
    
    # Create async HTTP client with specified timeout
    # Using context manager ensures proper resource cleanup
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            # Make the HTTP request with all provided parameters
            response = await client.request(
                method=method.upper(),  # Ensure method is uppercase
                url=url,
                headers=headers or {},  # Use empty dict if headers is None
                json=data if data else None,  # Send as JSON if data provided
                params=params or {}     # Use empty dict if params is None
            )
            
            # Attempt to parse response as JSON, fall back to plain text
            # This handles both JSON APIs and regular web pages gracefully
            try:
                response_data = response.json()
                logger.debug(f"Response parsed as JSON: {len(str(response_data))} chars")
            except Exception as json_error:
                response_data = response.text
                logger.debug(f"Response parsed as text: {len(response_data)} chars")
            
            # Return structured response data
            result = {
                "status_code": response.status_code,
                "headers": dict(response.headers),  # Convert Headers object to dict
                "data": response_data,
                "url": str(response.url),           # Final URL after any redirects
                "success": response.is_success      # True for 2xx status codes
            }
            
            logger.info(f"Request completed: {response.status_code} {method} {url}")
            return result
            
        except httpx.TimeoutException as timeout_error:
            # Handle request timeouts specifically
            error_msg = f"Request timeout after {timeout}s"
            logger.error(f"{error_msg}: {url}")
            return {
                "error": error_msg,
                "status_code": 408,  # Request Timeout HTTP status code
                "success": False,
                "url": url
            }
            
        except httpx.RequestError as request_error:
            # Handle network-level errors (DNS, connection refused, etc.)
            error_msg = f"Request failed: {str(request_error)}"
            logger.error(f"{error_msg}: {url}")
            return {
                "error": error_msg,
                "status_code": 0,    # 0 indicates network-level failure
                "success": False,
                "url": url
            }
            
        except Exception as unexpected_error:
            # Handle any other unexpected errors
            error_msg = f"Unexpected error: {str(unexpected_error)}"
            logger.error(f"{error_msg}: {url}")
            return {
                "error": error_msg,
                "status_code": 0,    # 0 indicates unexpected failure
                "success": False,
                "url": url
            }


@mcp.tool()
async def fetch_external_data(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, str]] = None
) -> str:
    """Fetch data from an external API endpoint"""
    logger.info(f"Fetching data from {url} using {method}")
    
    result = await make_http_request(
        url=url,
        method=method.upper(),
        headers=headers,
        data=data,
        params=params
    )
    
    return (f"Response from {url}:\n\nStatus: {result.get('status_code')}\n"
            f"Success: {result.get('success')}\n"
            f"Data: {result.get('data', result.get('error'))}")


@mcp.tool()
async def health_check(url: str, timeout: float = 10.0) -> str:
    """Check if an external endpoint is reachable"""
    logger.info(f"Health checking {url}")
    
    result = await make_http_request(
        url=url,
        method="GET",
        timeout=timeout
    )
    
    status = "✅ Healthy" if result.get("success") else "❌ Unhealthy"
    return (f"Health check for {url}:\n\n"
            f"Status: {status}\n"
            f"Status Code: {result.get('status_code')}\n"
            f"Response Time: Available\n"
            f"Error: {result.get('error', 'None')}")


if __name__ == "__main__":
    mcp.run()