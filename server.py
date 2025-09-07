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
from pydantic import AnyUrl, BaseModel
import json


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
            except Exception:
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
            
        except httpx.TimeoutException:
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
    """
    Comprehensive HTTP client tool for interacting with external API endpoints.
    
    This tool provides full-featured HTTP client capabilities, supporting all major
    HTTP methods and request types. Ideal for API integrations, data fetching,
    and general web service interactions.
    
    Args:
        url (str): Target URL for the HTTP request. Must include protocol (http:// or https://)
                  Examples: "https://api.github.com/users/octocat", "http://localhost:3000/api/data"
        method (str, optional): HTTP method to use. Defaults to "GET".
                               Supported methods: GET, POST, PUT, DELETE, PATCH
                               Case-insensitive (automatically converted to uppercase)
        headers (Optional[Dict[str, str]]): Additional HTTP headers to include in the request.
                                          Useful for authentication, content-type specification, etc.
                                          Example: {"Authorization": "Bearer token", "Content-Type": "application/json"}
        data (Optional[Dict[str, Any]]): JSON data to send in the request body.
                                       Automatically serialized to JSON and sent with appropriate content-type.
                                       Primarily used with POST, PUT, PATCH requests.
                                       Example: {"name": "John", "age": 30}
        params (Optional[Dict[str, str]]): URL query parameters to append to the request URL.
                                         Example: {"page": "1", "limit": "10"} → ?page=1&limit=10
    
    Returns:
        str: Formatted response containing:
             - HTTP status code and success indicator
             - Response data (JSON parsed if possible, otherwise raw text)
             - Error message if request failed
    
    Example Usage:
        # Simple GET request
        fetch_external_data("https://api.github.com/users/octocat")
        
        # POST request with JSON data
        fetch_external_data(
            url="https://api.example.com/users",
            method="POST",
            headers={"Authorization": "Bearer your-token"},
            data={"name": "John Doe", "email": "john@example.com"}
        )
        
        # GET request with query parameters
        fetch_external_data(
            url="https://api.example.com/search",
            params={"q": "python", "limit": "10"}
        )
    
    Note:
        - Requires full URL with protocol (http:// or https://)
        - Uses 30-second default timeout (configurable in server settings)
        - Automatically handles JSON parsing and error responses
        - All network and parsing errors are caught and returned as formatted strings
    """
    logger.info(f"Tool fetch_external_data called: {method.upper()} {url}")
    
    # Call the core HTTP request function with provided parameters
    result = await make_http_request(
        url=url,
        method=method.upper(),  # Ensure consistent uppercase method
        headers=headers,
        data=data,
        params=params
    )
    
    # Format the response for human-readable output
    # This provides a consistent format whether accessed via MCP or HTTP
    response_text = (
        f"Response from {url}:\n\n"
        f"Status: {result.get('status_code')}\n"
        f"Success: {result.get('success')}\n"
        f"Data: {result.get('data', result.get('error'))}"
    )
    
    logger.info(f"Tool fetch_external_data completed: {result.get('status_code')} for {url}")
    return response_text


