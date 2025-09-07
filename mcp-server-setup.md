# MCP External Endpoint Server Setup Guide

## Quick Setup Steps

### 1. Install Python 3.11+
```bash
brew install python@3.11
```

### 2. Create Project Directory
```bash
mkdir mcp-external-server && cd mcp-external-server
```

### 3. Create Dependencies File
Create `requirements.txt`:
```
mcp>=1.2.0
httpx>=0.25.0
pydantic>=2.0.0
```

### 4. Install Dependencies
```bash
/opt/homebrew/bin/python3.11 -m pip install -r requirements.txt
```

### 5. Create MCP Server
Create `server.py` with the external endpoint interface code (see complete file in project directory).

### 6. Add Server to Claude Code
```bash
claude mcp add external-endpoint-server -- /opt/homebrew/bin/python3.11 /path/to/your/mcp-external-server/server.py
```

### 7. Verify Connection
```bash
claude mcp list
```
Should show: `external-endpoint-server: ✓ Connected`

## Available Tools

- **fetch_external_data**: Make HTTP requests to external APIs
- **health_check**: Test endpoint connectivity

## Usage
Ask Claude to:
- "Fetch data from https://api.example.com/users"
- "Check if https://api.github.com is reachable"
- "Post this JSON data to my API endpoint"

## Files Created
- `server.py` - Main MCP server implementation
- `requirements.txt` - Python dependencies
- `config.json` - Server configuration (optional)