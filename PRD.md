# Product Requirements Document: MCP External Endpoint Server

## Product Overview
Dual-mode MCP server enabling external API interactions for Claude Code with standalone HTTP REST API capabilities.

## Core Value Proposition
- **Claude Code Integration**: Native MCP protocol support for seamless AI assistant API interactions
- **Development Flexibility**: HTTP REST API mode for testing, debugging, and direct network access
- **Universal HTTP Client**: Comprehensive support for all major HTTP methods and API patterns

## Target Users
- **Primary**: Claude Code users requiring external API connectivity
- **Secondary**: Developers needing a lightweight HTTP proxy/testing server

## Key Features

### Core Tools
- **`fetch_external_data`**: Full-featured HTTP client (GET, POST, PUT, DELETE, PATCH)
  - Headers, query parameters, JSON payloads
  - 30s timeout, comprehensive error handling
- **`health_check`**: Connectivity testing with status indicators (✅/❌)
  - 10s timeout, boolean health status

### Operational Modes
- **MCP Mode (Default)**: stdio integration with Claude Code via `config.json`
- **HTTP Mode**: Standalone REST server on configurable port (default 8000)

### HTTP REST API Endpoints
- `POST /api/health-check`: Health check tool
- `POST /api/fetch-data`: Data fetching tool  
- `GET /api/status`: Server status
- `GET /api/docs`: API documentation
- `GET /`: Server information

## Technical Requirements
- **Python**: 3.11+ (enforced at runtime)
- **Dependencies**: FastMCP 2.11.3, httpx, pydantic
- **Architecture**: Single-file implementation (724 lines)
- **Logging**: stderr-based to avoid MCP protocol interference

## Success Metrics
- Successful MCP integration with Claude Code
- HTTP mode accessibility via browser/curl
- Error-free external API interactions
- <30s response times for fetch operations
- <10s response times for health checks

## Deployment
- **MCP**: Configured via Claude Code's `config.json`
- **HTTP**: Command-line deployment with `--http --port <PORT>`
- **Development**: Debug mode with `--debug` flag

## Constraints
- Single-threaded MCP protocol compliance
- No persistent storage (stateless operations)
- External network dependency for all operations