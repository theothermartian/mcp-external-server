# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a dual-mode MCP (Model Context Protocol) server that provides tools to interface with external API endpoints. The server is implemented in Python 3.11+ using the FastMCP framework and supports two operational modes:

**MCP Mode (Default)**: Integrates with Claude Code via stdio communication
**HTTP Mode**: Runs as a standalone HTTP REST API server on a configurable port

### Core Tools:
- `fetch_external_data`: Comprehensive HTTP client for external API interactions (GET, POST, PUT, DELETE, PATCH)
- `health_check`: Lightweight connectivity testing for endpoint availability

## Architecture

- **server.py**: Single-file FastMCP server implementation using decorators and async patterns
- **config.json**: MCP server configuration for Claude Code integration
- **requirements.txt**: Python dependencies (fastmcp, httpx)

The server uses:
- **FastMCP** framework for simplified MCP protocol implementation with decorator-based approach
- **httpx** for async HTTP client operations with timeout and error handling
- **Structured logging** to stderr to avoid interfering with MCP communication

## FastMCP Structure

The server leverages FastMCP's decorator-based approach for clean, simple code:

### Server Initialization
```python
mcp = FastMCP("external-endpoint-server")
```

### Resource Definition
```python
@mcp.resource("external://status")
async def server_status() -> str:
    return "Status message"
```

### Tool Definitions
```python
@mcp.tool()
async def fetch_external_data(url: str, method: str = "GET", ...) -> str:
    # Tool implementation
    
@mcp.tool()
async def health_check(url: str, timeout: float = 10.0) -> str:
    # Health check implementation
```

### Server Entry Point
```python
if __name__ == "__main__":
    mcp.run()  # FastMCP handles all MCP protocol details
```

## Common Commands

### Installation
```bash
/opt/homebrew/bin/python3.11 -m pip install -r requirements.txt
```

### Running the Server

#### MCP Mode (Default - Claude Code Integration)
The server runs as an MCP server through Claude Code's configuration via stdio:
```bash
# Default MCP stdio mode for Claude Code integration
/opt/homebrew/bin/python3.11 server.py

# With debug logging
/opt/homebrew/bin/python3.11 server.py --debug
```

#### HTTP Mode (Standalone REST API Server)  
Run as an HTTP server for direct network access and repeated use:
```bash
# HTTP mode on default port 8000
/opt/homebrew/bin/python3.11 server.py --http

# HTTP mode on custom port with debug logging
/opt/homebrew/bin/python3.11 server.py --http --port 9000 --debug

# HTTP mode listening on all interfaces (0.0.0.0)
/opt/homebrew/bin/python3.11 server.py --http --port 8000
```

**HTTP REST API Endpoints (when using --http flag):**
- `GET /` - Server information and API overview
- `GET /api/docs` - Complete API documentation  
- `GET /api/status` - Server health and configuration
- `POST /api/health-check` - Health check tool (REST endpoint)
- `POST /api/fetch-data` - Data fetching tool (REST endpoint)
- `GET /mcp` - MCP protocol endpoint (for MCP clients)

**Browser-Accessible URLs:**
```bash
# Server information (browser-friendly)
http://localhost:8000/

# API documentation  
http://localhost:8000/api/docs

# Server status
http://localhost:8000/api/status
```

**HTTP Tool Usage Examples:**
```bash
# Health check via REST API
curl -X POST "http://localhost:8000/api/health-check" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://api.github.com", "timeout": 10.0}'

# Fetch data via REST API  
curl -X POST "http://localhost:8000/api/fetch-data" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://api.github.com/users/octocat", 
    "method": "GET",
    "headers": {"Accept": "application/json"}
  }'

# POST request with data
curl -X POST "http://localhost:8000/api/fetch-data" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://httpbin.org/post",
    "method": "POST", 
    "data": {"message": "Hello World"},
    "headers": {"Content-Type": "application/json"}
  }'
```

**JSON Response Format:**
All REST endpoints return structured JSON responses:
```json
{
  "success": true,
  "result": "Tool output here..."
}
```

**Error Response Format:**
```json
{
  "success": false,
  "error": "Error description here"
}
```

### Development/Testing
```bash
# Check dependencies are installed
/opt/homebrew/bin/python3.11 -m pip list | grep -E "(fastmcp|httpx)"

# Validate Python syntax and imports
/opt/homebrew/bin/python3.11 -m py_compile server.py

# Test MCP mode (expects MCP protocol messages via stdin)
/opt/homebrew/bin/python3.11 server.py

# Test HTTP mode (starts HTTP server for interactive testing)
/opt/homebrew/bin/python3.11 server.py --http --debug

# Quick health check test via HTTP mode
/opt/homebrew/bin/python3.11 server.py --http &
SERVER_PID=$!
sleep 2
curl -X POST "http://localhost:8000/api/health-check" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://httpbin.org/get"}'
kill $SERVER_PID

# Browser testing (open in browser)
# Start server: python3.11 server.py --http
# Visit: http://localhost:8000/  
# Visit: http://localhost:8000/api/docs
# Visit: http://localhost:8000/api/status
```

