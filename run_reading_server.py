#!/usr/bin/env python3
"""Launcher script for reading MCP server."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp_servers.reading_mcp_server_gemini import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")