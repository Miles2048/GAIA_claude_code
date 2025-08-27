import asyncio
import os
import time
import logging

from e2b_code_interpreter import Sandbox
from fastmcp import FastMCP

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('mcp_logs/python_mcp_server.log')
    ]
)
logger = logging.getLogger('python_mcp_server')

# Initialize FastMCP server
mcp = FastMCP("e2b-python-interpreter")

# API keys
E2B_API_KEY = os.environ.get("E2B_API_KEY")
LOGS_DIR = os.environ.get("LOGS_DIR")  # Directory where benchmark logs are stored

# DEFAULT TEMPLATE ID
# see README.md on how to build this
DEFAULT_TEMPLATE_ID = "1av7fdjfvcparqo8efq6"

# DEFAULT CONFS
DEFAULT_TIMEOUT = 1200  # seconds

# Common packages to install in sandbox
COMMON_PACKAGES = [
    "PyPDF2",  # for PyPDF2 import
    "geopy",  # for geopy import
    "PyMuPDF",  # for fitz import
    "docx2txt",  # for docx2txt import
    "pdfminer.six",  # for pdfminer import
    "rdkit",  # for rdkit import
    "pytesseract",  # for pytesseract import
    "python-chess",  # for python-chess import
    "stockfish",  # for stockfish import
    "yfinance",  # for yfinance import
    "CoolProp",  # for CoolProp import
    "seaborn",  # for seaborn import
    "python-pptx",  # for python-pptx import
    "python-docx",  # for python-docx import
    "pdfplumber",  # for pdfplumber import
    "geopandas",  # for geopandas import
    "yt-dlp",  # for yt-dlp import
    "pydub",  # for pydub import
    "pyaudio",  # for pyaudio import
    "biopython",  # for biopython import
    "pubchempy",  # for pubchempy import
    "googletrans",  # for googletrans import
    "pyshp",  # for pyshp import
    "SpeechRecognition",  # for SpeechRecognition import
    "opencv-python",  # for opencv-python import
    "selenium",  # for selenium import
    "waybackpy",  # for waybackpy import
    "networkx",  # for networkx import
    "wbdata",  # for wbdata import
]

# System packages to install in sandbox
SYSTEM_PACKAGES = [
    "poppler-utils",  # for pdfinfo, pdftotext, pdfimages, pdftoppm commands
    "pdfgrep",  # for pdfgrep command (PDF text search)
    "libimage-exiftool-perl",  # for exiftool command (image metadata)
    "unlambda",  # for unlambda interpreter
    "stockfish",  # for stockfish chess engine
]


