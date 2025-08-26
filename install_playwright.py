#!/usr/bin/env python3
"""
Install Playwright and browser dependencies for high-performance checking
"""
import subprocess
import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def install_playwright_deps():
    """Install Playwright browser and system dependencies"""
    try:
        logger.info("Installing Playwright Chromium browser...")
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
        
        logger.info("Installing system dependencies...")
        # Try to install system dependencies (may not work in all environments)
        try:
            subprocess.run(["playwright", "install-deps"], check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.warning("Could not install system dependencies automatically. Browser may work without them.")
        
        logger.info("Playwright installation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Failed to install Playwright dependencies: {e}")
        return False

if __name__ == "__main__":
    success = install_playwright_deps()
    sys.exit(0 if success else 1)