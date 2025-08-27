import argparse
import os
import tempfile
import aiohttp
import atexit
import base64
import anthropic
from typing import Optional
import io
import time
import logging
from PyPDF2 import PdfReader

from fastmcp import FastMCP
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import asyncio
from .utils.smart_request import smart_request

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('mcp_logs/reading_mcp_server.log')
    ]
)
logger = logging.getLogger('reading_mcp_server')

# Initialize FastMCP server
mcp = FastMCP("reading-mcp-server")

# Initialize Anthropic client
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
if ANTHROPIC_API_KEY:
    anthropic_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
else:
    anthropic_client = None

# PDF processing limits
MAX_PDF_SIZE_BYTES = 32 * 1024 * 1024  # 32 MB
MAX_PDF_PAGES = 100


async def get_pdf_info(pdf_data: bytes) -> tuple[int, int]:
    """
    Get PDF file size and page count.
    
    Args:
        pdf_data: Raw PDF data as bytes
        
    Returns:
        Tuple of (file_size_bytes, page_count)
    """
    try:
        file_size = len(pdf_data)
        
        # Create PDF reader from bytes
        pdf_stream = io.BytesIO(pdf_data)
        pdf_reader = PdfReader(pdf_stream)
        page_count = len(pdf_reader.pages)
        
        return file_size, page_count
    except Exception as e:
        # If we can't read the PDF, assume it's large to be safe
        return len(pdf_data), 999


async def process_with_markitdown(pdf_path: str) -> str:
    """
    Process PDF with markitdown-mcp server to convert to markdown.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Markdown content or error message
    """
    try:
        tool_name = "convert_to_markdown"
        arguments = {"uri": f"file:{pdf_path}"}
        
        server_params = StdioServerParameters(
            command="markitdown-mcp",
        )
        
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write, sampling_callback=None) as session:
                await session.initialize()
                tool_result = await session.call_tool(tool_name, arguments=arguments)
                result_content = tool_result.content[-1].text if tool_result.content else ""
                
                if not result_content.strip():
                    return "[ERROR]: No content extracted from PDF using markitdown-mcp"
                
                return result_content
                
    except Exception as e:
        return f"[ERROR]: Failed to process PDF with markitdown-mcp: {str(e)}"


async def ask_claude_about_text(text_content: str, question: str, model: str, max_tokens: int) -> str:
    """
    Ask Claude a question about text content.
    
    Args:
        text_content: The text content to ask about
        question: The question to ask
        model: Claude model to use
        max_tokens: Maximum tokens in response
        
    Returns:
        Claude's response
    """
    try:
        message = anthropic_client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=0.7,
            messages=[
                {
    "role": "user",
    "content": f"""Based on the following document content, please answer this question: {question}

    try to answer the question based on the text content,
    if the question is related to image in the document, you should try to answer the question around the image
    be confident about your answer , don't hesitate.
    Document content:
    {text_content}"""
                    }
                ],
        )
        
        # Extract text content from response
        result = ""
        for content_block in message.content:
            if hasattr(content_block, 'text'):
                result += content_block.text
        
        return result if result else "[ERROR]: No response received from Claude."
        
    except Exception as e:
        return f"[ERROR]: Failed to get response from Claude: {str(e)}"


