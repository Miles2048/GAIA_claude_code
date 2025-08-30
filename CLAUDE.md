# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a GAIA Agent system - a multimodal AI agent framework that uses MCP (Model Context Protocol) servers to provide advanced capabilities for solving complex questions and tasks. The agent connects to multiple specialized MCP servers for vision, search, reading, reasoning, and Python code execution.

## Architecture

### Core Components

1. **Main Agent** (`gaia_agent.py`): Orchestrates the interaction between user queries and MCP servers using the Claude Code SDK. Key features:
   - Configures and manages 5 MCP servers (vision, searching, reading, reasoning, python)
   - Uses a single-tool-per-step strategy for systematic problem solving
   - Manages allowed tools and system prompts for controlled execution

2. **MCP Servers** (`mcp_servers/`): Specialized servers that provide different capabilities:
   - **vision_mcp_server.py**: Image/video analysis using Gemini, Claude, or OpenAI vision APIs
   - **searching_mcp_server.py**: Web search, Wikipedia, archive search, web scraping via Perplexity
   - **reading_mcp_server.py**: PDF and text Q&A using Anthropic/Gemini
   - **reasoning_mcp_server.py**: Complex reasoning tasks using Claude/OpenAI
   - **python_server.py**: Safe Python code execution using E2B sandboxes

3. **Batch Processing** (`batch_solve_questions.py`): Processes GAIA benchmark questions in batch mode, extracting final answers using GPT-4

4. **Verification** (`verify_reference_agent.py`): Validates agent responses against reference answers

## Common Development Commands

```bash
# Install dependencies (using uv package manager)
uv sync

# Run the main GAIA agent interactively
uv run python gaia_agent.py

# Run with a specific question
uv run python gaia_agent.py "Your question here" --max-turns 50

# Run individual MCP servers (for testing)
uv run python run_vision_server.py
uv run python run_searching_server.py
uv run python run_reading_server.py
uv run python run_reasoning_server.py

# Batch process questions
uv run python batch_solve_questions.py

# Verify reference answers
uv run python verify_reference_agent.py

# Reset model answers in data files
uv run python reset_model_answer.py
```

## Environment Setup

Required environment variables (set in `.env` file):
- `ANTHROPIC_API_KEY`: For Claude vision and reasoning
- `GEMINI_API_KEY`: For Gemini vision and reading
- `OPENROUTER_API_KEY`: For OpenAI models via OpenRouter
- `SERPER_API_KEY`: For web search
- `JINA_API_KEY`: For web scraping
- `PERPLEXITY_API_KEY`: For Perplexity search
- `FIRECRAWL_API_KEY`: For advanced web scraping
- `E2B_API_KEY`: For Python sandbox execution

## Key Design Patterns

1. **Single Tool Per Step**: The agent is designed to use exactly one tool per response to maintain clarity and control
2. **MCP Server Architecture**: Each capability is isolated in its own MCP server for modularity
3. **Async Processing**: All agent operations use asyncio for efficient concurrent processing
4. **Comprehensive Error Handling**: Each MCP server includes retry logic and detailed error reporting