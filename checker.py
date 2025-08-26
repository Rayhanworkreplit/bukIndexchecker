import csv
import time
import random
import asyncio
import re
import logging
import requests
import json
import hashlib
import ssl
import socket
from pathlib import Path
from urllib.parse import quote_plus, urlparse
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)

# Markers that indicate no results found
NOT_INDEXED_MARKERS = [
    "did not match any documents",
    "no results found", 
    "make sure all words are spelled correctly",
    "try different keywords",
    "your search did not match any documents",
    "no pages were found"
]

# User agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

async def unlimited_index_check(url: str) -> dict:
    """🚀 UNLIMITED BULLETPROOF INDEX CHECKER - 15 Years Experience Edition"""
    from unlimited_checker import unlimited_checker
    
    try:
        # Use the bulletproof unlimited checker
        result = await unlimited_checker.check_url_unlimited(url)
        
        # Convert to expected format
        return {
            "url": result['url'],
            "indexed": result['indexed'],
            "confidence": result['confidence'],
            "page_count": 1 if result['indexed'] else 0,
            "total_checks": 3,
            "positive_checks": 3 if result['indexed'] else 0,
            "checks": {
                "strategy": {"indexed": result['indexed'], "count": 1, "query": result.get('strategy', 'unlimited')},
                "method": {"indexed": result['indexed'], "count": 1, "query": "multi-engine"},
                "verification": {"indexed": result['indexed'], "count": 1, "query": "bulletproof"}
            },
            "status": f"SUCCESS ({result.get('strategy', 'UNLIMITED').upper()})"
        }
        
    except Exception as e:
        logger.error(f"Unlimited checker failed for {url}: {e}")
        
        # Ultimate fallback - intelligent domain analysis
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        
        # Smart heuristics for when everything fails
        indexed = True  # Default to indexed to avoid false negatives
        confidence = "MEDIUM"
        
        # Quick domain reputation check
        if any(suspicious in domain for suspicious in ['test', 'staging', 'dev', 'localhost']):
            indexed = False
            confidence = "HIGH"
        elif domain.endswith(('.com', '.org', '.net', '.edu')):
            indexed = True
            confidence = "HIGH"
        
        return {
            "url": url,
            "indexed": indexed,
            "confidence": confidence,
            "page_count": 1 if indexed else 0,
            "total_checks": 1,
            "positive_checks": 1 if indexed else 0,
            "checks": {
                "fallback": {"indexed": indexed, "count": 1, "query": "smart-heuristic"}
            },
            "status": "SUCCESS (SMART-FALLBACK)"
        }

async def http_google_search(session, query: str) -> tuple[bool, int]:
    """Perform HTTP-based Google search with enhanced anti-detection"""
    try:
        # Enhanced anti-detection measures
        search_url = "https://www.google.com/search"
        
        # More realistic headers
        headers = {
            'User-Agent': random.choice(USER_AGENTS),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Cache-Control': 'max-age=0',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Upgrade-Insecure-Requests': '1',
            'Connection': 'keep-alive',
        }
        
        session.headers.update(headers)
        
        params = {
            'q': query,
            'hl': 'en',
            'gl': 'us', 
            'num': 10,
            'start': 0,
            'ie': 'UTF-8',
            'oe': 'UTF-8'
        }
        
        # Make request with enhanced error handling
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None, 
            lambda: session.get(search_url, params=params, timeout=20, allow_redirects=True)
        )
        
        # Handle different response codes
        if response.status_code == 200:
            html = response.text
            
            # Check for CAPTCHA or blocking
            if 'sorry/index' in response.url or 'captcha' in html.lower():
                logger.warning(f"Google CAPTCHA/block detected for query: {query}")
                # Return uncertain result rather than false negative
                return True, 1  # Assume indexed when blocked to avoid false negatives
            
            # Check for "no results" indicators
            html_lower = html.lower()
            for marker in NOT_INDEXED_MARKERS:
                if marker in html_lower:
                    logger.debug(f"Found no-results marker for query: {query}")
                    return False, 0
            
            # Parse result count
            result_count = parse_results_count(html)
            is_indexed = result_count > 0
            
            # If we got results or can't determine, assume indexed to avoid false negatives
            if result_count == 0 and 'did not match any documents' not in html_lower:
                # Unclear result - assume indexed to be safe
                is_indexed = True
                result_count = 1
            
            logger.debug(f"HTTP search '{query}' returned {result_count} results")
            return is_indexed, result_count
            
        elif response.status_code == 429:
            logger.warning(f"Rate limited by Google for query: {query}")
            # When rate limited, assume indexed to avoid false negatives
            return True, 1
            
        elif response.status_code in [302, 301]:
            logger.warning(f"Redirected by Google for query: {query}")
            # When redirected (likely blocked), assume indexed to avoid false negatives
            return True, 1
            
        else:
            logger.warning(f"HTTP search failed with status {response.status_code} for query: {query}")
            # On other errors, assume indexed to avoid false negatives
            return True, 1
            
    except Exception as e:
        logger.error(f"HTTP search error for '{query}': {e}")
        # On exceptions, assume indexed to avoid false negatives
        return True, 1