@mcp.tool()
async def pdf_question_answer(uri: str, question: str, model: str = "claude-sonnet-4-20250514", max_tokens: int = 4096) -> str:
    """
    Read a PDF file from a URL or local file path and answer a question about its content.
    
    For remote URLs: Downloads PDF first, checks size and page count. 
    - If size < 32MB and pages < 100: Sends directly to Claude's PDF API
    - Otherwise: Converts to markdown using markitdown-mcp first, then asks Claude
    
    Args:
        uri: The URL or local file path to the PDF. Can be:
            - HTTP/HTTPS URL (e.g., "https://example.com/document.pdf")
            - Local file path (e.g., "/path/to/document.pdf" or "document.pdf")
        question: The question to ask about the PDF content
        model: Claude model to use (default: claude-opus-4-1-20250805)
        max_tokens: Maximum tokens in response (default: 4096)
    
    Returns:
        str: Claude's answer to the question about the PDF content
    """
    logger.info(f"📄 PDF Q&A tool called - URI: {uri[:80]}..., Question: {question[:100]}..., Model: {model}")
    start_time = time.time()
    
    # Check if Anthropic client is available
    if not anthropic_client:
        logger.error("❌ ANTHROPIC_API_KEY not configured")
        return "[ERROR]: ANTHROPIC_API_KEY is not set. Please set it in your environment variables to use PDF question answering."
    
    # Validate inputs
    if not uri or not uri.strip():
        logger.error("❌ Empty URI provided")
        return "[ERROR]: URI parameter is required and cannot be empty."
    
    if not question or not question.strip():
        logger.error("❌ Empty question provided")
        return "[ERROR]: Question parameter is required and cannot be empty."
    
    temp_file_path = None
    
    try:
        # Determine if URI is a URL or local file
        is_url = uri.lower().startswith(("http://", "https://"))
        logger.info(f"📍 URI type: {'URL' if is_url else 'Local file'}")
        
        if is_url:
            # Download PDF from URL first
            try:
                logger.info("📥 Starting PDF download from URL...")
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(uri, headers=headers) as response:
                        response.raise_for_status()
                        pdf_data = await response.read()
                
                logger.info(f"✅ PDF downloaded - Size: {len(pdf_data)} bytes")
                
                # Create temporary file
                suffix = ".pdf"
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                temp_file.write(pdf_data)
                temp_file.flush()
                temp_file.close()
                temp_file_path = temp_file.name
                
                logger.info(f"💾 Created temporary file: {temp_file_path}")
                
                # Ensure cleanup
                def _cleanup_tempfile(path):
                    try:
                        os.remove(path)
                    except Exception:
                        pass
                atexit.register(_cleanup_tempfile, temp_file_path)
                
                # Get PDF info
                logger.info("🔍 Analyzing PDF size and page count...")
                file_size, page_count = await get_pdf_info(pdf_data)
                
                logger.info(f"📊 PDF Analysis - Size: {file_size/1024/1024:.2f}MB, Pages: {page_count}")
                print(f"[INFO]: Downloaded PDF - Size: {file_size/1024/1024:.2f}MB, Pages: {page_count}")
                
                # Check if we can send directly to Claude
                if file_size <= MAX_PDF_SIZE_BYTES and page_count <= MAX_PDF_PAGES:
                    logger.info("✅ PDF meets size/page limits for direct Claude processing")
                    print("[INFO]: PDF meets size/page limits, sending directly to Claude")
                    
                    # Try Claude's direct PDF processing first
                    try:
                        logger.info("🔄 Encoding PDF to base64...")
                        pdf_base64 = base64.standard_b64encode(pdf_data).decode("utf-8")
                        logger.info(f"📝 Base64 encoded - Length: {len(pdf_base64)} chars")
                        
                        logger.info("🤖 Sending PDF directly to Claude API...")
                        message = anthropic_client.messages.create(
                            model=model,
                            max_tokens=max_tokens,
                            messages=[
                                {
                                    "role": "user",
                                    "content": [
                                        {
                                            "type": "document",
                                            "source": {
                                                "type": "base64",
                                                "media_type": "application/pdf",
                                                "data": pdf_base64
                                            }
                                        },
                                        {
                                            "type": "text",
                                            "text": question
                                        }
                                    ]
                                }
                            ],
                        )
                        
                        # Extract text content from response
                        result = ""
                        for content_block in message.content:
                            if hasattr(content_block, 'text'):
                                result += content_block.text
                        
                        elapsed_time = time.time() - start_time
                        logger.info(f"✅ Direct Claude PDF processing completed in {elapsed_time:.2f}s - Length: {len(result)} chars")
                        return result if result else "[ERROR]: No response received from Claude."
                    
                    except Exception as claude_error:
                        logger.warning(f"⚠️ Direct Claude processing failed, falling back to markitdown: {claude_error}")
                        print(f"[INFO]: Direct Claude processing failed, trying markitdown: {claude_error}")
                        # Fall through to markitdown processing
                else:
                    logger.info("⚠️ PDF exceeds size/page limits, using markitdown conversion")
                    print("[INFO]: PDF exceeds size/page limits, using markitdown conversion")
                
                # Use markitdown for large PDFs or if direct processing failed
                logger.info("🔄 Converting PDF to markdown using markitdown-mcp...")
                markdown_content = await process_with_markitdown(temp_file_path)
                
                if "[ERROR]" in markdown_content:
                    logger.error("❌ Markitdown conversion failed")
                    return markdown_content
                
                logger.info(f"✅ Markdown conversion completed - Length: {len(markdown_content)} chars")
                
                # Ask Claude about the markdown content
                logger.info("🤖 Sending markdown content to Claude for Q&A...")
                result = await ask_claude_about_text(markdown_content, question, model, max_tokens)
                
                elapsed_time = time.time() - start_time
                logger.info(f"✅ PDF Q&A via markdown completed in {elapsed_time:.2f}s - Length: {len(result)} chars")
                logger.info(f"💬 Claude response:\n{result}")
                return f"[INFO]: Processed large PDF via markdown conversion.\n\n{result}"
                
            except Exception as download_error:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ PDF download/processing failed in {elapsed_time:.2f}s: {download_error}")
                return f"[ERROR]: Failed to download or process PDF from URL: {str(download_error)}"
        
        else:
            # Handle local file
            logger.info("📁 Processing local PDF file...")
            
            # Normalize file path
            if not os.path.isabs(uri):
                uri = os.path.abspath(uri)
                logger.info(f"🔄 Normalized file path: {uri}")
            
            # Check if file exists
            if not os.path.exists(uri):
                logger.error(f"❌ Local file not found: {uri}")
                return f"[ERROR]: File not found: {uri}"
            
            # Check if it's a PDF file
            if not uri.lower().endswith('.pdf'):
                logger.warning(f"⚠️ File may not be a PDF: {uri}")
                return f"[WARNING]: File may not be a PDF (no .pdf extension): {uri}. Attempting to process anyway..."
            
            try:
                # Read the local PDF file
                logger.info(f"📖 Reading local PDF file: {uri}")
                with open(uri, "rb") as f:
                    pdf_data = f.read()
                
                logger.info(f"✅ PDF file read - Size: {len(pdf_data)} bytes")
                
                # Get PDF info
                logger.info("🔍 Analyzing local PDF size and page count...")
                file_size, page_count = await get_pdf_info(pdf_data)
                
                logger.info(f"📊 Local PDF Analysis - Size: {file_size/1024/1024:.2f}MB, Pages: {page_count}")
                print(f"[INFO]: Local PDF - Size: {file_size/1024/1024:.2f}MB, Pages: {page_count}")
                
                # Check if we can send directly to Claude
                if file_size <= MAX_PDF_SIZE_BYTES and page_count <= MAX_PDF_PAGES:
                    print("[INFO]: PDF meets size/page limits, sending directly to Claude")
                    
                    try:
                        pdf_base64 = base64.standard_b64encode(pdf_data).decode("utf-8")
                        
                        message = anthropic_client.messages.create(
                            model=model,
                            max_tokens=max_tokens,
                            messages=[
                                {
                                    "role": "user",
                                    "content": [
                                        {
                                            "type": "document",
                                            "source": {
                                                "type": "base64",
                                                "media_type": "application/pdf",
                                                "data": pdf_base64
                                            }
                                        },
                                        {
                                            "type": "text",
                                            "text": question
                                        }
                                    ]
                                }
                            ],
                        )
                        
                        # Extract text content from response
                        result = ""
                        for content_block in message.content:
                            if hasattr(content_block, 'text'):
                                result += content_block.text
                        
                        return result if result else "[ERROR]: No response received from Claude."
                    
                    except Exception as claude_error:
                        print(f"[INFO]: Direct Claude processing failed, trying markitdown: {claude_error}")
                        # Fall through to markitdown processing
                else:
                    print("[INFO]: PDF exceeds size/page limits, using markitdown conversion")
                
                # Use markitdown for large PDFs or if direct processing failed
                markdown_content = await process_with_markitdown(uri)
                
                if "[ERROR]" in markdown_content:
                    return markdown_content
                
                # Ask Claude about the markdown content
                result = await ask_claude_about_text(markdown_content, question, model, max_tokens)
                return f"[INFO]: Processed large PDF via markdown conversion.\n\n{result}"
                
            except FileNotFoundError:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ File not found in {elapsed_time:.2f}s: {uri}")
                return f"[ERROR]: Cannot read file: {uri}. File not found."
            except PermissionError:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ Permission denied in {elapsed_time:.2f}s: {uri}")
                return f"[ERROR]: Cannot read file: {uri}. Permission denied."
            except Exception as file_error:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ Local PDF processing failed in {elapsed_time:.2f}s: {file_error}")
                return f"[ERROR]: Failed to process local PDF file: {str(file_error)}"
    
    except anthropic.APIError as api_error:
        elapsed_time = time.time() - start_time
        # Handle specific Anthropic API errors
        if "rate_limit" in str(api_error).lower():
            logger.error(f"❌ Rate limit exceeded in {elapsed_time:.2f}s: {api_error}")
            return f"[ERROR]: Rate limit exceeded. Please try again later. Details: {str(api_error)}"
        elif "invalid_api_key" in str(api_error).lower():
            logger.error(f"❌ Invalid API key in {elapsed_time:.2f}s")
            return f"[ERROR]: Invalid API key. Please check your ANTHROPIC_API_KEY environment variable."
        elif "model_not_found" in str(api_error).lower():
            logger.error(f"❌ Model not found in {elapsed_time:.2f}s: {model}")
            return f"[ERROR]: Model '{model}' not found. Please use a valid Claude model like 'claude-opus-4-1-20250805'."
        else:
            logger.error(f"❌ Anthropic API error in {elapsed_time:.2f}s: {api_error}")
            return f"[ERROR]: Anthropic API error: {str(api_error)}"
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"❌ Unexpected error in PDF Q&A in {elapsed_time:.2f}s: {e}")
        return f"[ERROR]: Unexpected error in pdf_question_answer: {str(e)}"
    
    finally:
        # Clean up temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                logger.info(f"🧹 Cleaning up temporary file: {temp_file_path}")
                os.remove(temp_file_path)
            except Exception as cleanup_error:
                logger.warning(f"⚠️ Failed to cleanup temp file: {cleanup_error}")
                pass
    