### Command Line Options
```bash
# View all available options
/opt/homebrew/bin/python3.11 server.py --help

Options:
  --http          Run as HTTP server instead of MCP stdio server
  --port PORT     Port number for HTTP server mode (default: 8000)
  --debug         Enable debug logging for detailed request/response info
```

## MCP Server Configuration

The server is configured in `config.json` for Claude Code integration:
```json
{
  "mcpServers": {
    "external-endpoint-server": {
      "command": "/opt/homebrew/bin/python3.11",
      "args": ["server.py"],
      "cwd": "/Users/thereisnocake/mcp-external-server"
    }
  }
}
```

## Server Architecture & File Structure

The server.py file (724 lines) implements a sophisticated dual-mode architecture with the following structure:

### **Core Configuration (Lines 1-56)**
- **Shebang**: `#!/usr/bin/env python3.11` - Enforces Python 3.11+ requirement
- **Module Docstring**: Comprehensive server documentation including usage examples
- **Imports**: FastMCP, httpx, pydantic, argparse, logging, and typing modules
- **Logging Setup**: stderr-based logging to avoid MCP stdio interference with detailed formatting
- **FastMCP Instance**: `mcp = FastMCP("external-endpoint-server")` - Core server instance
- **Constants**: DEFAULT_TIMEOUT (30.0s), MAX_RETRIES (3), DEFAULT_HTTP_PORT (8000)

### **MCP Resource Definition (Lines 58-72)**
```python
@mcp.resource("external://status")
async def server_status() -> str
```
- Provides server status via MCP resource endpoint `external://status`
- Returns current operational status for MCP clients

### **Core HTTP Engine (Lines 76-184)**
```python
async def make_http_request(url, method="GET", headers=None, data=None, params=None, timeout=30.0)
```
**The heart of the server** - handles all external HTTP operations:
- **httpx.AsyncClient**: Async HTTP client with timeout management
- **Comprehensive Error Handling**: Three-tier error handling (timeouts, request errors, unexpected exceptions)
- **Response Processing**: JSON parsing with graceful fallback to plain text
- **Extensive Logging**: Request/response logging with debug support
- **All HTTP Methods**: GET, POST, PUT, DELETE, PATCH support
- **Return Format**: Structured dict with status_code, headers, data, url, success flags

### **MCP Tools (Lines 188-344)**
**Primary Tools** exposed via MCP protocol:

#### `@mcp.tool() fetch_external_data()` (Lines 189-269)
- **Full-featured HTTP client** with comprehensive parameter support
- **Extensive Documentation**: 80+ lines of docstrings with examples
- **Parameters**: url, method, headers, data, params - all optional except url
- **Response**: Human-readable formatted string combining status and data

#### `@mcp.tool() health_check()` (Lines 274-343)  
- **Connectivity testing tool** with health status indicators (✅/❌)
- **Simplified Interface**: Only url and timeout parameters
- **Health Logic**: 2xx status codes = healthy, all others = unhealthy
- **Response**: Formatted health report with status, response time, errors

### **HTTP REST API Layer (Lines 350-551)**
**Custom REST endpoints** for browser/curl access using FastMCP's `@mcp.custom_route()`:

#### **Request Models (Lines 350-361)**
```python
class HealthCheckRequest(BaseModel)  # Line 350
class FetchDataRequest(BaseModel)    # Line 355
```
- Pydantic models for request validation and documentation

#### **REST Endpoints**:
- **`GET /` (Lines 363-394)**: Root endpoint with server information and API overview
- **`POST /api/health-check` (Lines 396-436)**: Health check REST wrapper
- **`POST /api/fetch-data` (Lines 438-478)**: Data fetching REST wrapper  
- **`GET /api/status` (Lines 480-502)**: Server status REST endpoint
- **`GET /api/docs` (Lines 504-551)**: Complete API documentation endpoint

**REST Design Pattern**:
1. Parse JSON request body using Pydantic models
2. Call core `make_http_request()` function directly (not MCP tool wrappers)
3. Format response consistently as `{"success": boolean, "result": string}`
4. Handle exceptions with structured error responses

### **Command Line Interface (Lines 554-646)**
#### `parse_arguments()` (Lines 554-619)
- **Comprehensive argparse setup** with detailed help text and examples
- **Arguments**: `--http`, `--port`, `--debug` flags
- **Rich Documentation**: Multi-line epilog with usage examples and endpoint descriptions