@mcp.tool()
async def health_check(url: str, timeout: float = 10.0) -> str:
    """
    Simple connectivity and health check tool for external endpoints.
    
    This tool performs a lightweight GET request to verify that an endpoint
    is reachable and responding. Ideal for monitoring, troubleshooting, and
    validating API availability before making more complex requests.
    
    Args:
        url (str): Target URL to health check. Must include protocol (http:// or https://)
                  Examples: "https://api.github.com", "http://localhost:8080"
                  Common targets: API endpoints, web services, databases with HTTP interfaces
        timeout (float, optional): Request timeout in seconds. Defaults to 10.0 seconds.
                                 Lower values for quick checks, higher for slow services.
                                 Range: 1.0 to 300.0 seconds recommended
    
    Returns:
        str: Formatted health check report containing:
             - Health status indicator (✅ Healthy / ❌ Unhealthy)  
             - HTTP status code (200, 404, 500, etc.)
             - Response time information
             - Error details if check failed
    
    Example Usage:
        # Basic health check
        health_check("https://api.github.com")
        
        # Health check with custom timeout
        health_check("https://slow-api.example.com", timeout=30.0)
        
        # Check local development server
        health_check("http://localhost:3000", timeout=5.0)
    
    Health Status Indicators:
        ✅ Healthy: Endpoint responded with 2xx status code (200-299)
        ❌ Unhealthy: Any of the following occurred:
            - Non-2xx HTTP status code (4xx, 5xx)
            - Network connectivity issues (DNS, connection refused)
            - Request timeout
            - Other network or parsing errors
    
    Note:
        - Uses GET method only (minimal impact on target system)
        - Shorter default timeout (10s) compared to fetch_external_data (30s)
        - Does not send any request body or custom headers
        - Requires full URL with protocol (http:// or https://)
        - Response body content is not returned (only status information)
    """
    logger.info(f"Tool health_check called for {url} (timeout: {timeout}s)")
    
    # Perform the health check using a simple GET request
    result = await make_http_request(
        url=url,
        method="GET",
        timeout=timeout
    )
    
    # Determine health status based on HTTP success (2xx status codes)
    status = "✅ Healthy" if result.get("success") else "❌ Unhealthy"
    
    # Format the health check report
    response_text = (
        f"Health check for {url}:\n\n"
        f"Status: {status}\n"
        f"Status Code: {result.get('status_code')}\n"
        f"Response Time: Available\n"  # Note: Could be enhanced to show actual response time
        f"Error: {result.get('error', 'None')}"
    )
    
    logger.info(f"Tool health_check completed: {status} ({result.get('status_code')}) for {url}")
    return response_text


# Custom HTTP REST Endpoints for browser/curl access
# These endpoints wrap the MCP tools to provide traditional REST API access

class HealthCheckRequest(BaseModel):
    """Request model for health check endpoint."""
    url: str
    timeout: float = 10.0

class FetchDataRequest(BaseModel):
    """Request model for fetch external data endpoint."""
    url: str
    method: str = "GET"
    headers: Optional[Dict[str, str]] = None
    data: Optional[Dict[str, Any]] = None
    params: Optional[Dict[str, str]] = None

@mcp.custom_route("/", methods=["GET"])
async def root_endpoint(request):
    """
    Root endpoint providing server information and API documentation.
    
    This endpoint serves as the main entry point for HTTP clients,
    providing server status and available endpoint documentation.
    """
    from starlette.responses import JSONResponse
    
    return JSONResponse({
        "name": "MCP External Endpoint Server",
        "version": "2.0.0",
        "description": "Dual-mode server supporting MCP protocol and HTTP REST API",
        "modes": {
            "mcp": {
                "endpoint": "/mcp",
                "description": "MCP protocol endpoint for Claude Code integration",
                "transport": "streamable-http"
            },
            "rest": {
                "description": "HTTP REST API endpoints for direct access",
                "endpoints": {
                    "POST /api/health-check": "Check if external endpoint is reachable",
                    "POST /api/fetch-data": "Fetch data from external API endpoint",
                    "GET /api/status": "Get server status"
                }
            }
        },
        "documentation": "Visit /api/docs for detailed API documentation",
        "status": "healthy"
    })

@mcp.custom_route("/api/health-check", methods=["POST"])
async def rest_health_check(request):
    """
    REST endpoint for health checking external URLs.
    
    Accepts JSON payload with 'url' and optional 'timeout' fields.
    Returns health status information in JSON format.
    """
    from starlette.responses import JSONResponse
    
    try:
        # Parse JSON request body
        body = await request.json()
        req = HealthCheckRequest(**body)
        
        # Call the health check function directly (not the MCP tool wrapper)
        result_dict = await make_http_request(
            url=req.url,
            method="GET",
            timeout=req.timeout
        )
        
        # Format the response like the health_check tool does
        status = "✅ Healthy" if result_dict.get("success") else "❌ Unhealthy"
        result = (f"Health check for {req.url}:\n\n"
                 f"Status: {status}\n"
                 f"Status Code: {result_dict.get('status_code')}\n"
                 f"Response Time: Available\n"
                 f"Error: {result_dict.get('error', 'None')}")
        
        return JSONResponse({
            "success": True,
            "result": result
        })
        
    except Exception as error:
        logger.error(f"REST health_check error: {error}")
        return JSONResponse({
            "success": False,
            "error": str(error)
        }, status_code=400)

