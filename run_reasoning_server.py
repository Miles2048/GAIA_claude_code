#!/usr/bin/env python3
"""
Launcher script for the Reasoning MCP Server.
Handles complex mathematical problems, puzzles, riddles, and IQ test questions.
"""

import sys
import os

# Add the mcp_servers directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'mcp_servers'))

# Import and run the reasoning MCP server
if __name__ == "__main__":
    from reasoning_mcp_server import mcp
    mcp.run(transport="stdio")