#### `configure_logging()` (Lines 621-645)  
- **Dynamic logging configuration** based on debug mode
- **Detailed Format**: Includes function names and line numbers for debugging
- **stderr Stream**: Prevents interference with MCP stdio communication

### **Server Entry Point (Lines 647-724)**
#### `main()` (Lines 647-705)
- **Mode Detection**: Determines MCP stdio vs HTTP mode from command line args
- **HTTP Mode**: Uses `asyncio.run()` with `mcp.run_http_async()` 
- **MCP Mode**: Direct `mcp.run()` call (synchronous, manages own event loop)
- **Error Handling**: Graceful shutdown on KeyboardInterrupt, structured error reporting
- **Extensive Logging**: Startup messages with server configuration details

#### **Runtime Checks (Lines 707-724)**
- **Python 3.11+ Enforcement**: Version checking with helpful error messages
- **Main Function Call**: Direct `main()` execution (not asyncio.run for MCP compatibility)

### **Dual-Mode Architecture Benefits**
- **Single Codebase**: Both MCP and HTTP modes share identical core HTTP logic
- **Consistent Behavior**: Same timeouts, error handling, and response processing
- **Development Flexibility**: HTTP mode enables browser testing and curl debugging
- **Production Ready**: MCP mode provides seamless Claude Code integration
- **Comprehensive Documentation**: Both inline code docs and API endpoint documentation

## Advanced Implementation Details

### **FastMCP Integration**
- **Core Framework**: Built on FastMCP 2.11.3 with MCP protocol 1.13.1 compatibility
- **Decorator Usage**: `@mcp.tool()`, `@mcp.resource()`, and `@mcp.custom_route()` for clean API definition
- **HTTP Server**: FastMCP's `run_http_async()` with Streamable-HTTP transport on configurable ports
- **Event Loop Management**: Careful async/sync separation - HTTP mode uses asyncio, MCP mode uses FastMCP's internal loop

### **HTTP Client Architecture** 
- **httpx AsyncClient**: Production-grade async HTTP client with connection pooling
- **Timeout Strategy**: Configurable per-request (30s fetch, 10s health check) with proper exception handling
- **Request Processing**: Method normalization, header management, JSON serialization, query parameter handling
- **Response Handling**: Automatic JSON parsing with text fallback, full header preservation, redirect tracking

### **Error Handling Hierarchy**
1. **httpx.TimeoutException**: Maps to HTTP 408 Request Timeout with custom error messages
2. **httpx.RequestError**: Network-level failures (DNS, connection refused) with detailed diagnostics  
3. **Exception**: Unexpected errors with full traceback logging and graceful recovery

### **Dual-Mode Server Design**
- **Mode Detection**: Command-line argument parsing with `argparse` and comprehensive help documentation
- **MCP Mode**: Direct stdio communication using FastMCP's built-in MCP protocol handler
- **HTTP Mode**: REST API server with custom endpoints using FastMCP's HTTP capabilities
- **Shared Core**: Both modes use identical `make_http_request()` function ensuring consistent behavior

### **REST API Implementation**
- **Endpoint Design**: RESTful `/api/*` namespace with semantic HTTP methods and status codes
- **Request Validation**: Pydantic models for type safety and automatic documentation generation
- **Response Format**: Consistent `{"success": bool, "result": str}` structure across all endpoints
- **Error Responses**: Structured error messages with appropriate HTTP status codes (400, 500)
- **Documentation**: Self-documenting API with `/api/docs` endpoint providing complete usage information

### **Development & Production Features**
- **Python 3.11+ Enforcement**: Runtime version checking with clear upgrade instructions
- **Comprehensive Logging**: Multi-level logging (INFO, DEBUG) with function-level tracing and timestamps
- **Command-Line Interface**: Rich argparse configuration with examples, usage patterns, and endpoint documentation
- **Process Management**: Graceful shutdown handling (SIGINT), proper exit codes, and cleanup procedures
- **Configuration Management**: Environment-aware settings with default values and override capabilities

### **Security & Reliability**  
- **Input Validation**: Pydantic models prevent malformed requests and injection attacks
- **Protocol Isolation**: MCP stdio and HTTP REST use separate communication channels
- **Resource Management**: Proper async context managers for HTTP client lifecycle
- **Error Isolation**: Exception boundaries prevent cascading failures between requests

### **Extensibility Design**
- **Modular Architecture**: Clear separation between HTTP engine, MCP tools, and REST endpoints  
- **Plugin Pattern**: FastMCP decorators enable easy addition of new tools and endpoints
- **Configuration Driven**: Command-line flags and constants enable runtime behavior modification
- **Documentation First**: Comprehensive docstrings and API documentation support future development