#!/usr/bin/env python3
"""Launcher script for searching MCP server."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp_servers.searching_mcp_server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")