async def _install_common_packages(sandbox, sandbox_id: str) -> bool:
    """Install common Python packages in the sandbox.

    Args:
        sandbox: The connected sandbox instance
        sandbox_id: The sandbox ID for error messages

    Returns:
        True if installation successful, False otherwise
    """
    logger.info(f"📦 Installing common packages in sandbox {sandbox_id}")
    start_time = time.time()
    
    # Install system packages first (pdfinfo, pdftotext, etc.)
    try:
        logger.info(f"🔄 Updating package list in sandbox {sandbox_id}")
        # Update package list
        update_result = sandbox.commands.run("sudo apt-get update")
        if update_result.exit_code != 0:
            logger.warning(f"Failed to update package list in sandbox {sandbox_id}: {update_result.stderr}")
        else:
            logger.info(f"✅ Package list updated successfully in sandbox {sandbox_id}")

        # Install system packages one by one
        logger.info(f"📋 Installing {len(SYSTEM_PACKAGES)} system packages in sandbox {sandbox_id}")
        for package in SYSTEM_PACKAGES:
            logger.info(f"⚙️ Installing system package: {package}")
            install_cmd = f"sudo apt-get install -y {package}"
            install_result = sandbox.commands.run(install_cmd)

            if install_result.exit_code != 0:
                logger.warning(f"Failed to install system package {package} in sandbox {sandbox_id}: {install_result.stderr}")
                # Continue installing other packages even if one fails
            else:
                logger.info(f"✅ Successfully installed system package {package} in sandbox {sandbox_id}")

    except Exception as e:
        logger.error(f"Error installing system packages in sandbox {sandbox_id}: {e}")

    # Update pip
    logger.info(f"🐍 Updating pip in sandbox {sandbox_id}")
    install_result = sandbox.commands.run("pip install --upgrade pip")
    if install_result.exit_code != 0:
        logger.warning(f"Failed to update pip in sandbox {sandbox_id}: {install_result.stderr}")
    else:
        logger.info(f"✅ Pip updated successfully in sandbox {sandbox_id}")
    try:
        # Install packages one by one to avoid one failure affecting others
        logger.info(f"📚 Installing {len(COMMON_PACKAGES)} Python packages in sandbox {sandbox_id}")
        successful_installs = 0
        failed_installs = 0
        
        for package in COMMON_PACKAGES:
            logger.info(f"🐍 Installing Python package: {package}")
            install_cmd = f"pip install {package}"
            install_result = sandbox.commands.run(install_cmd)

            if install_result.exit_code != 0:
                logger.warning(f"Failed to install package {package} in sandbox {sandbox_id}: {install_result.stderr}")
                failed_installs += 1
                # Continue installing other packages even if one fails
            else:
                logger.info(f"✅ Successfully installed package {package} in sandbox {sandbox_id}")
                successful_installs += 1

        elapsed_time = time.time() - start_time
        logger.info(f"📊 Package installation summary for sandbox {sandbox_id}:")
        logger.info(f"   ✅ Successful: {successful_installs}")
        logger.info(f"   ❌ Failed: {failed_installs}")
        logger.info(f"   ⏱️ Total time: {elapsed_time:.2f}s")
        
        return True
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Error installing common packages in sandbox {sandbox_id} after {elapsed_time:.2f}s: {e}")
        return False


@mcp.tool()
async def create_sandbox() -> str:
    """Create a linux sandbox and get the `sandbox_id` for safely executing commands and running python code. Note that the `sandbox_id` can only be assigned and cannot be manually specified.

    The sandbox may timeout and automatically shutdown. If so, you will need to create a new sandbox.

    IMPORTANT: Do not execute `create_sandbox` and other sandbox tools in the same message. You must wait for `create_sandbox` to return the `sandbox_id`, then use that `sandbox_id` to specify the working sandbox in subsequent messages.

    Returns:
        The `sandbox_id` of the newly created sandbox. You should use this `sandbox_id` to run other tools in the sandbox.
    """
    logger.info("🚀 Creating new E2B sandbox")
    start_time = time.time()
    
    max_retries = 5
    for attempt in range(1, max_retries + 1):
        sandbox = None
        try:
            logger.info(f"🔄 Sandbox creation attempt {attempt}/{max_retries}")
            
            sandbox = Sandbox(
                template=DEFAULT_TEMPLATE_ID,
                timeout=DEFAULT_TIMEOUT,
                api_key=E2B_API_KEY,
            )
            info = sandbox.get_info()
            
            elapsed_time = time.time() - start_time
            logger.info(f"✅ Sandbox created successfully in {elapsed_time:.2f}s - ID: {info.sandbox_id}")

            # Install common packages before running code
            # await _install_common_packages(sandbox, info.sandbox_id)
            
            # Create tmpfiles directory
            if LOGS_DIR:
                tmpfiles_dir = os.path.join(LOGS_DIR, "tmpfiles")
                os.makedirs(tmpfiles_dir, exist_ok=True)
                logger.info(f"📁 Created tmpfiles directory: {tmpfiles_dir}")

            return f"Sandbox created with sandbox_id: {info.sandbox_id}"
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ Sandbox creation attempt {attempt} failed after {elapsed_time:.2f}s: {e}")
            if attempt == max_retries:
                logger.error(f"❌ Failed to create sandbox after {max_retries} attempts")
                return f"Failed to create sandbox after {max_retries} attempts: {e}, please retry later."
            
            wait_time = attempt * 2
            logger.info(f"⏳ Waiting {wait_time}s before retry...")
            await asyncio.sleep(wait_time)  # Exponential backoff
        finally:
            # Set timeout before exit to prevent timeout after function exits
            try:
                if sandbox:
                    sandbox.set_timeout(DEFAULT_TIMEOUT)
            except Exception:
                pass  # Ignore timeout setting errors


