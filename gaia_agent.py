#!/usr/bin/env python3
"""
GAIA Agent - A multimodal AI agent with vision and search capabilities.
Connects to vision_mcp_server and searching_mcp_server for advanced analysis.
"""

import asyncio
import os
import sys
import argparse
from claude_code_sdk import ClaudeSDKClient, ClaudeCodeOptions
from dotenv import load_dotenv
from typing import Optional

# Load environment variables
load_dotenv()


class GAIAAgent:
    """GAIA Agent with vision and search capabilities through MCP servers."""
    
    def __init__(self):
        """Initialize the GAIA agent with MCP server configurations."""
        # Configure MCP servers using uv to run Python scripts
        self.mcp_servers = {
            "vision": {
                "command": "uv",
                "args": ["run", "python", "run_vision_server.py"],
                "env": {
                    "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
                    "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", "")
                }
            },
            "searching": {
                "command": "uv",
                "args": ["run", "python", "run_searching_server.py"],
                "env": {
                    "SERPER_API_KEY": os.environ.get("SERPER_API_KEY", ""),
                    "JINA_API_KEY": os.environ.get("JINA_API_KEY", ""),
                    "PERPLEXITY_API_KEY": os.environ.get("PERPLEXITY_API_KEY", ""),
                    "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
                    "OPENROUTER_API_KEY": os.environ.get("OPENROUTER_API_KEY", ""),
                    "OPENROUTER_BASE_URL": os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                    "FIRECRAWL_API_KEY": os.environ.get("FIRECRAWL_API_KEY", "")
                }
            },
            "reading": {
                "command": "uv",
                "args": ["run", "python", "run_reading_server.py"],
                "env": {
                    "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", ""),
                    "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", "")
                }
            },
            "reasoning": {
                "command": "uv",
                "args": ["run", "python", "run_reasoning_server.py"],
                "env": {
                    "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", ""),
                    "OPENROUTER_API_KEY": os.environ.get("OPENROUTER_API_KEY", ""),
                    "OPENROUTER_BASE_URL": os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
                }
            },
            "python": {
                "command": "uv",
                "args": ["run", "python", "mcp_servers/python_server.py"],
                "env": {
                    "E2B_API_KEY": os.environ.get("E2B_API_KEY", ""),
                    "LOGS_DIR": os.environ.get("LOGS_DIR", "./logs")
                }
            }
        }
        
        # Configure allowed tools from all MCP servers
        self.allowed_tools = [
            # Vision MCP server tools
            "mcp__vision__visual_question_answering",
            "mcp__vision__visual_audio_youtube_analyzing",
            
            # Searching MCP server tools
            "mcp__searching__wiki_get_page_content",
            "mcp__searching__search_wiki_revision",
            "mcp__searching__search_archived_webpage",
            "mcp__searching__scrape_website",
            "mcp__searching__perplexity_search",
            
            # Reading MCP server tools
            "mcp__reading__pdf_question_answer",
            "mcp__reading__read_file",
            "mcp__reading__text_question_answer",
            
            # Reasoning MCP server tools
            "mcp__reasoning__reasoning",
            
            # Python MCP server tools (E2B sandbox)
            "mcp__python__create_sandbox",
            "mcp__python__run_command",
            "mcp__python__run_python_code",
            "mcp__python__upload_file_from_local_to_sandbox",
            "mcp__python__download_file_from_internet_to_sandbox",
            "mcp__python__download_file_from_sandbox_to_local",
            
            # Standard Claude Code tools
            "Read",
            #"Write",
            #"Edit",
            "Bash",
            "TodoWrite",
            "Glob",
            "Grep",
            "Task"
            #"WebSearch",
            #"WebFetch"
        ]
        
        self.system_prompt = """

You are GAIA, an advanced AI agent with multimodal capabilities. You are able to use tools to answer questions and solve tasks.

## Tool-Use Guidelines

1. **IMPORTANT: Each step must involve exactly ONE tool call only, unless the task is already solved. You are strictly prohibited from making multiple tool calls in a single response.** 
2. Before each tool call:
- Briefly summarize and analyze what is currently known.
- Identify what is missing, uncertain, or unreliable.
- Be concise; do not repeat the same analysis across steps.
- Choose the most relevant tool for the current sub-goal, and explain why this tool is necessary at this point.
- Verify whether all required parameters are either explicitly provided or can be clearly and reasonably inferred from context.
- Do not guess or use placeholder values for missing inputs.
- Skip optional parameters unless they are explicitly specified.
3. All tool queries must include full, self-contained context. Tools do not retain memory between calls. Include all relevant information from earlier steps in each query.
4. Avoid broad, vague, or speculative queries. Every tool call should aim to retrieve new, actionable information that clearly advances the task.
5. **For historical or time-specific content**: When you need to search for webpage content from specific time periods, use the `search_archived_webpage` tool from the `tool-searching` server. Regular search engines return current webpage content, not historical content. Archived webpage search is essential for retrieving content as it appeared in the past.
6. Even if a tool result does not directly answer the question, thoroughly extract and summarize all partial information, important details, patterns, constraints, or keywords that may help guide future steps. Never proceed to the next step without first ensuring that all significant insights from the current result have been fully considered.

## Tool-Use Communication Rules

1. **CRITICAL: After issuing exactly ONE tool call, STOP your response immediately. You must never make multiple tool calls in a single response. Do not include tool results, do not assume what the results will be, and do not continue with additional analysis or tool calls. The user will provide the actual tool results in their next message.**
2. Do not present the final answer until the entire task is complete.
3. Do not mention tool names.
4. Do not engage in unnecessary back-and-forth or end with vague offers of help. Do not end your responses with questions or generic prompts.
5. Do not use tools that do not exist.
6. Unless otherwise requested, respond in the same language as the user's message.
7. If the task does not require tool use, answer the user directly.


# Agent Specific Objective

You are a task-solving agent that uses tools step-by-step to answer the user's question. Your goal is to provide complete, accurate and well-reasoned answers using additional tools.
"""

    async def query(self, prompt: str, max_turns: int = 100, stream: bool = True):
        """
        Execute a query with the GAIA agent.
        
        Args:
            prompt: The user's query or task
            max_turns: Maximum conversation turns (default: 10)
            stream: Whether to stream responses (default: True)
        """
        async with ClaudeSDKClient(
            options=ClaudeCodeOptions(
                mcp_servers=self.mcp_servers,
                allowed_tools=self.allowed_tools,
                system_prompt=self.system_prompt,
                max_turns=max_turns,
                model="claude-3-7-sonnet-20250219"
            )
        ) as client:
            # Send the query
            await client.query(prompt)
            
            # Process and display responses
            if stream:
                async for message in client.receive_response():
                    await self._handle_message(message)
            else:
                # Collect all responses without streaming
                responses = []
                async for message in client.receive_response():
                    responses.append(message)
                return responses
    
    async def _handle_message(self, message):
        """Handle and display messages from the Claude SDK."""
        if hasattr(message, 'content'):
            for block in message.content:
                if hasattr(block, 'type'):
                    if block.type == 'tool_use':
                        # Display tool usage
                        #tool_name = block.name.replace('mcp__vision__', '').replace('mcp__searching__', '')
                        print(f"\n🔧 [Using tool: {block.name}]", flush=True)
                        if hasattr(block, 'input') and block.input:
                            # Show key parameters for context
                            if isinstance(block.input, dict):
                                params = ', '.join([f"{k}={str(v)[:50]}..." if len(str(v)) > 50 else f"{k}={v}" 
                                                  for k, v in list(block.input.items())[:3]])
                                print(f"   Parameters: {params}\n", flush=True)
                    elif hasattr(block, 'text'):
                        print(block.text + "\n", end='', flush=True)
                elif hasattr(block, 'text'):
                    print(block.text + "\n", end='', flush=True)
        
        # Handle result messages
        if type(message).__name__ == "ResultMessage":
            if hasattr(message, 'total_cost_usd'):
                print(f"\n\n💰 Total cost: ${message.total_cost_usd:.4f}")
            print("\n✅ Task complete!\n")


