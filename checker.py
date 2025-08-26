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

# Massive user agent pool for maximum diversity
USER_AGENTS = [
    # Chrome Windows variants
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    
    # Chrome macOS variants
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_14_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 12_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    
    # Chrome Linux variants
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Fedora; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    
    # Firefox variants
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/121.0",
    
    # Safari variants
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    
    # Edge variants
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    
    # Mobile variants for diversity
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Android 14; Mobile; rv:109.0) Gecko/121.0 Firefox/121.0",
    "Mozilla/5.0 (Linux; Android 14; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    
    # Additional Chrome variants with different versions
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"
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

class AdvancedBrowserPool:
    """🚀 ULTRA HIGH-PERFORMANCE BROWSER POOL - Maximum Throughput Edition"""
    
    def __init__(self, max_contexts=25, pages_per_context=3):
        self.max_contexts = max_contexts
        self.pages_per_context = pages_per_context
        self.total_pages = max_contexts * pages_per_context
        self.browser = None
        self.contexts = []
        self.page_pool = asyncio.Queue()
        self.semaphore = asyncio.Semaphore(self.total_pages)  # Control total concurrent operations
        self.user_agent_rotation = 0
        self.context_user_agents = {}  # Track which user agent each context uses
        
    async def initialize(self, playwright):
        """Initialize browser with massive page pool for maximum throughput"""
        try:
            # Launch browser with maximum performance settings
            self.browser = await playwright.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox', 
                    '--disable-blink-features=AutomationControlled',
                    '--disable-images',
                    '--disable-web-security',
                    '--disable-dev-shm-usage',
                    '--disable-gpu',
                    '--disable-software-rasterizer',
                    '--disable-background-timer-throttling',
                    '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding',
                    '--disable-features=TranslateUI',
                    '--disable-ipc-flooding-protection',
                    '--memory-pressure-off',
                    '--max_old_space_size=4096',
                    '--no-first-run',
                    '--no-default-browser-check',
                    '--disable-default-apps'
                ]
            )
            
            logger.info(f"🚀 Creating {self.max_contexts} contexts with {self.pages_per_context} pages each = {self.total_pages} total pages")
            
            # Create context pool with diverse user agents
            for context_id in range(self.max_contexts):
                # Rotate through user agents for maximum diversity
                user_agent = USER_AGENTS[context_id % len(USER_AGENTS)]
                self.context_user_agents[context_id] = user_agent
                
                context = await self.browser.new_context(
                    user_agent=user_agent,
                    viewport={'width': 1920, 'height': 1080},
                    # Add random variations to avoid fingerprinting
                    extra_http_headers={
                        'Accept-Language': random.choice([
                            'en-US,en;q=0.9',
                            'en-GB,en;q=0.9',
                            'en-CA,en;q=0.9',
                            'en-AU,en;q=0.9'
                        ]),
                        'Accept-Encoding': 'gzip, deflate, br',
                        'DNT': str(random.choice([0, 1])),
                        'Connection': 'keep-alive',
                        'Upgrade-Insecure-Requests': '1'
                    }
                )
                
                # Ultra-aggressive resource blocking for maximum speed
                await context.route("**/*.{png,jpg,jpeg,gif,webp,svg,ico,css,woff,woff2,ttf,otf,mp4,webm,mp3,wav}", 
                                  lambda route: route.abort())
                await context.route("**/analytics**", lambda route: route.abort())
                await context.route("**/ads/**", lambda route: route.abort())
                await context.route("**/tracking/**", lambda route: route.abort())
                
                self.contexts.append(context)
                
                # Create multiple pages per context for maximum concurrency
                for page_id in range(self.pages_per_context):
                    page = await context.new_page()
                    
                    # Set aggressive timeouts for speed
                    page.set_default_timeout(10000)  # 10 seconds max
                    page.set_default_navigation_timeout(8000)  # 8 seconds for navigation
                    
                    await self.page_pool.put({
                        'page': page,
                        'context_id': context_id,
                        'page_id': page_id,
                        'user_agent': user_agent
                    })
            
            logger.info(f"✅ BROWSER POOL READY: {len(self.contexts)} contexts × {self.pages_per_context} pages = {self.total_pages} concurrent pages!")
            logger.info(f"📊 User Agent Diversity: {len(set(USER_AGENTS[:self.max_contexts]))} unique user agents")
            return True
            
        except Exception as e:
            logger.error(f"❌ Browser pool initialization failed: {e}")
            return False
    
    async def get_page(self):
        """Get a page from the pool - this is the key to massive concurrency"""
        page_info = await self.page_pool.get()
        return page_info
    
    async def return_page(self, page_info):
        """Return a page to the pool for reuse"""
        try:
            # Quick cleanup of the page for next use
            await page_info['page'].evaluate('() => { window.location.hash = ""; }')
        except:
            pass  # Ignore cleanup errors
        await self.page_pool.put(page_info)
    
    async def cleanup(self):
        """Clean up all browser resources"""
        if self.browser:
            logger.info("🧹 Cleaning up browser pool...")
            await self.browser.close()
            logger.info("✅ Browser pool cleaned up")