@mcp.tool()
async def run_command(command: str, sandbox_id: str) -> str:
    """Execute a shell command in the linux sandbox.
    The sandbox is already installed with common system packages for the task.

    Args:
        command: The shell command to execute.
        sandbox_id: The id of the existing sandbox to execute the command in. (must be created first via `create_sandbox`).

    Returns:
        A result of the command execution, format like (stderr=..., stdout=..., exit_code=..., error=...)
    """
    logger.info(f"⚡ Running command in sandbox {sandbox_id}: {command[:100]}{'...' if len(command) > 100 else ''}")
    start_time = time.time()
    
    sandbox = None
    try:
        logger.info(f"🔌 Connecting to sandbox {sandbox_id}")
        sandbox = Sandbox.connect(sandbox_id, api_key=E2B_API_KEY)
        logger.info(f"✅ Connected to sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"❌ Failed to connect to sandbox {sandbox_id}: {e}")
        return f"[ERROR]: Failed to connect to sandbox {sandbox_id}, retry later. Make sure the sandbox is created and the id is correct."

    max_retries = 5
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"🔄 Command execution attempt {attempt}/{max_retries}")
            sandbox.set_timeout(DEFAULT_TIMEOUT)  # refresh the timeout for each command execution
            
            result = sandbox.commands.run(command)
            elapsed_time = time.time() - start_time
            
            logger.info(f"✅ Command completed in {elapsed_time:.2f}s - Exit code: {result.exit_code}")
            if result.exit_code != 0:
                logger.warning(f"⚠️ Command failed with exit code {result.exit_code}")

            # Check if command contains package installation commands
            result_str = str(result)
            if "pip install" in command or "apt-get" in command:
                result_str += "\n\n[PACKAGE INSTALL STATUS]: The system packages and Python packages required for the task have been installed. No need to install them again unless a missing package error occurs during execution."
                logger.info(f"📦 Package installation command detected")

            return result_str
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ Command execution attempt {attempt} failed after {elapsed_time:.2f}s: {e}")
            
            if attempt == max_retries:
                logger.error(f"❌ Command execution failed after {max_retries} attempts")
                error_msg = f"[ERROR]: Failed to run command after {max_retries} attempts. Exception type: {type(e).__name__}, Details: {e}. \n\n[HINT]: Shell commands can be error-prone. Consider using the `run_python_code` tool instead to accomplish the same task with Python code, which often provides better error handling and more detailed error messages.\n\n[PERMISSION HINT]: You are running as user, not root. If you encounter permission issues, use `sudo` for commands that require administrator privileges (e.g., `sudo apt-get install`, `sudo systemctl`, etc.)."

                # Add package install status note for failed install commands too
                if "pip install" in command or "apt-get" in command:
                    error_msg += "\n\n[PACKAGE INSTALL STATUS]: The system packages and Python packages required for the task have been installed. No need to install them again unless a missing package error occurs during execution."

                return error_msg
            
            wait_time = attempt * 2
            logger.info(f"⏳ Waiting {wait_time}s before retry...")
            await asyncio.sleep(wait_time)  # Exponential backoff
        finally:
            # Set timeout before exit to prevent timeout after function exits
            try:
                sandbox.set_timeout(DEFAULT_TIMEOUT)
            except Exception:
                pass  # Ignore timeout setting errors