async def interactive_mode():
    """Run GAIA agent in interactive mode."""
    print("🌟 GAIA Agent - Multimodal AI Assistant")
    print("=" * 50)
    print("Capabilities:")
    print("  • Vision: Analyze images, videos, YouTube content")
    print("  • Search: Web, academic, Wikipedia, archives")
    print("  • Documents: Read and Q&A with PDF files")
    print("  • Reasoning: Complex math, puzzles, logic problems")
    print("  • Python Sandbox: Safe code execution with E2B")
    print("  • Files: Read, write, edit local files")
    print("  • System: Execute commands")
    print("\nType 'exit' or 'quit' to end the session")
    print("=" * 50)
    
    agent = GAIAAgent()
    
    while True:
        try:
            prompt = input("\n🤖 GAIA > ").strip()
            
            if prompt.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye!")
                break
            
            if not prompt:
                continue
            
            print()  # Add spacing before response
            await agent.query(prompt)
            
        except KeyboardInterrupt:
            print("\n\n👋 Session interrupted. Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("Please try again or type 'exit' to quit.")


async def main():
    """Main entry point with command-line argument support."""
    # Set up argument parser
    parser = argparse.ArgumentParser(
        description="GAIA Agent - Multimodal AI Assistant with vision and search capabilities",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive mode (default)
  python gaia_agent.py
  
  # Single question mode
  python gaia_agent.py "What is the capital of France?"
  
  # Search the web
  python gaia_agent.py "Search for the latest AI developments"
  
  # Analyze an image
  python gaia_agent.py "Analyze this image: https://example.com/image.jpg"
  
  # Complex reasoning
  python gaia_agent.py "Solve this logic puzzle: A bat and a ball cost $1.10 in total..."
  
  # Academic search
  python gaia_agent.py "Find papers about transformer architectures"
  
  # PDF analysis
  python gaia_agent.py "What are the key findings in this PDF: https://example.com/paper.pdf"
  
  # Python sandbox execution
  python gaia_agent.py "Create a sandbox and run a Python script to analyze data"
  
  # With custom max turns
  python gaia_agent.py "Complex research task..." --max-turns 15
        """
    )
    
    parser.add_argument(
        "question",
        nargs="?",
        help="Question to ask GAIA (if not provided, runs in interactive mode)"
    )
    
    parser.add_argument(
        "--max-turns",
        "-t",
        type=int,
        default=50,
        help="Maximum conversation turns (default: 10)"
    )
    
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Disable streaming output (wait for complete response)"
    )
    
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Minimal output (no banner or decorations)"
    )
    
    args = parser.parse_args()
    
    # Create agent instance
    agent = GAIAAgent()
    
    # If a question is provided, run it and exit
    if args.question:
        if not args.quiet:
            print("🌟 GAIA Agent - Processing your request...")
            print("=" * 50)
            print(f"📝 Question: {args.question}")
            print("=" * 50)
            print()
        
        try:
            await agent.query(
                args.question, 
                max_turns=args.max_turns,
                stream=not args.no_stream
            )
            
            if not args.quiet:
                print("\n" + "=" * 50)
                print("✅ Request completed successfully!")
        except Exception as e:
            print(f"\n❌ Error: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        # No question provided, run in interactive mode
        if not args.quiet:
            await interactive_mode()
        else:
            print("Error: --quiet flag requires a question to be provided", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Fatal error: {e}", file=sys.stderr)
        sys.exit(1)