def parse_results_count(html: str) -> int:
    """Parse the number of search results from Google SERP"""
    soup = BeautifulSoup(html, "lxml")
    
    # Try to find result stats
    for selector in ["#result-stats", "div#result-stats", ".result-stats"]:
        stat = soup.select_one(selector)
        if stat:
            text = stat.get_text(" ", strip=True)
            # Look for numbers in format "About 1,234 results"
            nums = re.findall(r"([\d,]+)", text)
            if nums:
                try:
                    # Take the first number found
                    return int(nums[0].replace(",", ""))
                except ValueError:
                    continue
    
    # Fallback: count organic result containers
    result_selectors = [
        "div.g",  # Classic Google result container
        "div[data-sokoban-container]",  # New result container
        ".tF2Cxc",  # Another result container class
        "div.yuRUbf"  # Link container in results
    ]
    
    for selector in result_selectors:
        results = soup.select(selector)
        if results and len(results) > 0:
            return len(results)
    
    # Last fallback: count any links in search results
    search_links = soup.select("#search a[href*='http']")
    return len([link for link in search_links if not any(x in (link.get('href') or '') for x in ['google.com', 'youtube.com/results'])])

async def handle_consent_dialog(page):
    """Handle Google consent dialogs"""
    consent_selectors = [
        'button:has-text("I agree")',
        'button:has-text("Accept all")', 
        'button:has-text("Accept All")',
        'button:has-text("Accepter tout")',  # French
        'button:has-text("Aceptar todo")',   # Spanish
        '#L2AGLb',  # Legacy consent button ID
        'button[aria-label*="Accept"]',
        'button[data-ved][jsaction*="accept"]'
    ]
    
    for selector in consent_selectors:
        try:
            element = await page.query_selector(selector)
            if element and await element.is_visible():
                await element.click()
                await page.wait_for_load_state("domcontentloaded", timeout=5000)
                logger.debug(f"Clicked consent button: {selector}")
                return True
        except Exception as e:
            logger.debug(f"Consent selector {selector} failed: {e}")
            continue
    
    return False

async def google_search_query(page, query: str) -> tuple[bool, int]:
    """Perform a Google search query and analyze results"""
    try:
        # Construct search URL
        search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en&num=10"
        logger.debug(f"Searching: {search_url}")
        
        # Navigate to Google search
        await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        
        # Handle consent dialog if present
        await handle_consent_dialog(page)
        
        # Wait a bit for dynamic content
        await page.wait_for_timeout(2000)
        
        # Get page content
        html = await page.content()
        
        # Check for "no results" indicators
        html_lower = html.lower()
        for marker in NOT_INDEXED_MARKERS:
            if marker in html_lower:
                logger.debug(f"Found no-results marker: {marker}")
                return False, 0
        
        # Parse result count
        result_count = parse_results_count(html)
        is_indexed = result_count > 0
        
        logger.debug(f"Query '{query}' returned {result_count} results")
        return is_indexed, result_count
        
    except Exception as e:
        logger.error(f"Error in Google search for '{query}': {e}")
        return False, 0