@mcp.tool()
async def run_python_code(code_block: str, sandbox_id: str) -> str:
    """Run python code in the sandbox and return the execution result.
    The sandbox is already installed with common python packages for the task.

    Args:
        code_block: The python code to run.
        sandbox_id: The id of the existing sandbox to run the code in. (must be created first via `create_sandbox`).

    Returns:
        A result of the command execution, format like (stderr=..., stdout=..., exit_code=..., error=...)
    """
    logger.info(f"🐍 Running Python code in sandbox {sandbox_id}")
    logger.info(f"📝 Code preview: {code_block[:200]}{'...' if len(code_block) > 200 else ''}")
    start_time = time.time()
    
    sandbox = None
    try:
        logger.info(f"🔌 Connecting to sandbox {sandbox_id}")
        sandbox = Sandbox.connect(sandbox_id=sandbox_id, api_key=E2B_API_KEY)
        logger.info(f"✅ Connected to sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"❌ Failed to connect to sandbox {sandbox_id}: {e}")
        return f"[ERROR]: Failed to connect to sandbox {sandbox_id}, retry later. Make sure the sandbox is created and the id is correct."

    max_retries = 5
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"🔄 Python execution attempt {attempt}/{max_retries}")
            sandbox.set_timeout(DEFAULT_TIMEOUT)  # refresh the timeout for each command execution

            execution = sandbox.run_code(code_block)
            elapsed_time = time.time() - start_time
            
            logger.info(f"✅ Python code executed in {elapsed_time:.2f}s")
            
            execution_str = str(execution)
            logger.info(f"📊 Execution result length: {len(execution_str)} characters")
            
            return execution_str
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ Python execution attempt {attempt} failed after {elapsed_time:.2f}s: {e}")
            
            if attempt == max_retries:
                logger.error(f"❌ Python execution failed after {max_retries} attempts")
                return f"[ERROR]: Failed to run code in sandbox {sandbox_id} after {max_retries} attempts. Exception type: {type(e).__name__}, Details: {e}."
            
            wait_time = attempt * 2
            logger.info(f"⏳ Waiting {wait_time}s before retry...")
            await asyncio.sleep(wait_time)  # Exponential backoff
        finally:
            # Set timeout before exit to prevent timeout after function exits
            try:
                sandbox.set_timeout(DEFAULT_TIMEOUT)
            except Exception:
                pass  # Ignore timeout setting errors


@mcp.tool()
async def upload_file_from_local_to_sandbox(
    sandbox_id: str, local_file_path: str, sandbox_file_path: str = "/home/user"
) -> str:
    """Upload a local file to the `/home/user` dir of the sandbox.

    Args:
        sandbox_id: The id of the existing sandbox to update files in. To have a sandbox, use tool `create_sandbox`.
        local_file_path: The local path of the file to upload.
        sandbox_file_path: The path of directory to upload the file to in the sandbox. Default is `/home/user/`.

    Returns:
        The path of the uploaded file in the sandbox if the upload is successful.
    """
    logger.info(f"📁 Uploading file to sandbox {sandbox_id}: {local_file_path}")
    start_time = time.time()
    
    sandbox = None
    try:
        logger.info(f"🔌 Connecting to sandbox {sandbox_id}")
        sandbox = Sandbox.connect(sandbox_id, api_key=E2B_API_KEY)
        logger.info(f"✅ Connected to sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"❌ Failed to connect to sandbox {sandbox_id}: {e}")
        return f"[ERROR]: Failed to connect to sandbox {sandbox_id}, retry later. Make sure the sandbox is created and the id is correct."

    try:
        sandbox.set_timeout(DEFAULT_TIMEOUT)  # refresh the timeout for each command execution

        # Get the uploaded file path
        uploaded_file_path = os.path.join(
            sandbox_file_path, os.path.basename(local_file_path)
        )
        
        logger.info(f"📤 Uploading to sandbox path: {uploaded_file_path}")

        # Upload the file
        with open(local_file_path, "rb") as f:
            sandbox.files.write(uploaded_file_path, f)
        
        elapsed_time = time.time() - start_time
        logger.info(f"✅ File uploaded successfully in {elapsed_time:.2f}s")

        return f"File uploaded to {uploaded_file_path}\n\n[INFO]: For directly reading local files without uploading to sandbox, consider using the `read_file` tool which can read various file types (Doc, PPT, PDF, Excel, CSV, ZIP, etc.) directly from local paths or URLs. Note that `read_file` doesn't support files already in the sandbox."
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"❌ File upload failed after {elapsed_time:.2f}s: {e}")
        return f"[ERROR]: Failed to upload file {local_file_path} to sandbox {sandbox_id}: {e}\n\n[INFO]: This tool is for uploading local files to the sandbox. For security reasons, downloading files from sandbox to local system is not supported. Alternatively, consider using the `read_file` tool which can directly read various file types (Doc, PPT, PDF, Excel, CSV, ZIP, etc.) from local paths or URLs without uploading to sandbox."
    finally:
        # Set timeout before exit to prevent timeout after function exits
        try:
            sandbox.set_timeout(DEFAULT_TIMEOUT)
        except Exception:
            pass  # Ignore timeout setting errors


