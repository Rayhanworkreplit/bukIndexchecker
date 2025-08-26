"""
🎯 ACCURATE GOOGLE-ONLY INDEX CHECKER
Simple, Direct Google Search • Real Results Only
"""

import time
import csv
import logging
import re
import random
from urllib.parse import urlparse, quote_plus
import requests
from bs4 import BeautifulSoup
import concurrent.futures

logger = logging.getLogger(__name__)

# Simple user agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

class AccurateGoogleChecker:
    """Accurate Google-only index checker"""
    
    def __init__(self, max_workers=10):
        self.max_workers = max_workers
    
    def check_url_simple(self, url: str) -> dict:
        """Check URL with simple Google site: search"""
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        
        # Use simple site: search for most accurate results
        query = f"site:{domain}"
        
        try:
            # Create session for this check
            session = requests.Session()
            session.headers.update({
                'User-Agent': random.choice(USER_AGENTS),
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive'
            })
            
            search_url = f"https://www.google.com/search?q={quote_plus(query)}&num=20&hl=en"
            
            response = session.get(search_url, timeout=15)
            
            # Handle different response codes
            if response.status_code == 429:
                return {
                    "url": url,
                    "indexed": False,
                    "confidence": "RATE_LIMITED",
                    "status": "Rate limited by Google"
                }
            
            if response.status_code != 200:
                return {
                    "url": url,
                    "indexed": False,
                    "confidence": "ERROR",
                    "status": f"HTTP {response.status_code}"
                }
            
            # Parse the response
            soup = BeautifulSoup(response.text, 'html.parser')
            content_lower = response.text.lower()
            
            # Check for clear "no results" indicators
            no_results_indicators = [
                "did not match any documents",
                "no results found",
                "make sure all words are spelled correctly",
                "your search did not match any documents"
            ]
            
            has_no_results = any(indicator in content_lower for indicator in no_results_indicators)
            
            if has_no_results:
                return {
                    "url": url,
                    "indexed": False,
                    "confidence": "HIGH",
                    "status": "NOT INDEXED - No results found"
                }
            
            # Look for actual search results
            result_containers = soup.find_all(['div', 'h3'], class_=lambda x: x and any(
                cls in str(x) for cls in ['g ', 'yuRUbf', 'tF2Cxc']
            ))
            
            # Count results that contain our domain
            relevant_results = 0
            for container in result_containers:
                container_text = container.get_text().lower()
                container_html = str(container).lower()
                
                if domain.lower() in container_text or domain.lower() in container_html:
                    relevant_results += 1
            
            # Simple logic: if we found relevant results, it's indexed
            if relevant_results > 0:
                return {
                    "url": url,
                    "indexed": True,
                    "confidence": "HIGH",
                    "status": f"INDEXED - Found {relevant_results} results"
                }
            else:
                # Check if there are any results at all (might be indexed but not showing our domain clearly)
                all_results = soup.find_all('h3')
                if len(all_results) > 0:
                    return {
                        "url": url,
                        "indexed": True,
                        "confidence": "MEDIUM",
                        "status": f"INDEXED - Found general results for domain"
                    }
                else:
                    return {
                        "url": url,
                        "indexed": False,
                        "confidence": "HIGH",
                        "status": "NOT INDEXED - No search results"
                    }
            
        except requests.exceptions.RequestException as e:
            return {
                "url": url,
                "indexed": False,
                "confidence": "ERROR",
                "status": f"Request error: {str(e)}"
            }
        except Exception as e:
            return {
                "url": url,
                "indexed": False,
                "confidence": "ERROR",
                "status": f"Error: {str(e)}"
            }
    
    def bulk_check_urls(self, urls: list, output_file: str, progress_callback=None):
        """Bulk check URLs with simple threading"""
        logger.info(f"Starting accurate Google check for {len(urls)} URLs")
        
        # Write CSV header
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['url', 'indexed', 'confidence', 'status', 'timestamp'])
        
        completed = 0
        
        def check_single_url(url):
            nonlocal completed
            
            try:
                if progress_callback:
                    progress_callback(completed, len(urls), url)
                
                result = self.check_url_simple(url)
                
                # Write result to CSV
                timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
                with open(output_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        result['url'],
                        result['indexed'],
                        result['confidence'],
                        result['status'],
                        timestamp
                    ])
                
                completed += 1
                
                if progress_callback:
                    progress_callback(completed, len(urls), url, result)
                
                # Log result
                status_icon = "✅" if result['indexed'] else "❌"
                logger.info(f"{status_icon} [{completed}/{len(urls)}] {url} - {result['status']}")
                
                # Delay between requests
                time.sleep(random.uniform(2.0, 4.0))
                
                return result
                
            except Exception as e:
                logger.error(f"Error checking {url}: {e}")
                completed += 1
                return {
                    "url": url,
                    "indexed": False,
                    "confidence": "ERROR",
                    "status": f"Exception: {str(e)}"
                }
        
        # Process URLs with limited concurrency to avoid rate limiting
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(self.max_workers, 5)) as executor:
            results = list(executor.map(check_single_url, urls))
        
        success_count = sum(1 for r in results if r['confidence'] != 'ERROR')
        indexed_count = sum(1 for r in results if r['indexed'])
        
        logger.info(f"Google check completed: {success_count}/{len(urls)} successful, {indexed_count} indexed")

def run_accurate_google_check(input_file: str, output_file: str, progress_callback=None, concurrency: int = 10):
    """Run accurate Google-only bulk URL checking"""
    
    # Read URLs from file
    urls = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Add protocol if missing
            if not line.startswith(('http://', 'https://')):
                line = 'https://' + line
            
            urls.append(line)
    
    if not urls:
        raise ValueError("No valid URLs found in input file")
    
    # Use conservative concurrency to avoid rate limiting
    checker = AccurateGoogleChecker(max_workers=min(concurrency, 5))
    checker.bulk_check_urls(urls, output_file, progress_callback)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Accurate Google-Only Index Checker')
    parser.add_argument('--input', '-i', default='urls.txt', help='Input file with URLs')
    parser.add_argument('--output', '-o', default='accurate_results.csv', help='Output CSV file')
    parser.add_argument('--concurrency', '-c', type=int, default=5, help='Number of concurrent workers')
    
    args = parser.parse_args()
    
    run_accurate_google_check(args.input, args.output, concurrency=args.concurrency)