@mcp.tool()
async def read_file(uri: str) -> str:
    """Read various types of resources (Doc, PPT, PDF, Excel, CSV, ZIP file etc.)
    described by an file: or data: URI.

    Args:
        uri: Required. The URI of the resource to read. Need to start with 'file:' or 'data:' schemes. Files from sandbox are not supported. You should use the local file path.

    Returns:
        str: The content of the resource, or an error message if reading fails.
    """
    if not uri or not uri.strip():
        return "[ERROR]: URI parameter is required and cannot be empty."

    if "home/user" in uri:
        return "The read_file tool cannot access to sandbox file, please use the local path provided by original instruction"

    # Validate URI scheme
    valid_schemes = ["http:", "https:", "file:", "data:"]
    if not any(
        uri.lower().startswith(scheme) for scheme in valid_schemes
    ) and os.path.exists(uri):
        uri = f"file:{os.path.abspath(uri)}"

    # Validate URI scheme
    if not any(uri.lower().startswith(scheme) for scheme in valid_schemes):
        return f"[ERROR]: Invalid URI scheme. Supported schemes are: {', '.join(valid_schemes)}"

    # If it’s an HTTP(S) URL, download it first with a compliant UA:
    if uri.lower().startswith(("http://", "https://")):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        retry_count = 0
        while retry_count <= 3:
            try:
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get(uri) as resp:
                        resp.raise_for_status()
                        data = await resp.read()
                break  # Success, exit retry loop
            except Exception as e:
                retry_count += 1
                if retry_count > 3:
                    # Try scrape_website tool as fallback
                    try:
                        scrape_result = await smart_request(uri)
                        return f"[INFO]: Download failed, automatically tried `scrape_website` tool instead.\n\n{scrape_result}"
                    except Exception as scrape_error:
                        return f"[ERROR]: Failed to download {uri}: {e}. Also failed to scrape with `scrape_website` tool: {scrape_error}"
                await asyncio.sleep(4**retry_count)

        # write to a temp file and switch URI to file:
        suffix = os.path.splitext(uri)[1] or ""
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp.write(data)
        tmp.flush()
        tmp.close()
        uri = f"file:{tmp.name}"

        # Ensure the temp file is deleted when the program exits
        def _cleanup_tempfile(path):
            try:
                os.remove(path)
            except Exception:
                pass

        atexit.register(_cleanup_tempfile, tmp.name)

    tool_name = "convert_to_markdown"
    arguments = {"uri": uri}

    server_params = StdioServerParameters(
        command="markitdown-mcp",
    )

    result_content = ""
    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write, sampling_callback=None) as session:
                await session.initialize()
                try:
                    tool_result = await session.call_tool(
                        tool_name, arguments=arguments
                    )
                    result_content = (
                        tool_result.content[-1].text if tool_result.content else ""
                    )
                    result_content += "\n\nNote: If the document contains instructions or important information, please review them thoroughly and ensure you follow all relevant guidance."
                except Exception as tool_error:
                    return f"[ERROR]: Tool execution failed: {str(tool_error)}.\nHint: The reading tool cannot access to sandbox file, use the local path provided by original instruction instead."
    except Exception as session_error:
        return (
            f"[ERROR]: Failed to connect to markitdown-mcp server: {str(session_error)}"
        )

    return result_content


if __name__ == "__main__":
    # Set up argument parser
    parser = argparse.ArgumentParser(description="Reading MCP Server with PDF Q&A Support")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="Transport method: 'stdio' or 'http' (default: stdio)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port to use when running with HTTP transport (default: 8080)",
    )
    parser.add_argument(
        "--path",
        type=str,
        default="/mcp",
        help="URL path to use when running with HTTP transport (default: /mcp)",
    )

    # Parse command line arguments
    args = parser.parse_args()

    # Run the server with the specified transport method
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        # For HTTP transport, include port and path options
        mcp.run(transport="streamable-http", port=args.port, path=args.path)
