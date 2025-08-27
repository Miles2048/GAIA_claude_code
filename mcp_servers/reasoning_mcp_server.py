import os
import time
import logging

from anthropic import Anthropic
from fastmcp import FastMCP
from openai import OpenAI
import asyncio

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('mcp_logs/reasoning_mcp_server.log')
    ]
)
logger = logging.getLogger('reasoning_mcp_server')

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.environ.get(
    "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
)

# Initialize FastMCP server
mcp = FastMCP("reasoning-mcp-server")


@mcp.tool()
async def reasoning(question: str) -> str:
    """You can use this tool use solve hard math problem, puzzle, riddle and IQ test question that requries a lot of chain of thought efforts.
    DO NOT use this tool for simple and obvious question.

    Args:
        question: The complex question or problem requiring step-by-step reasoning. Should include all relevant information needed to solve the problem..

    Returns:
        The answer to the question.
    """
    logger.info(f"🧠 Reasoning tool called - Question: {question[:100]}...")
    start_time = time.time()
    
    messages_for_llm = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": question,
                }
            ],
        }
    ]

    if OPENROUTER_API_KEY:
        logger.info("🔗 Using OpenRouter API for reasoning with Claude Sonnet Thinking")
    else:
        if not ANTHROPIC_API_KEY:
            logger.error("❌ No API keys configured")
            return "[ERROR]: No API keys configured. Please set either OPENROUTER_API_KEY or ANTHROPIC_API_KEY."
        logger.info("🤖 Using Anthropic API for reasoning with Claude Sonnet thinking mode")

    if not ANTHROPIC_API_KEY:
        max_retries = 5
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(f"🔗 OpenRouter API attempt {attempt}/{max_retries}")
                client = OpenAI(
                    api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL
                )
                logger.info("📡 Sending reasoning request to Claude Sonnet Thinking via OpenRouter...")
                response = client.chat.completions.create(
                    model="anthropic/claude-4-1-opus",
                    messages=messages_for_llm,
                    extra_body={},
                )
                content = response.choices[0].message.content

                # Check if content is empty and retry if so
                if content and content.strip():
                    elapsed_time = time.time() - start_time
                    logger.info(f"✅ OpenRouter reasoning completed in {elapsed_time:.2f}s - Length: {len(content)} chars")
                    return content
                else:
                    logger.warning(f"⚠️ OpenRouter returned empty response on attempt {attempt}")
                    if attempt >= max_retries:
                        elapsed_time = time.time() - start_time
                        logger.error(f"❌ OpenRouter reasoning failed after {max_retries} retries in {elapsed_time:.2f}s: Empty response")
                        return f"Reasoning (OpenRouter Client) failed after {max_retries} retries: Empty response received\n"
                    wait_time = 5 * (2**attempt)
                    logger.info(f"⏳ Waiting {wait_time}s before retry...")
                    await asyncio.sleep(wait_time)
                    continue

            except Exception as e:
                logger.error(f"❌ OpenRouter API error on attempt {attempt}: {e}")
                if attempt >= max_retries:
                    elapsed_time = time.time() - start_time
                    logger.error(f"❌ OpenRouter reasoning failed after {max_retries} retries in {elapsed_time:.2f}s")
                    return f"Reasoning (OpenRouter Client) failed after {max_retries} retries: {e}\n"
                wait_time = 5 * (2**attempt)
                logger.info(f"⏳ Waiting {wait_time}s before retry...")
                await asyncio.sleep(wait_time)
    else:
        max_retries = 5
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(f"🤖 Anthropic API attempt {attempt}/{max_retries}")
                client = Anthropic(
                    api_key=ANTHROPIC_API_KEY,timeout=1200
                    
                )
                logger.info("💭 Sending reasoning request to Claude Sonnet with thinking mode...")
                response = client.messages.create(
                    model="claude-opus-4-1-20250805",
                    max_tokens=21000,
                    thinking={
                        "type": "enabled",
                        "budget_tokens": 19000,
                    },
                    messages=messages_for_llm
                )
                if hasattr(response, 'content'):
                    content_blocks = [b for b in response.content if b.type == "text"]
                    content = "\n".join([b.text for b in content_blocks])

                # Check if content is empty and retry if so
                if content and content.strip():
                    elapsed_time = time.time() - start_time
                    logger.info(f"✅ Anthropic reasoning completed in {elapsed_time:.2f}s - Length: {len(content)} chars")
                    return content
                else:
                    logger.warning(f"⚠️ Anthropic returned empty response on attempt {attempt}")
                    if attempt >= max_retries:
                        elapsed_time = time.time() - start_time
                        logger.error(f"❌ Anthropic reasoning failed after {max_retries} retries in {elapsed_time:.2f}s: Empty response")
                        return f"[ERROR]: Reasoning (Anthropic Client) failed after {max_retries} retries: Empty response received\n"
                    wait_time = 5 * (2**attempt)
                    logger.info(f"⏳ Waiting {wait_time}s before retry...")
                    await asyncio.sleep(wait_time)
                    continue

            except Exception as e:
                logger.error(f"❌ Anthropic API error on attempt {attempt}: {e}")
                if attempt >= max_retries:
                    elapsed_time = time.time() - start_time
                    logger.error(f"❌ Anthropic reasoning failed after {max_retries} retries in {elapsed_time:.2f}s")
                    return f"[ERROR]: Reasoning (Anthropic Client) failed after {max_retries} retries: {e}\n"
                wait_time = 5 * (2**attempt)
                logger.info(f"⏳ Waiting {wait_time}s before retry...")
                await asyncio.sleep(wait_time)


if __name__ == "__main__":
    mcp.run(transport="stdio")