@mcp.custom_route("/api/fetch-data", methods=["POST"])  
async def rest_fetch_data(request):
    """
    REST endpoint for fetching data from external APIs.
    
    Accepts JSON payload with request parameters and returns
    the external API response in JSON format.
    """
    from starlette.responses import JSONResponse
    
    try:
        # Parse JSON request body
        body = await request.json()
        req = FetchDataRequest(**body)
        
        # Call the HTTP request function directly (not the MCP tool wrapper)
        result_dict = await make_http_request(
            url=req.url,
            method=req.method,
            headers=req.headers,
            data=req.data,
            params=req.params
        )
        
        # Format the response like the fetch_external_data tool does
        result = (f"Response from {req.url}:\n\n"
                 f"Status: {result_dict.get('status_code')}\n"
                 f"Success: {result_dict.get('success')}\n"
                 f"Data: {result_dict.get('data', result_dict.get('error'))}")
        
        return JSONResponse({
            "success": True,
            "result": result
        })
        
    except Exception as error:
        logger.error(f"REST fetch_data error: {error}")
        return JSONResponse({
            "success": False,
            "error": str(error)
        }, status_code=400)

@mcp.custom_route("/api/status", methods=["GET"])
async def rest_server_status(request):
    """
    REST endpoint for server status information.
    
    Returns current server status and configuration.
    """
    from starlette.responses import JSONResponse
    
    # Get server status directly (not the MCP resource wrapper)
    status_message = "MCP External Server v2.0.0 is running and ready to interface with external endpoints."
    
    return JSONResponse({
        "success": True,
        "status": status_message,
        "server": {
            "name": "external-endpoint-server",
            "version": "2.0.0",
            "transport": "http",
            "tools_count": 2,
            "tools": ["fetch_external_data", "health_check"]
        }
    })

@mcp.custom_route("/api/docs", methods=["GET"])
async def rest_api_docs(request):
    """
    REST endpoint providing API documentation.
    
    Returns comprehensive API documentation in JSON format.
    """
    from starlette.responses import JSONResponse
    
    return JSONResponse({
        "title": "MCP External Endpoint Server REST API",
        "version": "2.0.0",
        "description": "HTTP REST API for external endpoint interaction tools",
        "endpoints": {
            "POST /api/health-check": {
                "description": "Check if external endpoint is reachable",
                "parameters": {
                    "url": "string (required) - URL to check",
                    "timeout": "float (optional) - Timeout in seconds (default: 10.0)"
                },
                "example": {
                    "url": "https://api.github.com",
                    "timeout": 15.0
                }
            },
            "POST /api/fetch-data": {
                "description": "Fetch data from external API endpoint",
                "parameters": {
                    "url": "string (required) - Target URL",
                    "method": "string (optional) - HTTP method (default: GET)",
                    "headers": "object (optional) - HTTP headers",
                    "data": "object (optional) - JSON request body",
                    "params": "object (optional) - Query parameters"
                },
                "example": {
                    "url": "https://api.github.com/users/octocat",
                    "method": "GET"
                }
            },
            "GET /api/status": {
                "description": "Get server status information",
                "parameters": "None",
                "returns": "Server status and configuration"
            }
        },
        "mcp_endpoint": "/mcp",
        "mcp_description": "MCP protocol endpoint for Claude Code integration"
    })


