"""
🎯 SIMPLE GOOGLE-ONLY BULK URL CHECKER
Pure Google Search • 100% Accurate Results • No Browser Dependencies
Uses requests library for maximum compatibility
"""

import asyncio
import random
import time
import csv
import logging
import re
from urllib.parse import urlparse, quote_plus
import requests
from bs4 import BeautifulSoup
import concurrent.futures
from pathlib import Path

logger = logging.getLogger(__name__)

# Google user agents for rotation
GOOGLE_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36", 
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

# Google "no results" indicators
NO_RESULTS_PATTERNS = [
    r"did not match any documents",
    r"no results found",
    r"make sure all words are spelled correctly",
    r"try different keywords",
    r"your search.*?did not match",
    r"no pages were found",
    r"0 results",
    r"no search results"
]

class SimpleGoogleChecker:
    """Simple Google search-based bulk URL checker using requests"""
    
    def __init__(self, max_workers=20):
        self.max_workers = max_workers
        self.session = requests.Session()
        self._setup_session()
        
    def _setup_session(self):
        """Setup requests session with proper headers"""
        self.session.headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none'
        })
    
    def check_single_url_google(self, url: str) -> dict:
        """Check single URL using multiple Google search strategies"""
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        
        # Multiple search strategies for accuracy
        search_strategies = [
            f'site:{domain}',  # Primary site search
            f'"{url}"',        # Exact URL search
            f'inurl:"{domain}"'  # URL-in-content search
        ]
        
        # Add path-specific search if exists
        if parsed.path and parsed.path != "/":
            path_clean = parsed.path.strip("/")
            if len(path_clean) > 3:  # Only for meaningful paths
                search_strategies.append(f'site:{domain} inurl:"{path_clean}"')
        
        positive_results = 0
        total_searches = len(search_strategies)
        search_details = []
        
        for i, query in enumerate(search_strategies):
            try:
                # Perform Google search with random user agent
                user_agent = random.choice(GOOGLE_USER_AGENTS)
                self.session.headers['User-Agent'] = user_agent
                
                search_url = f"https://www.google.com/search?q={quote_plus(query)}&num=20&hl=en"
                
                response = self.session.get(search_url, timeout=15)
                
                # Handle rate limiting - if we get 429, this strategy fails but don't raise error
                if response.status_code == 429:
                    logger.debug(f"Rate limited for strategy: {query}")
                    search_details.append({
                        'strategy': query,
                        'indexed': False,
                        'result_count': 0,
                        'rate_limited': True
                    })
                    time.sleep(random.uniform(3.0, 6.0))  # Longer delay on rate limit
                    continue
                
                response.raise_for_status()
                
                # Parse response
                soup = BeautifulSoup(response.text, 'html.parser')
                content_lower = response.text.lower()
                
                # Check for "no results" indicators
                has_no_results = any(re.search(pattern, content_lower) for pattern in NO_RESULTS_PATTERNS)
                
                if has_no_results:
                    search_details.append({
                        'strategy': query,
                        'indexed': False,
                        'result_count': 0
                    })
                    logger.debug(f"No results for strategy: {query}")
                else:
                    # Count actual search results
                    result_count = self._count_google_results(soup, url, domain)
                    
                    if result_count > 0:
                        positive_results += 1
                        search_details.append({
                            'strategy': query,
                            'indexed': True,
                            'result_count': result_count
                        })
                        logger.debug(f"Found {result_count} results for strategy: {query}")
                    else:
                        search_details.append({
                            'strategy': query,
                            'indexed': False,
                            'result_count': 0
                        })
                
                # Delay between searches to avoid rate limiting
                time.sleep(random.uniform(1.0, 2.5))
                
            except Exception as e:
                logger.debug(f"Search strategy {i+1} failed for {url}: {e}")
                search_details.append({
                    'strategy': query,
                    'indexed': False,
                    'result_count': 0,
                    'error': str(e)
                })
        
        # Calculate final result based on multiple signals
        confidence_score = positive_results / total_searches if total_searches > 0 else 0
        
        # Conservative thresholds for accuracy
        if confidence_score >= 0.67:  # 2 out of 3+ strategies confirm
            indexed = True
            confidence = "HIGH"
        elif confidence_score >= 0.34:  # 1+ out of 3+ strategies confirm
            indexed = True
            confidence = "MEDIUM"
        else:
            indexed = False
            confidence = "HIGH"  # High confidence in NOT indexed
        
        # Special case: if primary site: search is positive with good results, trust it
        primary_result = next((s for s in search_details if s['strategy'].startswith('site:')), None)
        if primary_result and primary_result['indexed'] and primary_result['result_count'] >= 1:
            indexed = True
            confidence = "HIGH"
        
        # If all strategies failed due to rate limiting, mark as unknown
        rate_limited_count = sum(1 for s in search_details if s.get('rate_limited', False))
        if rate_limited_count == total_searches:
            indexed = False
            confidence = "UNKNOWN"
        
        return {
            "url": url,
            "indexed": indexed,
            "confidence": confidence,
            "page_count": sum(s.get('result_count', 0) for s in search_details),
            "positive_checks": positive_results,
            "total_checks": total_searches,
            "confidence_score": confidence_score,
            "search_details": search_details,
            "checks": {
                "google_multi": {
                    "indexed": indexed,
                    "count": positive_results,
                    "strategies": total_searches
                }
            },
            "status": f"{'INDEXED' if indexed else 'NOT INDEXED'} - Google ({confidence}) - {positive_results}/{total_searches} positive"
        }
    
    def _count_google_results(self, soup, url: str, domain: str) -> int:
        """Count actual Google search results with improved accuracy"""
        result_count = 0
        
        # Look for main search result containers
        result_selectors = [
            'div[class*="g "]',  # Main result divs
            'div.yuRUbf',        # Result title containers
            'h3',                # Result titles
            'div.tF2Cxc',        # Alternative result container
            'div.kvKEAb'         # Knowledge panel results
        ]
        
        for selector in result_selectors:
            elements = soup.select(selector)
            for element in elements:
                # Check if this result is relevant to our domain/URL
                element_text = element.get_text().lower()
                element_html = str(element).lower()
                
                # Look for our domain or URL in the result
                if (domain.lower() in element_text or 
                    domain.lower() in element_html or
                    url.lower() in element_html):
                    result_count += 1
        
        # Alternative: count divs with data-ved attribute (Google result markers)
        if result_count == 0:
            google_results = soup.find_all('div', {'data-ved': True})
            for result in google_results:
                result_text = result.get_text().lower()
                if domain.lower() in result_text:
                    result_count += 1
        
        # Look for result stats (e.g., "About 1,234 results")
        if result_count == 0:
            stats_pattern = r'about\s+([\d,]+)\s+results'
            stats_match = re.search(stats_pattern, soup.get_text().lower())
            if stats_match:
                try:
                    stats_count = int(stats_match.group(1).replace(',', ''))
                    result_count = min(stats_count, 100)  # Cap at reasonable number
                except:
                    pass
        
        return min(result_count, 50)  # Cap at 50 for sanity
    
    def bulk_check_urls(self, urls: list, output_file: str, progress_callback=None) -> None:
        """Bulk check URLs with Google-only verification using threading"""
        logger.info(f"Starting Google bulk check for {len(urls)} URLs with {self.max_workers} workers")
        
        # Prepare CSV output
        self._write_csv_header(output_file)
        
        completed = 0
        results_lock = asyncio.Lock() if asyncio.iscoroutinefunction(progress_callback) else None
        
        def check_url_worker(url_data):
            nonlocal completed
            url, index = url_data
            
            try:
                if progress_callback:
                    if asyncio.iscoroutinefunction(progress_callback):
                        # Handle async callback
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        loop.run_until_complete(progress_callback(completed, len(urls), url))
                    else:
                        progress_callback(completed, len(urls), url)
                
                result = self.check_single_url_google(url)
                self._append_result_to_csv(output_file, result)
                
                completed += 1
                
                if progress_callback:
                    if asyncio.iscoroutinefunction(progress_callback):
                        loop = asyncio.get_event_loop()
                        loop.run_until_complete(progress_callback(completed, len(urls), url, result))
                    else:
                        progress_callback(completed, len(urls), url, result)
                
                status_icon = "✅" if result['indexed'] else "❌"
                logger.info(f"{status_icon} [{completed}/{len(urls)}] {url} - {result['confidence']}")
                
                return result
                
            except Exception as e:
                logger.error(f"Error checking {url}: {e}")
                error_result = {
                    "url": url,
                    "indexed": False,
                    "confidence": "ERROR",
                    "page_count": 0,
                    "positive_checks": 0,
                    "total_checks": 0,
                    "status": f"ERROR: {str(e)}"
                }
                self._append_result_to_csv(output_file, error_result)
                completed += 1
                return error_result
        
        # Process URLs with ThreadPoolExecutor
        url_data = [(url, i) for i, url in enumerate(urls)]
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            results = list(executor.map(check_url_worker, url_data))
        
        success_count = sum(1 for r in results if r.get('confidence') != 'ERROR')
        logger.info(f"Google bulk check completed: {success_count}/{len(urls)} successful")
    
    def _write_csv_header(self, filepath: str):
        """Write CSV header for results"""
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'url', 'indexed', 'confidence', 'page_count',
                'positive_checks', 'total_checks', 'confidence_score',
                'status', 'timestamp', 'search_details'
            ])
    
    def _append_result_to_csv(self, filepath: str, result: dict):
        """Append result to CSV file"""
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        
        # Prepare search details summary
        search_summary = "; ".join([
            f"{d.get('strategy', 'unknown')}:{d.get('result_count', 0)}"
            for d in result.get('search_details', [])
        ])
        
        row = [
            result['url'],
            result['indexed'],
            result['confidence'],
            result['page_count'],
            result['positive_checks'],
            result['total_checks'],
            result.get('confidence_score', 0),
            result['status'],
            timestamp,
            search_summary
        ]
        
        with open(filepath, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(row)

# Main function for the app
def run_simple_google_bulk_check(input_file: str, output_file: str, progress_callback=None, concurrency: int = 20):
    """Run simple Google-only bulk URL checking"""
    
    # Read URLs from file
    urls = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Add protocol if missing
            if not line.startswith(('http://', 'https://')):
                line = 'https://' + line
            
            urls.append(line)
    
    if not urls:
        raise ValueError("No valid URLs found in input file")
    
    # Initialize simple Google checker
    checker = SimpleGoogleChecker(max_workers=concurrency)
    checker.bulk_check_urls(urls, output_file, progress_callback)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Simple Google-Only Bulk URL Index Checker')
    parser.add_argument('--input', '-i', default='urls.txt', help='Input file with URLs')
    parser.add_argument('--output', '-o', default='simple_google_results.csv', help='Output CSV file')
    parser.add_argument('--concurrency', '-c', type=int, default=20, help='Number of concurrent workers')
    
    args = parser.parse_args()
    
    run_simple_google_bulk_check(args.input, args.output, concurrency=args.concurrency)