import os
import time
import shutil
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from pathlib import Path

def setup_chrome_driver_for_pdf(download_dir):
    """
    Setup Chrome driver specifically configured for PDF downloads
    """
    chrome_options = Options()
    
    # Create download directory if it doesn't exist
    download_path = os.path.abspath(download_dir)
    os.makedirs(download_path, exist_ok=True)
    
    # Configure Chrome for automatic PDF downloads
    prefs = {
        "download.default_directory": download_path,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True,  # Download PDFs instead of opening in browser
        "profile.default_content_setting_values.automatic_downloads": 1,
        "profile.default_content_settings.popups": 0,
        "safebrowsing.enabled": False,  # Disable safe browsing to avoid download blocks
        "safebrowsing.disable_download_protection": True
    }
    chrome_options.add_experimental_option("prefs", prefs)
    
    # Disable automation detection
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # General options
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    
    # Run headless (optional - comment out to see browser)
    # chrome_options.add_argument('--headless')
    
    # User agent to appear more like a real browser
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    # Additional Chrome command line switches
    chrome_options.add_argument('--safebrowsing-disable-download-protection')
    chrome_options.add_argument('--disable-web-security')
    
    # Use webdriver-manager to automatically handle ChromeDriver
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    # Execute CDP commands to hide automation and enable downloads
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        '''
    })
    
    # Enable automatic downloads in headless mode
    driver.execute_cdp_cmd('Browser.setDownloadBehavior', {
        'behavior': 'allow',
        'downloadPath': download_path
    })
    
    return driver, download_path

def wait_for_download(download_dir, timeout=60):
    """
    Wait for a file to be downloaded to the directory
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        # Check for PDF files in download directory
        pdf_files = list(Path(download_dir).glob("*.pdf"))
        
        # Also check for partial downloads (Chrome creates .crdownload files)
        partial_files = list(Path(download_dir).glob("*.crdownload"))
        
        if pdf_files and not partial_files:
            # Download completed
            return pdf_files[0]
        
        time.sleep(1)
    
    return None

def download_pdf_with_selenium(pdf_url, output_path="downloaded_paper.pdf", timeout=60):
    """
    Download a PDF file directly using Selenium-controlled Chrome
    
    Args:
        pdf_url: Direct URL to the PDF file
        output_path: Where to save the downloaded PDF
        timeout: Maximum time to wait for download (seconds)
    
    Returns:
        True if successful, False otherwise
    """
    driver = None
    temp_dir = "temp_downloads"
    
    try:
        print(f"Setting up Chrome driver for PDF download...")
        driver, download_path = setup_chrome_driver_for_pdf(temp_dir)
        
        print(f"Navigating to PDF URL: {pdf_url}")
        driver.get(pdf_url)
        
        # For direct PDF URLs, Chrome should automatically download the file
        # Wait a moment for the download to start
        time.sleep(3)
        
        # Check if we're on an error page or if download started
        page_title = driver.title.lower()
        
        # Check for common error indicators
        if "404" in page_title or "not found" in page_title or "error" in page_title:
            print(f"❌ Error page detected: {page_title}")
            return False
        
        print(f"Waiting for PDF download to complete (max {timeout} seconds)...")
        downloaded_file = wait_for_download(download_path, timeout)
        
        if downloaded_file:
            # Move the downloaded file to the desired location
            final_path = Path(output_path)
            final_path.parent.mkdir(parents=True, exist_ok=True)
            
            shutil.move(str(downloaded_file), str(final_path))
            print(f"✅ Successfully downloaded PDF to: {final_path}")
            
            # Verify it's a valid PDF
            with open(final_path, 'rb') as f:
                header = f.read(4)
                if header == b'%PDF':
                    print("✅ File is a valid PDF")
                    return True
                else:
                    print("❌ Downloaded file is not a valid PDF")
                    return False
        else:
            print("❌ Download timeout - no PDF file found")
            
            # Check if there are partial downloads
            partial_files = list(Path(download_path).glob("*.crdownload"))
            if partial_files:
                print(f"⚠️  Partial download detected: {partial_files[0].name}")
                print("The file might be too large or the server is slow")
            
            return False
            
    except Exception as e:
        print(f"❌ Error during download: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # Cleanup
        if driver:
            print("Closing browser...")
            driver.quit()
        
        # Clean up temp directory
        if os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
            except:
                pass

def download_pdf_with_retry(pdf_url, output_path="downloaded_paper.pdf", max_retries=3):
    """
    Download PDF with retry mechanism
    
    Args:
        pdf_url: Direct URL to the PDF file
        output_path: Where to save the downloaded PDF
        max_retries: Maximum number of download attempts
    
    Returns:
        True if successful, False otherwise
    """
    for attempt in range(max_retries):
        print(f"\n{'='*50}")
        print(f"Download attempt {attempt + 1} of {max_retries}")
        print('='*50)
        
        if download_pdf_with_selenium(pdf_url, output_path):
            return True
        
        if attempt < max_retries - 1:
            wait_time = 5 * (attempt + 1)  # Exponential backoff
            print(f"⏳ Retrying in {wait_time} seconds...")
            time.sleep(wait_time)
    
    return False

# Main execution
if __name__ == "__main__":
    # Example PDF URL - replace with your target URL
    pdf_url = "https://www.biorxiv.org/content/10.1101/2021.10.02.462569v3.full.pdf"
    output_file = "biorxiv_paper.pdf"
    
    print("=" * 60)
    print("PDF Downloader using Selenium")
    print("=" * 60)
    print(f"Target URL: {pdf_url}")
    print(f"Output file: {output_file}")
    print("=" * 60)
    
    success = download_pdf_with_retry(pdf_url, output_file)
    
    if success:
        print("\n" + "=" * 60)
        print("🎉 Download completed successfully!")
        print(f"📄 PDF saved to: {output_file}")
        file_size = os.path.getsize(output_file) / (1024 * 1024)  # Convert to MB
        print(f"📊 File size: {file_size:.2f} MB")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("⚠️  Download failed after all attempts")
        print("\nPossible reasons:")
        print("1. The PDF URL is invalid or restricted")
        print("2. The server requires authentication")
        print("3. Network connection issues")
        print("4. The file is too large for the timeout period")
        print("\nSuggestions:")
        print("• Verify the URL is a direct link to a PDF")
        print("• Check if you need to be logged in to access the file")
        print("• Increase the timeout for large files")
        print("• Try downloading through your browser first to test access")
        print("=" * 60)