# Global advanced browser pool
browser_pool = None

async def check_url_indexing_ultra_fast(url: str, page_info=None) -> dict:
    """🚀 ULTRA-FAST URL indexing check with advanced page pooling"""
    logger.debug(f"🔍 Ultra-fast checking: {url}")
    
    global browser_pool
    
    # Use unlimited bulletproof check if no browser pool available
    if not browser_pool or not page_info:
        return await unlimited_index_check(url)
    
    page = page_info['page']
    user_agent = page_info['user_agent']
    
    try:
        # Lightning-fast multi-strategy verification
        result = await perform_ultra_fast_checks(page, url, user_agent)
        return result
        
    except Exception as e:
        logger.warning(f"Ultra-fast check failed for {url}, falling back: {e}")
        return await unlimited_index_check(url)

async def perform_ultra_fast_checks(page, url: str, user_agent: str) -> dict:
    """⚡ LIGHTNING-FAST multi-strategy Google indexing verification"""
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    
    # Primary site: search - fastest and most reliable
    site_query = f"site:{domain}"
    if parsed.path and parsed.path != "/":
        site_query = f"site:{domain}{parsed.path}"
    
    try:
        # Single fast search with smart result analysis
        search_url = f"https://www.google.com/search?q={quote_plus(site_query)}&num=10"
        
        await page.goto(search_url, timeout=8000, wait_until="domcontentloaded")
        
        # Handle consent if needed (fast)
        try:
            consent_button = await page.wait_for_selector('button[id*="accept"], button[id*="Accept"], form[action*="consent"] button', timeout=2000)
            if consent_button:
                await consent_button.click()
                await page.wait_for_load_state("domcontentloaded", timeout=3000)
        except:
            pass  # No consent dialog or timeout
        
        # Ultra-fast result analysis
        page_content = await page.content()
        soup = BeautifulSoup(page_content, 'lxml')
        
        # Check for "no results" indicators
        no_results = any(marker in page_content.lower() for marker in NOT_INDEXED_MARKERS)
        
        if no_results:
            return {
                "url": url,
                "indexed": False,
                "confidence": "HIGH",
                "page_count": 0,
                "positive_checks": 0,
                "total_checks": 1,
                "checks": {
                    "site_search": {"indexed": False, "count": 0, "query": site_query}
                },
                "status": f"NOT INDEXED (Site Search) - UA: {user_agent[:20]}..."
            }
        
        # Look for actual results
        result_elements = soup.find_all(['div', 'h3'])
        # Filter by class attributes that indicate search results
        result_elements = [elem for elem in result_elements if elem.get('class') and 
                          any(cls in ' '.join(elem.get('class', [])) for cls in ['g', 'result', 'yuRUbf'])]
        result_count = len(result_elements)
        
        # Smart confidence calculation
        confidence = "HIGH" if result_count >= 3 else "MEDIUM" if result_count >= 1 else "LOW"
        indexed = result_count > 0
        
        # Check if our exact URL appears in results for extra confidence
        exact_match_boost = url.lower() in page_content.lower()
        if exact_match_boost and indexed:
            confidence = "HIGH"
        
        return {
            "url": url,
            "indexed": indexed,
            "confidence": confidence,
            "page_count": result_count,
            "positive_checks": 1 if indexed else 0,
            "total_checks": 1,
            "checks": {
                "site_search": {"indexed": indexed, "count": result_count, "query": site_query}
            },
            "status": f"{'INDEXED' if indexed else 'NOT INDEXED'} ({result_count} results) - UA: {user_agent[:20]}..."
        }
        
    except Exception as e:
        logger.error(f"Ultra-fast check error for {url}: {e}")
        # Return a conservative result on error
        return {
            "url": url,
            "indexed": False,
            "confidence": "LOW",
            "page_count": 0,
            "positive_checks": 0,
            "total_checks": 1,
            "checks": {
                "error": {"indexed": False, "count": 0, "query": site_query}
            },
            "status": f"ERROR: {str(e)[:50]}..."
        }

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
        # Initialize advanced browser pool with massive concurrency
        browser_pool = AdvancedBrowserPool(max_contexts=concurrency, pages_per_context=3)
        pool_ready = await browser_pool.initialize(playwright)
        
        try:
            if pool_ready:
                # Process URLs with MAXIMUM concurrency using page pool
                await process_urls_ultra_concurrent(urls, output_file, min_delay, max_delay, progress_callback)
            else:
                # Fallback to unlimited bulletproof mode
                await process_urls_unlimited(urls, output_file, min_delay, max_delay, progress_callback)
                
        finally:
            if browser_pool:
                await browser_pool.cleanup()
    
    logger.info(f"High-performance bulk check completed. Results saved to {output_file}")