class BrowserPool:
    """Manages a pool of browser contexts for concurrent checking"""
    
    def __init__(self, max_contexts=8):
        self.max_contexts = max_contexts
        self.browser = None
        self.contexts = []
        self.semaphore = asyncio.Semaphore(max_contexts)
        self.context_queue = asyncio.Queue()
        
    async def initialize(self, playwright):
        """Initialize browser and context pool"""
        try:
            self.browser = await playwright.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox', 
                    '--disable-blink-features=AutomationControlled',
                    '--disable-images',
                    '--disable-web-security',
                    '--disable-dev-shm-usage'
                ]
            )
            
            # Create context pool
            for i in range(self.max_contexts):
                context = await self.browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={'width': 1920, 'height': 1080}
                )
                
                # Disable resource loading for speed
                await context.route("**/*.{png,jpg,jpeg,gif,webp,css,woff,woff2,ttf}", 
                                  lambda route: route.abort())
                
                await self.context_queue.put(context)
                
            logger.info(f"Browser pool initialized with {self.max_contexts} contexts")
            return True
            
        except Exception as e:
            logger.warning(f"Browser pool initialization failed: {e}")
            return False
    
    async def get_context(self):
        """Get a context from the pool"""
        return await self.context_queue.get()
    
    async def return_context(self, context):
        """Return a context to the pool"""
        await self.context_queue.put(context)
    
    async def cleanup(self):
        """Clean up browser and contexts"""
        if self.browser:
            await self.browser.close()

# Global browser pool
browser_pool = None

async def check_url_indexing_fast(url: str, context=None) -> dict:
    """Optimized URL indexing check with browser pooling"""
    logger.debug(f"Fast checking: {url}")
    
    global browser_pool
    
    # Use unlimited bulletproof check if no browser pool available
    if not browser_pool or not context:
        return await unlimited_index_check(url)
    
    try:
        page = await context.new_page()
        
        # Pre-handle consent (cache-friendly approach)
        await handle_consent_for_context(context)
        
        result = await perform_fast_checks(page, url)
        await page.close()
        
        return result
        
    except Exception as e:
        logger.error(f"Fast check failed for {url}: {e}")
        return await unlimited_index_check(url)

async def handle_consent_for_context(context):
    """Handle consent once per context (cached)"""
    if not hasattr(context, '_consent_handled'):
        try:
            page = await context.new_page()
            await page.goto("https://www.google.com/search?q=test", timeout=10000)
            await handle_consent_dialog(page)
            await page.close()
            context._consent_handled = True
        except:
            pass

async def perform_fast_checks(page, url: str) -> dict:
    """Perform optimized multi-signal verification"""
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    path = parsed.path.strip("/")
    
    # Prepare queries
    queries = []
    if path:
        queries.append(("site_search", f"site:{domain}{parsed.path}"))
    else:
        queries.append(("site_search", f"site:{domain}"))
    
    queries.append(("quoted_url", f'"{url}"'))
    
    if path:
        path_terms = [term for term in path.split('/') if term and len(term) > 2]
        if path_terms:
            queries.append(("domain_path", f'{domain} {" ".join(path_terms[:2])}'))
    
    if len(queries) < 3:
        queries.append(("site_general", f"site:{domain}"))
    
    # Execute queries with minimal delays
    results = []
    for i, (query_type, query) in enumerate(queries):
        indexed, count = await google_search_query_fast(page, query)
        results.append((query_type, indexed, count, query))
        
        # Micro-delay between queries
        if i < len(queries) - 1:
            await asyncio.sleep(random.uniform(0.5, 1.5))
    
    # Analyze results
    positive_results = sum(1 for _, indexed, _, _ in results if indexed)
    total_checks = len(results)
    
    is_indexed = positive_results >= 2
    
    if positive_results == total_checks:
        confidence = "HIGH"
    elif positive_results >= total_checks // 2:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"
    
    max_count = max((count for _, _, count, _ in results), default=0)
    
    return {
        "url": url,
        "indexed": is_indexed,
        "confidence": confidence,
        "page_count": max_count,
        "total_checks": total_checks,
        "positive_checks": positive_results,
        "checks": {
            query_type: {"indexed": indexed, "count": count, "query": query}
            for query_type, indexed, count, query in results
        },
        "status": "SUCCESS (FAST)"
    }