def parse_arguments():
    """
    Parse command-line arguments to determine server mode and configuration.
    
    This function sets up argument parsing for both MCP stdio mode (default)
    and HTTP server mode with optional port configuration.
    
    Returns:
        argparse.Namespace: Parsed arguments containing:
            - http (bool): Whether to run in HTTP server mode
            - port (int): Port number for HTTP server (default: 8000)
            - debug (bool): Whether to enable debug logging
    
    Example:
        # Parse command line: python3.11 server.py --http --port 9000 --debug
        args = parse_arguments()
        print(args.http)   # True
        print(args.port)   # 9000 
        print(args.debug)  # True
    """
    parser = argparse.ArgumentParser(
        description="MCP External Endpoint Server - Dual-mode HTTP client server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Server Modes:
  MCP Mode (default):  Runs as MCP server via stdio for Claude Code integration
  HTTP Mode:          Runs as HTTP REST API server on specified port

Examples:
  python3.11 server.py                    # MCP mode (default)
  python3.11 server.py --http             # HTTP mode on port 8000
  python3.11 server.py --http --port 9000 # HTTP mode on port 9000
  python3.11 server.py --http --debug     # HTTP mode with debug logging

HTTP Endpoints (when --http is used):
  GET  /                              # Server status and documentation
  POST /tools/fetch_external_data     # Fetch data tool
  POST /tools/health_check            # Health check tool
  GET  /docs                          # OpenAPI documentation
        """
    )
    
    # HTTP server mode flag
    parser.add_argument(
        "--http",
        action="store_true",
        help="Run as HTTP server instead of MCP stdio server"
    )
    
    # Port configuration for HTTP mode
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_HTTP_PORT,
        help=f"Port number for HTTP server mode (default: {DEFAULT_HTTP_PORT})"
    )
    
    # Debug logging flag
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging for detailed request/response information"
    )
    
    return parser.parse_args()


def configure_logging(debug: bool = False):
    """
    Configure logging based on server mode and debug settings.
    
    Args:
        debug (bool): Enable debug-level logging with more verbose output
    
    Note:
        - MCP mode: Always logs to stderr to avoid stdio interference
        - HTTP mode: Can log to stdout since no stdio communication
        - Debug mode: Includes request/response details and timing information
    """
    level = logging.DEBUG if debug else logging.INFO
    
    # Reconfigure logging with appropriate level and more detailed format
    logging.basicConfig(
        level=level,
        stream=sys.stderr,  # Always use stderr to avoid MCP stdio interference
        format='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        force=True  # Override any existing configuration
    )
    
    if debug:
        logger.info("Debug logging enabled - verbose request/response logging active")


def main():
    """
    Main entry point that determines server mode and starts appropriate service.
    
    This function:
    1. Parses command-line arguments to determine mode
    2. Configures logging based on debug settings
    3. Starts either MCP stdio server or HTTP server
    4. Handles graceful shutdown on interruption
    
    Server Modes:
        - MCP Mode (default): Communicates via stdin/stdout using MCP protocol
        - HTTP Mode (--http): Runs HTTP server exposing tools as REST endpoints
    
    Exit Codes:
        0: Normal shutdown
        1: Configuration error or startup failure
        2: Interrupted by user (Ctrl+C)
    """
    # Parse command-line arguments
    args = parse_arguments()
    
    # Configure logging based on debug flag
    configure_logging(debug=args.debug)
    
    try:
        if args.http:
            # HTTP Server Mode - requires asyncio
            logger.info(f"Starting MCP External Endpoint Server v2.0.0 in HTTP mode on port {args.port}")
            logger.info(f"FastMCP HTTP server will expose tools as REST endpoints")
            logger.info(f"Access server at: http://localhost:{args.port}")
            logger.info(f"API documentation available at: http://localhost:{args.port}/docs")
            
            # Import asyncio only when needed for HTTP mode
            import asyncio
            
            async def run_http_server():
                # FastMCP provides built-in HTTP server capabilities via run_http_async
                # This will expose tools as POST endpoints and resources as GET endpoints
                await mcp.run_http_async(
                    host="0.0.0.0",      # Listen on all interfaces
                    port=args.port,       # Use specified port
                    log_level="debug" if args.debug else "info",
                    show_banner=True      # Show FastMCP startup banner
                )
            
            # Run the HTTP server in asyncio event loop
            asyncio.run(run_http_server())
            
        else:
            # MCP stdio Mode (default)
            logger.info("Starting MCP External Endpoint Server v2.0.0 in MCP stdio mode")
            logger.info("Server ready for Claude Code integration via MCP protocol")
            
            # Run in MCP stdio mode for Claude Code integration
            # This is the default mode that communicates via stdin/stdout
            # mcp.run() is synchronous and manages its own event loop
            mcp.run()
            
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user (Ctrl+C)")
        sys.exit(2)
        
    except Exception as error:
        logger.error(f"Server startup failed: {error}")
        sys.exit(1)


if __name__ == "__main__":
    # Python 3.11+ required for optimal async performance and modern type hints
    import sys
    if sys.version_info < (3, 11):
        print("ERROR: Python 3.11 or higher is required", file=sys.stderr)
        print(f"Current version: Python {sys.version}", file=sys.stderr)
        print("Please install Python 3.11+ and run with: python3.11 server.py", file=sys.stderr)
        sys.exit(1)
    
    # Run the main function (handles asyncio internally for HTTP mode)
    main()