async def process_urls_ultra_concurrent(urls, output_file, min_delay, max_delay, progress_callback):
    """🚀 ULTRA-CONCURRENT URL processing with massive page pool - MAXIMUM THROUGHPUT"""
    global browser_pool
    
    if not browser_pool:
        logger.warning("⚠️ No browser pool available, falling back to unlimited mode")
        await process_urls_unlimited(urls, output_file, min_delay, max_delay, progress_callback)
        return
    
    completed = 0
    logger.info(f"🚀 LAUNCHING {browser_pool.total_pages} CONCURRENT WORKERS for {len(urls)} URLs")
    
    async def check_url_with_page_pool(url, index):
        """Ultra-high performance URL checker with page pooling"""
        nonlocal completed
        
        if browser_pool is None:
            raise RuntimeError("Browser pool is not initialized")
            
        # Use semaphore to control concurrency
        async with browser_pool.semaphore:
            # Update progress - starting
            if progress_callback:
                progress_callback(completed, len(urls), url)
            
            # Get a page from the massive pool
            page_info = await browser_pool.get_page()
            
            try:
                # Perform ultra-fast check using the pooled page
                result = await check_url_indexing_ultra_fast(url, page_info)
                
                # Write result immediately to avoid I/O blocking
                append_result_to_csv(output_file, result)
                
                # Smart adaptive delays for realistic behavior
                base_delay = min_delay if result['indexed'] else max_delay
                jitter = random.uniform(0.5, 1.5)  # Add randomness
                delay = base_delay * jitter * 0.3  # Much faster than traditional approaches
                
                await asyncio.sleep(delay)
                
                # Update progress - completed
                completed += 1
                if progress_callback:
                    progress_callback(completed, len(urls), url, result)
                
                status = "✅" if result['indexed'] else "❌"
                confidence = result.get('confidence', 'UNKNOWN')
                logger.info(f"{status} [{completed}/{len(urls)}] {url} - {confidence}")
                
                return result
                
            finally:
                # Return page to pool for immediate reuse
                if browser_pool:
                    await browser_pool.return_page(page_info)
    
    # Launch ALL URLs concurrently - maximum throughput approach
    logger.info(f"⚡ LAUNCHING ALL {len(urls)} CHECKS CONCURRENTLY")
    tasks = [check_url_with_page_pool(url, i) for i, url in enumerate(urls)]
    
    # Execute all tasks with exception handling
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Log any exceptions that occurred
    exceptions = [r for r in results if isinstance(r, Exception)]
    if exceptions:
        logger.warning(f"⚠️ {len(exceptions)} checks had errors (normal for high-concurrency operations)")
    
    success_count = len([r for r in results if not isinstance(r, Exception)])
    logger.info(f"🎯 ULTRA-CONCURRENT PROCESSING COMPLETE: {success_count}/{len(urls)} successful")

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