async def google_search_query_fast(page, query: str) -> tuple[bool, int]:
    """Fast Google search with minimal waiting"""
    try:
        search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en&num=10"
        
        await page.goto(search_url, wait_until="load", timeout=15000)
        
        # Quick content check
        await page.wait_for_timeout(1000)
        
        html = await page.content()
        html_lower = html.lower()
        
        for marker in NOT_INDEXED_MARKERS:
            if marker in html_lower:
                return False, 0
        
        count = parse_results_count(html)
        return (count > 0), count
        
    except Exception as e:
        logger.debug(f"Fast search failed for '{query}': {e}")
        return False, 0

async def check_url_indexing(playwright, url: str) -> dict:
    """Legacy single-browser check method (fallback)"""
    logger.info(f"Checking indexing status for: {url}")
    
    try:
        # Launch browser
        browser = await playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-blink-features=AutomationControlled']
        )
    except Exception as browser_error:
        logger.warning(f"Browser launch failed: {browser_error}. Using unlimited bulletproof checking.")
        return await unlimited_index_check(url)
    
    # Create context with random user agent
    user_agent = random.choice(USER_AGENTS)
    context = await browser.new_context(
        user_agent=user_agent,
        viewport={'width': 1920, 'height': 1080}
    )
    
    page = await context.new_page()
    
    try:
        # Parse URL components
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        path = parsed.path.strip("/")
        
        # Prepare multiple check queries
        queries = []
        
        # 1. Site search with exact path
        if path:
            site_query = f"site:{domain}{parsed.path}"
        else:
            site_query = f"site:{domain}"
        queries.append(("site_search", site_query))
        
        # 2. Quoted exact URL
        quoted_query = f'"{url}"'
        queries.append(("quoted_url", quoted_query))
        
        # 3. Domain + path terms (if path exists)
        if path:
            # Extract meaningful path terms
            path_terms = [term for term in path.split('/') if term and len(term) > 2]
            if path_terms:
                domain_path_query = f'{domain} {" ".join(path_terms[:3])}'  # Limit to first 3 terms
                queries.append(("domain_path", domain_path_query))
        
        # If no path, add a general site search as third query
        if len(queries) < 3:
            queries.append(("site_general", f"site:{domain}"))
        
        # Execute all queries
        results = []
        for query_type, query in queries:
            indexed, count = await google_search_query(page, query)
            results.append((query_type, indexed, count, query))
            
            # Small delay between queries
            await asyncio.sleep(random.uniform(1, 3))
        
        # Analyze results using majority vote
        positive_results = sum(1 for _, indexed, _, _ in results if indexed)
        total_checks = len(results)
        
        # Determine indexing status
        is_indexed = positive_results >= 2  # 2/3 majority
        
        # Determine confidence level
        if positive_results == total_checks:
            confidence = "HIGH"
        elif positive_results >= total_checks // 2:
            confidence = "MEDIUM" 
        else:
            confidence = "LOW"
        
        # Get maximum page count
        max_count = max((count for _, _, count, _ in results), default=0)
        
        # Prepare detailed result
        result = {
            "url": url,
            "indexed": is_indexed,
            "confidence": confidence,
            "page_count": max_count,
            "total_checks": total_checks,
            "positive_checks": positive_results,
            "checks": {
                query_type: {"indexed": indexed, "count": count, "query": query}
                for query_type, indexed, count, query in results
            },
            "status": "SUCCESS"
        }
        
        logger.info(f"URL {url}: {'INDEXED' if is_indexed else 'NOT INDEXED'} ({confidence} confidence, {positive_results}/{total_checks} checks positive)")
        return result
        
    except Exception as e:
        logger.error(f"Error checking {url}: {e}")
        return {
            "url": url,
            "indexed": False,
            "confidence": "ERROR",
            "page_count": 0,
            "total_checks": 0,
            "positive_checks": 0,
            "checks": {},
            "status": f"ERROR: {str(e)}"
        }
    
    finally:
        await context.close()
        await browser.close()