@mcp.tool()
async def download_file_from_internet_to_sandbox(
    sandbox_id: str, url: str, sandbox_file_path: str = "/home/user"
) -> str:
    """Download a file from the internet to the `/home/user` dir of the sandbox.
    You should use this tool to download files from the internet.

    Args:
        sandbox_id: The id of the existing sandbox to download the file to. To have a sandbox, use tool `create_sandbox`.
        url: The URL of the file to download.
        sandbox_file_path: The path of directory to download the file to in the sandbox. Default is `/home/user/`.

    Returns:
        The path of the downloaded file in the sandbox if the download is successful.
    """
    logger.info(f"🌐 Downloading file from internet to sandbox {sandbox_id}: {url}")
    start_time = time.time()
    
    sandbox = None
    try:
        logger.info(f"🔌 Connecting to sandbox {sandbox_id}")
        sandbox = Sandbox.connect(sandbox_id, api_key=E2B_API_KEY)
        logger.info(f"✅ Connected to sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"❌ Failed to connect to sandbox {sandbox_id}: {e}")
        return f"[ERROR]: Failed to connect to sandbox {sandbox_id}, retry later. Make sure the sandbox is created and the id is correct."

    try:
        sandbox.set_timeout(
            DEFAULT_TIMEOUT
        )  # refresh the timeout for each command execution

        downloaded_file_path = os.path.join(sandbox_file_path, os.path.basename(url))

        # Download the file with retry logic
        logger.info(f"📥 Downloading to sandbox path: {downloaded_file_path}")
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            logger.info(f"🔄 Download attempt {attempt}/{max_retries}")
            result = sandbox.commands.run(f"wget {url} -O {downloaded_file_path}")
            if result.exit_code == 0:
                elapsed_time = time.time() - start_time
                logger.info(f"✅ File downloaded successfully in {elapsed_time:.2f}s")
                return f"File downloaded to {downloaded_file_path}\n\n[INFO]: For directly reading files from internet URLs without downloading to sandbox, consider using the `read_file` tool which can read various file types (Doc, PPT, PDF, Excel, CSV, ZIP, etc.) directly from URLs. Note that `read_file` doesn't support files already in the sandbox."
            elif attempt < max_retries:
                wait_time = 4**attempt
                logger.warning(f"⚠️ Download attempt {attempt} failed, waiting {wait_time}s...")
                await asyncio.sleep(wait_time)
                continue  # Retry
            else:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ Download failed after {max_retries} attempts in {elapsed_time:.2f}s")
                return f"[ERROR]: Failed to download file from {url} to {downloaded_file_path} after {max_retries} attempts: {result}.\n\n[INFO]: This tool is for downloading files from the internet to the sandbox. To upload local files to the sandbox, use `upload_file_from_local_to_sandbox` instead. Alternatively, consider using the `read_file` tool which can directly read various file types (Doc, PPT, PDF, Excel, CSV, ZIP, etc.) from internet URLs without downloading to sandbox."
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"❌ Download failed after {elapsed_time:.2f}s: {e}")
        return f"[ERROR]: Failed to download file from {url}: {e}\n\n[INFO]: This tool is for downloading files from the internet to the sandbox. To upload local files to the sandbox, use `upload_file_from_local_to_sandbox` instead. Alternatively, consider using the `read_file` tool which can directly read various file types (Doc, PPT, PDF, Excel, CSV, ZIP, etc.) from internet URLs without downloading to sandbox."
    finally:
        # Set timeout before exit to prevent timeout after function exits
        try:
            sandbox.set_timeout(DEFAULT_TIMEOUT)
        except Exception:
            pass  # Ignore timeout setting errors