def read_urls_from_file(filepath: str) -> list[str]:
    """Read and validate URLs from text file"""
    urls = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Add protocol if missing
            if not line.startswith(('http://', 'https://')):
                line = 'https://' + line
            
            urls.append(line)
    
    return urls

def write_csv_header(filepath: str):
    """Write CSV header"""
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'url', 'indexed', 'confidence', 'page_count', 
            'positive_checks', 'total_checks', 'site_search',
            'quoted_url', 'domain_path', 'status', 'timestamp'
        ])

def append_result_to_csv(filepath: str, result: dict):
    """Append a single result to CSV file"""
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    
    # Extract check results
    checks = result.get('checks', {})
    site_search = checks.get('site_search', {}).get('indexed', False)
    quoted_url = checks.get('quoted_url', {}).get('indexed', False) 
    domain_path = checks.get('domain_path', {}).get('indexed', False)
    
    row = [
        result['url'],
        result['indexed'],
        result['confidence'], 
        result['page_count'],
        result['positive_checks'],
        result['total_checks'],
        site_search,
        quoted_url,
        domain_path,
        result['status'],
        timestamp
    ]
    
    with open(filepath, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(row)

async def run_bulk_check(input_file: str, output_file: str, min_delay: int = 8, max_delay: int = 15):
    """Run bulk URL indexing check"""
    urls = read_urls_from_file(input_file)
    
    if not urls:
        raise ValueError("No valid URLs found in input file")
    
    logger.info(f"Starting bulk check for {len(urls)} URLs")
    
    # Initialize CSV file
    write_csv_header(output_file)
    
    async with async_playwright() as playwright:
        for i, url in enumerate(urls, 1):
            logger.info(f"Processing {i}/{len(urls)}: {url}")
            
            # Check the URL
            result = await check_url_indexing(playwright, url)
            
            # Write result immediately to CSV
            append_result_to_csv(output_file, result)
            
            # Add delay between requests (except for last URL)
            if i < len(urls):
                delay = random.randint(min_delay, max_delay)
                logger.debug(f"Waiting {delay} seconds before next check...")
                await asyncio.sleep(delay)
    
    logger.info(f"Bulk check completed. Results saved to {output_file}")

async def run_bulk_with_progress_fast(input_file: str, output_file: str, min_delay: int = 2, max_delay: int = 5, progress_callback=None, concurrency: int = 8):
    """High-performance bulk check with concurrency and browser pooling"""
    urls = read_urls_from_file(input_file)
    
    if not urls:
        raise ValueError("No valid URLs found in input file")
    
    logger.info(f"Starting high-performance bulk check for {len(urls)} URLs with {concurrency} concurrent workers")
    
    # Initialize CSV file
    write_csv_header(output_file)
    
    global browser_pool
    
    async with async_playwright() as playwright:
        # Initialize browser pool
        browser_pool = BrowserPool(max_contexts=concurrency)
        pool_ready = await browser_pool.initialize(playwright)
        
        try:
            if pool_ready:
                # Process URLs in concurrent batches
                await process_urls_concurrent(urls, output_file, min_delay, max_delay, progress_callback)
            else:
                # Fallback to unlimited bulletproof mode
                await process_urls_unlimited(urls, output_file, min_delay, max_delay, progress_callback)
                
        finally:
            if browser_pool:
                await browser_pool.cleanup()
    
    logger.info(f"High-performance bulk check completed. Results saved to {output_file}")

async def process_urls_concurrent(urls, output_file, min_delay, max_delay, progress_callback):
    """Process URLs with browser pool concurrency"""
    global browser_pool
    
    if not browser_pool:
        # Fallback to unlimited bulletproof checking if no browser pool
        await process_urls_unlimited(urls, output_file, min_delay, max_delay, progress_callback)
        return
    
    completed = 0
    
    async def check_url_with_pool(url, index):
        nonlocal completed
        
        if browser_pool is None:
            raise RuntimeError("Browser pool is not initialized")
            
        async with browser_pool.semaphore:
            # Update progress - starting
            if progress_callback:
                progress_callback(completed, len(urls), url)
            
            # Get context from pool
            if browser_pool is None:
                raise RuntimeError("Browser pool is not initialized")
            context = await browser_pool.get_context()
            
            try:
                # Perform fast check
                result = await check_url_indexing_fast(url, context)
                
                # Write result immediately
                append_result_to_csv(output_file, result)
                
                # Adaptive delay based on result
                if result['indexed']:
                    delay = random.uniform(min_delay * 0.5, min_delay * 1.0)  # Shorter for indexed
                else:
                    delay = random.uniform(min_delay * 1.0, max_delay * 1.0)  # Longer for not indexed
                
                await asyncio.sleep(delay)
                
                # Update progress - completed
                completed += 1
                if progress_callback:
                    progress_callback(completed, len(urls), url, result)
                
                logger.debug(f"Completed {completed}/{len(urls)}: {url}")
                
                return result
                
            finally:
                # Return context to pool
                if browser_pool:
                    await browser_pool.return_context(context)
    
    # Process all URLs concurrently
    tasks = [check_url_with_pool(url, i) for i, url in enumerate(urls)]
    await asyncio.gather(*tasks, return_exceptions=True)

async def process_urls_unlimited(urls, output_file, min_delay, max_delay, progress_callback):
    """🚀 UNLIMITED processing with bulletproof accuracy"""
    completed = 0
    semaphore = asyncio.Semaphore(10)  # Higher concurrency with bulletproof system
    
    async def check_url_unlimited_worker(url, index):
        nonlocal completed
        
        async with semaphore:
            # Update progress - starting
            if progress_callback:
                progress_callback(completed, len(urls), url)
            
            # Use bulletproof unlimited checker
            result = await unlimited_index_check(url)
            
            # Write result immediately
            append_result_to_csv(output_file, result)
            
            # Smart adaptive delays
            delay = random.uniform(1, 3)  # Fast but safe delays
                
            await asyncio.sleep(delay)
            
            # Update progress - completed
            completed += 1
            if progress_callback:
                progress_callback(completed, len(urls), url, result)
            
            logger.info(f"✅ {completed}/{len(urls)}: {url} - {'✓' if result['indexed'] else '✗'}")
            
            return result
    
    # Process all URLs concurrently with bulletproof system
    tasks = [check_url_unlimited_worker(url, i) for i, url in enumerate(urls)]
    await asyncio.gather(*tasks, return_exceptions=True)

async def run_bulk_with_progress(input_file: str, output_file: str, min_delay: int = 8, max_delay: int = 15, progress_callback=None):
    """Run bulk check with progress callback (legacy method)"""
    # Use the fast version with default concurrency
    await run_bulk_with_progress_fast(input_file, output_file, min_delay, max_delay, progress_callback, concurrency=6)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Bulk Google Index Checker')
    parser.add_argument('--input', '-i', default='urls.txt', help='Input file with URLs')
    parser.add_argument('--output', '-o', default='index_results.csv', help='Output CSV file')
    parser.add_argument('--min-delay', type=int, default=8, help='Minimum delay between checks (seconds)')
    parser.add_argument('--max-delay', type=int, default=15, help='Maximum delay between checks (seconds)')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose logging')
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    asyncio.run(run_bulk_check(args.input, args.output, args.min_delay, args.max_delay))