@mcp.tool()
async def download_file_from_sandbox_to_local(
    sandbox_id: str, sandbox_file_path: str, local_filename: str = None
) -> str:
    """Download a file from the sandbox to local system. Files in sandbox cannot be processed by tools from other servers - only local files and internet URLs can be processed by them.

    Args:
        sandbox_id: The id of the sandbox to download the file from. To have a sandbox, use tool `create_sandbox`.
        sandbox_file_path: The path of the file to download on the sandbox.
        local_filename: Optional filename to save as. If not provided, uses the original filename from sandbox_file_path.

    Returns:
        The local path of the downloaded file if successful, otherwise error message.
    """
    logger.info(f"📥 Downloading file from sandbox {sandbox_id}: {sandbox_file_path}")
    start_time = time.time()
    
    sandbox = None
    try:
        logger.info(f"🔌 Connecting to sandbox {sandbox_id}")
        sandbox = Sandbox.connect(sandbox_id, api_key=E2B_API_KEY)
        logger.info(f"✅ Connected to sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"❌ Failed to connect to sandbox {sandbox_id}: {e}")
        return f"[ERROR]: Failed to connect to sandbox {sandbox_id}, retry later. Make sure the sandbox is created and the id is correct."

    try:
        sandbox.set_timeout(
            DEFAULT_TIMEOUT
        )  # refresh the timeout for each command execution

        # Create tmpfiles directory if it doesn't exist
        if not LOGS_DIR:
            return "[ERROR]: LOGS_DIR environment variable is not set. Cannot determine where to save the file."

        tmpfiles_dir = os.path.join(LOGS_DIR, "tmpfiles")
        os.makedirs(tmpfiles_dir, exist_ok=True)

        # Determine local filename
        if local_filename is None or local_filename.strip() == "":
            local_filename = os.path.basename(sandbox_file_path)

        local_file_path = os.path.join(
            tmpfiles_dir, f"sandbox_{sandbox_id}_{local_filename}"
        )

        # Download the file
        logger.info(f"📤 Downloading to local path: {local_file_path}")
        with open(local_file_path, "wb") as f:
            content = sandbox.files.read(sandbox_file_path, format="bytes")
            f.write(content)
        
        elapsed_time = time.time() - start_time
        file_size = os.path.getsize(local_file_path) if os.path.exists(local_file_path) else 0
        logger.info(f"✅ File downloaded successfully in {elapsed_time:.2f}s - Size: {file_size} bytes")

        return f"File downloaded successfully to: {local_file_path}\n\n[INFO]: The file can now be accessed by other tools (reading, question-answering, etc.) which only support local files and internet URLs, not sandbox files."
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"❌ File download failed after {elapsed_time:.2f}s: {e}")
        return f"[ERROR]: Failed to download file {sandbox_file_path} from sandbox {sandbox_id}: {e}\n\n[INFO]: This tool is for downloading files from the sandbox to local system. To upload local files to the sandbox, use `upload_file_from_local_to_sandbox` instead."
    finally:
        # Set timeout before exit to prevent timeout after function exits
        try:
            sandbox.set_timeout(DEFAULT_TIMEOUT)
        except Exception:
            pass  # Ignore timeout setting errors


if __name__ == "__main__":
    mcp.run(transport="stdio")
