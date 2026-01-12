"""
SMART SERP COMPETITOR ANALYSIS - UK Edition with Extended Website Tracking
==========================================================================
Intelligent SERP scraper specifically configured for UK market that:
1. Fetches top 10 competitor positions
2. Additionally tracks your website's position even if outside top 10 (up to position 100)
3. Uses Google Custom Search API (100 free/day)
4. Falls back to paid SERP APIs if configured
5. Uses stealth scraping for remaining URLs
6. Maintains progress across days for large keyword lists

Features:
- UK market focus (google.co.uk)
- Extended target website position tracking
- Interactive credential setup
- Automatic quota management
- Daily progress tracking
- Resume capability
- Multiple fallback strategies
"""

import pandas as pd
import time
import random
import json
import os
import sys
from datetime import datetime, timedelta
from urllib.parse import quote, urlparse, unquote, parse_qs
from pathlib import Path
import requests

# Optional imports - will check availability
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

try:
    from fake_useragent import UserAgent
    FAKE_UA_AVAILABLE = True
except ImportError:
    FAKE_UA_AVAILABLE = False

try:
    import cloudscraper
    CLOUDSCRAPER_AVAILABLE = True
except ImportError:
    CLOUDSCRAPER_AVAILABLE = False


# ============================================================================
# CONFIGURATION & CONSTANTS
# ============================================================================

PROGRESS_FOLDER = 'serp_progress'
CONFIG_FILE = 'serp_config.json'
LOG_FILE = 'serp_scraper.log'

# API Quotas
GOOGLE_CSE_FREE_QUOTA = 100
GOOGLE_CSE_PAID_QUOTA = 10000

# Delay settings
API_DELAY = 0.5
SCRAPE_DELAY_MIN = 15
SCRAPE_DELAY_MAX = 25

# Extended search settings for target website tracking
MAX_SEARCH_DEPTH = 100


def get_progress_file(input_file):
    """Generate unique progress file name based on input file"""
    if not os.path.exists(PROGRESS_FOLDER):
        os.makedirs(PROGRESS_FOLDER)
    
    base_name = os.path.splitext(os.path.basename(input_file))[0]
    safe_name = "".join(c for c in base_name if c.isalnum() or c in ('_', '-')).strip()
    
    return os.path.join(PROGRESS_FOLDER, f'progress_{safe_name}.json')


# ============================================================================
# LOGGING
# ============================================================================

def log(message, level="INFO"):
    """Write to both console and log file"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_message = f"[{timestamp}] [{level}] {message}"
    print(log_message)
    
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_message + '\n')
    except:
        pass


def print_banner():
    """Print welcome banner"""
    print("\n" + "=" * 70)
    print("🔍 SMART SERP COMPETITOR ANALYSIS - UK Edition")
    print("=" * 70)
    print("🇬🇧 UK Market Focus | 📍 Extended Website Position Tracking")
    print("=" * 70 + "\n")


def print_section(title):
    """Print section header"""
    print(f"\n{'─' * 60}")
    print(f"📌 {title}")
    print('─' * 60)


# ============================================================================
# CONFIGURATION MANAGEMENT
# ============================================================================

CREDENTIALS_FILE = 'credentials.txt'

def load_credentials_file():
    """Load credentials from credentials.txt if it exists"""
    creds = {}
    
    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if '=' in line and not line.startswith('#'):
                        key, value = line.split('=', 1)
                        creds[key.strip().lower()] = value.strip()
            
            if creds:
                log(f"✅ Loaded credentials from {CREDENTIALS_FILE}")
        except Exception as e:
            log(f"Error reading credentials file: {e}", "WARNING")
    
    return creds


def load_config():
    """Load saved configuration"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}


def save_config(config):
    """Save configuration"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        log("Configuration saved")
    except Exception as e:
        log(f"Error saving config: {e}", "ERROR")


def setup_credentials():
    """Interactive credential setup"""
    print_section("CREDENTIAL SETUP")
    
    config = load_config()
    file_creds = load_credentials_file()
    
    # Ask about Google Custom Search API
    print("\n📘 GOOGLE CUSTOM SEARCH API")
    print("   Free tier: 100 queries/day")
    print("   Paid tier: 10,000 queries for $5")
    print("   Setup: https://developers.google.com/custom-search/v1/introduction")
    print("\n   ⚠️  IMPORTANT: Configure your PSE for UK results:")
    print("   1. Go to https://programmablesearchengine.google.com/")
    print("   2. Select your search engine")
    print("   3. Scroll to 'Search features' > 'Region'")
    print("   4. Select 'United Kingdom' from dropdown")
    print("   5. Toggle 'Region-restricted results' to ON")
    print("   This ensures you get UK-specific results!")
    
    # Auto-detect from credentials.txt
    if file_creds.get('api_key') and file_creds.get('cx'):
        print(f"\n   ✅ Found credentials in {CREDENTIALS_FILE}!")
        print(f"   API Key: {file_creds['api_key'][:10]}...{file_creds['api_key'][-4:]}")
        print(f"   CX: {file_creds['cx']}")
        
        use_file_creds = input("\n   Use these credentials? (yes/no): ").strip().lower()
        
        if use_file_creds in ('yes', 'y'):
            config['google_cse'] = {
                'enabled': True,
                'api_key': file_creds['api_key'],
                'cx': file_creds['cx'],
                'paid': input("   Do you have paid quota? (yes/no): ").strip().lower() == 'yes'
            }
            
            print("\n   📋 PSE Configuration Check:")
            pse_configured = input("   Have you set your PSE region to UK with region-restriction ON? (yes/no): ").strip().lower()
            if pse_configured not in ('yes', 'y'):
                print("\n   ⚠️  WARNING: For accurate UK results, please configure your PSE:")
                print("   1. Visit: https://programmablesearchengine.google.com/")
                print("   2. Edit your search engine")
                print("   3. Set Region: United Kingdom")
                print("   4. Enable 'Region-restricted results'")
                input("\n   Press Enter once you've done this...")
            
            if config['google_cse']['paid']:
                config['google_cse']['daily_quota'] = GOOGLE_CSE_PAID_QUOTA
            else:
                config['google_cse']['daily_quota'] = GOOGLE_CSE_FREE_QUOTA
        else:
            use_google_cse = 'yes'
    else:
        use_google_cse = input("\n❓ Do you have Google Custom Search API credentials? (yes/no): ").strip().lower()
    
    # Manual entry if not loaded from file
    if 'google_cse' not in config or not config['google_cse'].get('enabled'):
        if 'use_google_cse' in dir() and use_google_cse in ('yes', 'y'):
            config['google_cse'] = {
                'enabled': True,
                'api_key': input("   Enter your API Key: ").strip(),
                'cx': input("   Enter your Search Engine ID (cx): ").strip(),
                'paid': input("   Do you have paid quota? (yes/no): ").strip().lower() == 'yes'
            }
            
            print("\n   📋 PSE Configuration Check:")
            pse_configured = input("   Have you set your PSE region to UK with region-restriction ON? (yes/no): ").strip().lower()
            if pse_configured not in ('yes', 'y'):
                print("\n   ⚠️  WARNING: For accurate UK results, please configure your PSE:")
                print("   1. Visit: https://programmablesearchengine.google.com/")
                print("   2. Edit your search engine")
                print("   3. Set Region: United Kingdom")
                print("   4. Enable 'Region-restricted results'")
                input("\n   Press Enter once you've done this...")
            
            if config['google_cse']['paid']:
                config['google_cse']['daily_quota'] = GOOGLE_CSE_PAID_QUOTA
            else:
                config['google_cse']['daily_quota'] = GOOGLE_CSE_FREE_QUOTA
        elif 'google_cse' not in config:
            config['google_cse'] = {'enabled': False}
    
    # Ask about SERP API services
    print("\n📗 SERP API SERVICES (Optional)")
    print("   SerpAPI, DataForSEO, Bright Data, etc.")
    print("   These handle anti-bot measures automatically")
    
    use_serp_api = input("\n❓ Do you have a SERP API service? (yes/no): ").strip().lower()
    
    if use_serp_api in ('yes', 'y'):
        print("\n   Available services:")
        print("   1. SerpAPI (serpapi.com)")
        print("   2. DataForSEO (dataforseo.com)")
        print("   3. ValueSERP (valueserp.com)")
        print("   4. Other (custom)")
        
        service_choice = input("   Select service (1-4): ").strip()
        
        service_map = {
            '1': 'serpapi',
            '2': 'dataforseo',
            '3': 'valueserp',
            '4': 'custom'
        }
        
        service = service_map.get(service_choice, 'custom')
        
        config['serp_api'] = {
            'enabled': True,
            'service': service,
            'api_key': input(f"   Enter your {service} API Key: ").strip()
        }
        
        if service == 'dataforseo':
            config['serp_api']['login'] = input("   Enter your DataForSEO login: ").strip()
        
        if service == 'custom':
            config['serp_api']['endpoint'] = input("   Enter API endpoint URL: ").strip()
    else:
        config['serp_api'] = {'enabled': False}
    
    # Scraping fallback
    print("\n📙 STEALTH SCRAPING (Fallback)")
    print("   Used when API quotas are exhausted")
    print("   Slower but doesn't require API keys")
    
    use_scraping = input("\n❓ Enable stealth scraping as fallback? (yes/no): ").strip().lower()
    config['scraping'] = {'enabled': use_scraping in ('yes', 'y')}
    
    # Target settings - UK FOCUSED
    print("\n📊 TARGET SETTINGS")
    config['target_domain'] = input("   Enter your domain to track (e.g., example.com): ").strip()
    config['target_name'] = input("   Enter a display name for your website (e.g., MyCompany): ").strip() or config['target_domain']
    
    print("\n   🇬🇧 Configured for UK market (google.co.uk)")
    config['country'] = 'uk'
    config['language'] = 'en'
    
    # Option to change if needed
    change_country = input("   Change target country? (yes/no): ").strip().lower()
    if change_country in ('yes', 'y'):
        print("\n   Available countries:")
        print("   1. France (fr)")
        print("   2. Germany (de)")
        print("   3. Italy (it)")
        print("   4. United Kingdom (uk)")
        print("   5. Spain (es)")
        print("   6. Other")
        
        country_choice = input("   Select country (1-6): ").strip()
        country_map = {
            '1': ('fr', 'fr'),
            '2': ('de', 'de'),
            '3': ('it', 'it'),
            '4': ('uk', 'en'),
            '5': ('es', 'es'),
        }
        
        if country_choice in country_map:
            config['country'], config['language'] = country_map[country_choice]
        else:
            config['country'] = input("   Enter country code (e.g., uk): ").strip()
            config['language'] = input("   Enter language code (e.g., en): ").strip()
    
    save_config(config)
    
    print("\n✅ Configuration saved!")
    return config


# ============================================================================
# PROGRESS MANAGEMENT
# ============================================================================

def list_existing_progress():
    """List all existing progress files"""
    progress_folder = 'serp_progress'
    
    if not os.path.exists(progress_folder):
        return []
    
    progress_files = []
    for f in os.listdir(progress_folder):
        if f.startswith('progress_') and f.endswith('.json'):
            filepath = os.path.join(progress_folder, f)
            try:
                with open(filepath, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    progress_files.append({
                        'file': filepath,
                        'input_file': data.get('input_file', 'Unknown'),
                        'checked': len(data.get('keywords_checked', [])),
                        'remaining': len(data.get('keywords_remaining', [])),
                        'failed_scraping': len(data.get('keywords_failed_scraping', [])),
                        'total': data.get('total_keywords', 0),
                        'status': data.get('status', 'unknown'),
                        'last_run': data.get('last_run_date', 'Never')
                    })
            except:
                pass
    
    return progress_files


def load_progress(input_file=None):
    """Load progress from previous runs for specific input file"""
    if input_file:
        progress_file = get_progress_file(input_file)
        if os.path.exists(progress_file):
            try:
                with open(progress_file, 'r', encoding='utf-8') as f:
                    progress = json.load(f)
                    progress['_progress_file'] = progress_file
                    return progress
            except:
                pass
    return initialize_progress()


def initialize_progress():
    """Initialize new progress tracking"""
    return {
        'last_run_date': None,
        'input_file': None,
        'total_keywords': 0,
        'keywords_checked': [],
        'keywords_remaining': [],
        'keywords_failed_scraping': [],
        'results': [],
        'daily_api_usage': {},
        'status': 'not_started'
    }


def save_progress(progress):
    """Save progress to file"""
    try:
        progress_file = progress.get('_progress_file')
        if not progress_file and progress.get('input_file'):
            progress_file = get_progress_file(progress['input_file'])
            progress['_progress_file'] = progress_file
        
        if progress_file:
            save_data = {k: v for k, v in progress.items() if not k.startswith('_')}
            with open(progress_file, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, indent=2, ensure_ascii=False)
            log(f"Progress saved to {os.path.basename(progress_file)}")
        else:
            log("No progress file specified", "WARNING")
    except Exception as e:
        log(f"Error saving progress: {e}", "ERROR")


def get_today_api_usage(progress):
    """Get API usage for today"""
    today = datetime.now().strftime('%Y-%m-%d')
    return progress.get('daily_api_usage', {}).get(today, {
        'google_cse': 0,
        'serp_api': 0,
        'scraping': 0
    })


def update_api_usage(progress, api_type):
    """Update API usage counter"""
    today = datetime.now().strftime('%Y-%m-%d')
    if 'daily_api_usage' not in progress:
        progress['daily_api_usage'] = {}
    if today not in progress['daily_api_usage']:
        progress['daily_api_usage'][today] = {'google_cse': 0, 'serp_api': 0, 'scraping': 0}
    progress['daily_api_usage'][today][api_type] += 1


# ============================================================================
# GOOGLE CUSTOM SEARCH API WITH EXTENDED WEBSITE TRACKING
# ============================================================================

def search_google_cse_extended(keyword, config):
    """
    Search using Google Custom Search API with extended tracking
    Returns: (top_10_results, target_result_if_outside_top_10)
    """
    
    if not config.get('google_cse', {}).get('enabled'):
        return None, None
    
    api_key = config['google_cse']['api_key']
    cx = config['google_cse']['cx']
    country = config.get('country', 'uk')
    language = config.get('language', 'en')
    target_domain = config.get('target_domain', '').lower()
    target_name = config.get('target_name', 'Target')
    
    url = 'https://www.googleapis.com/customsearch/v1'
    
    cr_codes = {
        'fr': 'countryFR',
        'de': 'countryDE',
        'it': 'countryIT',
        'uk': 'countryUK',
        'es': 'countryES',
        'be': 'countryBE',
        'ch': 'countryCH',
        'nl': 'countryNL',
    }
    
    all_results = []
    target_found_in_top_10 = False
    target_extended_result = None
    
    try:
        params = {
            'key': api_key,
            'cx': cx,
            'q': keyword,
            'num': 10,
            'gl': country,
            'hl': language,
            'cr': cr_codes.get(country, f'country{country.upper()}'),
            'lr': f'lang_{language}',
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code == 429:
            log("Google CSE quota exceeded", "WARNING")
            return None, None
        elif response.status_code != 200:
            log(f"Google CSE error: {response.status_code}", "ERROR")
            return None, None
        
        data = response.json()
        items = data.get('items', [])
        
        for i, item in enumerate(items, 1):
            result_url = item.get('link', '')
            domain = urlparse(result_url).netloc.replace('www.', '').lower()
            
            result_data = {
                'keyword': keyword,
                'position': i,
                'url': result_url,
                'domain': domain,
                'title': item.get('title', ''),
                'snippet': item.get('snippet', ''),
                'source': 'Google CSE API',
                'is_target': target_domain in domain
            }
            
            all_results.append(result_data)
            
            if target_domain in domain:
                target_found_in_top_10 = True
        
        if not target_found_in_top_10:
            log(f"   🔍 {target_name} not in top 10, searching positions 11-100...")
            
            for start_pos in range(11, MAX_SEARCH_DEPTH + 1, 10):
                params['start'] = start_pos
                
                time.sleep(API_DELAY)
                response = requests.get(url, params=params, timeout=30)
                
                if response.status_code != 200:
                    break
                
                data = response.json()
                items = data.get('items', [])
                
                if not items:
                    break
                
                for i, item in enumerate(items, start_pos):
                    result_url = item.get('link', '')
                    domain = urlparse(result_url).netloc.replace('www.', '').lower()
                    
                    if target_domain in domain:
                        target_extended_result = {
                            'keyword': keyword,
                            'position': i,
                            'url': result_url,
                            'domain': domain,
                            'title': item.get('title', ''),
                            'snippet': item.get('snippet', ''),
                            'source': 'Google CSE API (Extended)',
                            'is_target': True
                        }
                        log(f"   ✅ Found {target_name} at position {i}")
                        return all_results, target_extended_result
                
                if start_pos >= 50:
                    break
            
            if not target_extended_result:
                log(f"   ❌ {target_name} not found in positions 1-{min(start_pos + 9, MAX_SEARCH_DEPTH)}")
        
        return all_results, target_extended_result
        
    except Exception as e:
        log(f"Google CSE request error: {e}", "ERROR")
        return None, None


def search_google_cse(keyword, config):
    """Wrapper for backward compatibility"""
    top_10, target_extended = search_google_cse_extended(keyword, config)
    
    if top_10 is None:
        return None
    
    all_results = top_10.copy()
    if target_extended:
        all_results.append(target_extended)
    
    return all_results


# ============================================================================
# SERP API SERVICES
# ============================================================================

def search_serpapi(keyword, config):
    """Search using SerpAPI with extended website tracking"""
    
    api_key = config['serp_api']['api_key']
    country = config.get('country', 'uk')
    language = config.get('language', 'en')
    target_domain = config.get('target_domain', '').lower()
    target_name = config.get('target_name', 'Target')
    
    domain_map = {
        'fr': 'google.fr',
        'de': 'google.de',
        'it': 'google.it',
        'uk': 'google.co.uk',
        'es': 'google.es'
    }
    
    google_domain = domain_map.get(country, 'google.com')
    
    url = 'https://serpapi.com/search'
    
    all_results = []
    target_found_in_top_10 = False
    
    try:
        params = {
            'api_key': api_key,
            'q': keyword,
            'google_domain': google_domain,
            'gl': country,
            'hl': language,
            'num': 10
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code != 200:
            log(f"SerpAPI error: {response.status_code}", "ERROR")
            return None
        
        data = response.json()
        organic = data.get('organic_results', [])
        
        for i, item in enumerate(organic[:10], 1):
            result_url = item.get('link', '')
            domain = urlparse(result_url).netloc.replace('www.', '').lower()
            
            result_data = {
                'keyword': keyword,
                'position': i,
                'url': result_url,
                'domain': domain,
                'title': item.get('title', ''),
                'snippet': item.get('snippet', ''),
                'source': 'SerpAPI',
                'is_target': target_domain in domain
            }
            
            all_results.append(result_data)
            
            if target_domain in domain:
                target_found_in_top_10 = True
        
        if not target_found_in_top_10:
            log(f"   🔍 Searching for {target_name} beyond top 10...")
            
            params['num'] = 100
            time.sleep(API_DELAY)
            
            response = requests.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                organic = data.get('organic_results', [])
                
                for i, item in enumerate(organic[10:], 11):
                    result_url = item.get('link', '')
                    domain = urlparse(result_url).netloc.replace('www.', '').lower()
                    
                    if target_domain in domain:
                        target_result = {
                            'keyword': keyword,
                            'position': i,
                            'url': result_url,
                            'domain': domain,
                            'title': item.get('title', ''),
                            'snippet': item.get('snippet', ''),
                            'source': 'SerpAPI (Extended)',
                            'is_target': True
                        }
                        all_results.append(target_result)
                        log(f"   ✅ Found {target_name} at position {i}")
                        break
        
        return all_results
        
    except Exception as e:
        log(f"SerpAPI request error: {e}", "ERROR")
        return None


def search_dataforseo(keyword, config):
    """Search using DataForSEO with extended website tracking"""
    
    login = config['serp_api']['login']
    api_key = config['serp_api']['api_key']
    country = config.get('country', 'uk')
    language = config.get('language', 'en')
    target_domain = config.get('target_domain', '').lower()
    target_name = config.get('target_name', 'Target')
    
    location_map = {
        'fr': 2250,
        'de': 2276,
        'it': 2380,
        'uk': 2826,
        'es': 2724
    }
    
    location_code = location_map.get(country, 2826)
    
    url = 'https://api.dataforseo.com/v3/serp/google/organic/live/advanced'
    
    payload = [{
        'keyword': keyword,
        'location_code': location_code,
        'language_code': language,
        'depth': 100
    }]
    
    try:
        response = requests.post(
            url,
            json=payload,
            auth=(login, api_key),
            timeout=30
        )
        
        if response.status_code != 200:
            log(f"DataForSEO error: {response.status_code}", "ERROR")
            return None
        
        data = response.json()
        all_results = []
        
        tasks = data.get('tasks', [])
        if not tasks or not tasks[0].get('result'):
            return None
        
        items = tasks[0]['result'][0].get('items', [])
        position = 0
        target_found_in_top_10 = False
        
        for item in items:
            if item.get('type') == 'organic':
                position += 1
                result_url = item.get('url', '')
                domain = urlparse(result_url).netloc.replace('www.', '').lower()
                
                is_target = target_domain in domain
                is_top_10 = position <= 10
                
                if is_top_10 or is_target:
                    result_data = {
                        'keyword': keyword,
                        'position': position,
                        'url': result_url,
                        'domain': domain,
                        'title': item.get('title', ''),
                        'snippet': item.get('description', ''),
                        'source': 'DataForSEO' if is_top_10 else 'DataForSEO (Extended)',
                        'is_target': is_target
                    }
                    all_results.append(result_data)
                    
                    if is_target and is_top_10:
                        target_found_in_top_10 = True
                    elif is_target and not is_top_10:
                        log(f"   ✅ Found {target_name} at position {position}")
                        break
                
                if position >= MAX_SEARCH_DEPTH:
                    break
        
        return all_results
        
    except Exception as e:
        log(f"DataForSEO request error: {e}", "ERROR")
        return None


def search_valueserp(keyword, config):
    """Search using ValueSERP with extended website tracking"""
    
    api_key = config['serp_api']['api_key']
    country = config.get('country', 'uk')
    language = config.get('language', 'en')
    target_domain = config.get('target_domain', '').lower()
    target_name = config.get('target_name', 'Target')
    
    url = 'https://api.valueserp.com/search'
    
    all_results = []
    target_found_in_top_10 = False
    
    try:
        params = {
            'api_key': api_key,
            'q': keyword,
            'gl': country,
            'hl': language,
            'num': 100
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code != 200:
            log(f"ValueSERP error: {response.status_code}", "ERROR")
            return None
        
        data = response.json()
        organic = data.get('organic_results', [])
        
        for i, item in enumerate(organic, 1):
            result_url = item.get('link', '')
            domain = urlparse(result_url).netloc.replace('www.', '').lower()
            
            is_target = target_domain in domain
            is_top_10 = i <= 10
            
            if is_top_10 or is_target:
                result_data = {
                    'keyword': keyword,
                    'position': i,
                    'url': result_url,
                    'domain': domain,
                    'title': item.get('title', ''),
                    'snippet': item.get('snippet', ''),
                    'source': 'ValueSERP' if is_top_10 else 'ValueSERP (Extended)',
                    'is_target': is_target
                }
                all_results.append(result_data)
                
                if is_target and is_top_10:
                    target_found_in_top_10 = True
                elif is_target and not is_top_10:
                    log(f"   ✅ Found {target_name} at position {i}")
                    break
            
            if i >= MAX_SEARCH_DEPTH:
                break
        
        return all_results
        
    except Exception as e:
        log(f"ValueSERP request error: {e}", "ERROR")
        return None


def search_serp_api(keyword, config):
    """Search using configured SERP API service"""
    
    if not config.get('serp_api', {}).get('enabled'):
        return None
    
    service = config['serp_api'].get('service', '')
    
    if service == 'serpapi':
        return search_serpapi(keyword, config)
    elif service == 'dataforseo':
        return search_dataforseo(keyword, config)
    elif service == 'valueserp':
        return search_valueserp(keyword, config)
    else:
        log(f"Unknown SERP API service: {service}", "ERROR")
        return None


# ============================================================================
# STEALTH SCRAPING (FALLBACK)
# ============================================================================

def get_random_headers():
    """Generate random headers for scraping"""
    
    if FAKE_UA_AVAILABLE:
        ua = UserAgent()
        user_agent = ua.random
    else:
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        ]
        user_agent = random.choice(user_agents)
    
    return {
        'User-Agent': user_agent,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-GB,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }


def scrape_google(keyword, config, max_retries=3):
    """Scrape Google search results directly with extended website tracking"""
    
    if not BS4_AVAILABLE:
        log("BeautifulSoup not available for scraping", "ERROR")
        return None
    
    country = config.get('country', 'uk')
    language = config.get('language', 'en')
    target_domain = config.get('target_domain', '').lower()
    target_name = config.get('target_name', 'Target')
    
    domain_map = {
        'fr': 'www.google.fr',
        'de': 'www.google.de',
        'it': 'www.google.it',
        'uk': 'www.google.co.uk',
        'es': 'www.google.es'
    }
    
    google_domain = domain_map.get(country, 'www.google.com')
    
    all_results = []
    target_found_in_top_10 = False
    
    for attempt in range(max_retries):
        try:
            if CLOUDSCRAPER_AVAILABLE:
                scraper = cloudscraper.create_scraper(
                    browser={'browser': 'chrome', 'platform': 'windows', 'mobile': False}
                )
                session = scraper
            else:
                session = requests.Session()
            
            url = f'https://{google_domain}/search'
            params = {
                'q': keyword,
                'num': 100,
                'gl': country,
                'hl': language,
                'pws': '0'
            }
            
            headers = get_random_headers()
            response = session.get(url, params=params, headers=headers, timeout=30)
            
            if response.status_code == 200:
                if 'unusual traffic' in response.text.lower() or 'captcha' in response.text.lower():
                    log(f"   CAPTCHA detected on attempt {attempt + 1}", "WARNING")
                    if attempt < max_retries - 1:
                        time.sleep(random.uniform(30, 60))
                        continue
                    return None
                
                soup = BeautifulSoup(response.text, 'html.parser')
                
                for a_tag in soup.find_all('a', href=True):
                    href = a_tag.get('href', '')
                    
                    if not href.startswith('/url?q=http'):
                        continue
                    
                    parsed = urlparse(href)
                    params_dict = parse_qs(parsed.query)
                    
                    if 'q' not in params_dict:
                        continue
                    
                    result_url = unquote(params_dict['q'][0])
                    domain = urlparse(result_url).netloc.replace('www.', '').lower()
                    
                    if 'google.' in domain:
                        continue
                    
                    if any(r['url'] == result_url for r in all_results):
                        continue
                    
                    title = ''
                    parent = a_tag.find_parent('div')
                    if parent:
                        h3 = parent.find('h3')
                        if h3:
                            title = h3.get_text(strip=True)
                    
                    if not title:
                        title = a_tag.get_text(strip=True)
                    
                    position = len(all_results) + 1
                    is_target = target_domain in domain
                    is_top_10 = position <= 10
                    
                    if is_top_10 or is_target:
                        result_data = {
                            'keyword': keyword,
                            'position': position,
                            'url': result_url,
                            'domain': domain,
                            'title': title[:200],
                            'snippet': '',
                            'source': 'Stealth Scraping' if is_top_10 else 'Stealth Scraping (Extended)',
                            'is_target': is_target
                        }
                        all_results.append(result_data)
                        
                        if is_target and is_top_10:
                            target_found_in_top_10 = True
                        elif is_target and not is_top_10:
                            log(f"   ✅ Found {target_name} at position {position}")
                            break
                    
                    if len(all_results) >= MAX_SEARCH_DEPTH:
                        break
                
                if all_results:
                    return all_results
                else:
                    log(f"   No results parsed on attempt {attempt + 1}", "WARNING")
                    
            elif response.status_code == 429:
                log(f"   Rate limited on attempt {attempt + 1}", "WARNING")
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(60, 120))
            else:
                log(f"   HTTP {response.status_code} on attempt {attempt + 1}", "WARNING")
                
        except Exception as e:
            log(f"   Scraping error on attempt {attempt + 1}: {e}", "ERROR")
        
        if attempt < max_retries - 1:
            backoff = (2 ** attempt) * random.uniform(10, 20)
            time.sleep(backoff)
    
    return None


# ============================================================================
# SMART SEARCH ORCHESTRATOR
# ============================================================================

def smart_search(keyword, config, progress):
    """
    Intelligently search using available methods
    Returns: (results, source, used_api)
    """
    
    today_usage = get_today_api_usage(progress)
    
    # Strategy 1: Google Custom Search API
    if config.get('google_cse', {}).get('enabled'):
        quota = config['google_cse'].get('daily_quota', GOOGLE_CSE_FREE_QUOTA)
        
        if today_usage.get('google_cse', 0) < quota:
            log(f"   Using Google CSE API ({today_usage.get('google_cse', 0) + 1}/{quota})")
            
            results = search_google_cse(keyword, config)
            
            if results:
                update_api_usage(progress, 'google_cse')
                time.sleep(API_DELAY)
                return results, 'google_cse', True
            else:
                log("   Google CSE failed, trying next method...", "WARNING")
    
    # Strategy 2: SERP API Service
    if config.get('serp_api', {}).get('enabled'):
        log(f"   Using SERP API ({config['serp_api']['service']})")
        
        results = search_serp_api(keyword, config)
        
        if results:
            update_api_usage(progress, 'serp_api')
            time.sleep(API_DELAY)
            return results, 'serp_api', True
        else:
            log("   SERP API failed, trying next method...", "WARNING")
    
    # Strategy 3: Stealth Scraping
    if config.get('scraping', {}).get('enabled'):
        log("   Using stealth scraping (slow)...")
        
        delay = random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX)
        time.sleep(delay)
        
        results = scrape_google(keyword, config)
        
        if results:
            update_api_usage(progress, 'scraping')
            return results, 'scraping', False
        else:
            log("   Stealth scraping failed (CAPTCHA/blocked)", "WARNING")
            return None, 'scraping_failed', False
    
    return None, 'failed', False


# ============================================================================
# ANALYSIS & REPORTING
# ============================================================================

def export_to_excel(progress, config):
    """Export results to Excel with extended website tracking"""
    
    if not progress['results']:
        log("No results to export")
        return
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    target_name = config.get('target_name', 'Website')
    country = config.get('country', 'uk').upper()
    output_file = f'SERP_Analysis_{country}_{timestamp}.xlsx'
    
    try:
        df_results = pd.DataFrame(progress['results'])
        target_domain = config.get('target_domain', '')
        
        df_top_10 = df_results[df_results['position'] <= 10].copy()
        df_target_extended = df_results[
            (df_results['position'] > 10) & (df_results['is_target'] == True)
        ].copy()
        
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            
            # Summary sheet
            summary_data = {
                'Metric': [
                    'Total Keywords',
                    'Keywords Checked',
                    'Keywords Remaining',
                    'Target Domain',
                    'Target Name',
                    'Market',
                    f'{target_name} in Top 10',
                    f'{target_name} Outside Top 10',
                    f'{target_name} Not Found',
                    'Last Run Date',
                    'Status'
                ],
                'Value': [
                    progress['total_keywords'],
                    len(progress['keywords_checked']),
                    len(progress['keywords_remaining']),
                    target_domain,
                    target_name,
                    f"{country} (google.co.{config.get('country', 'uk')})",
                    len(df_top_10[df_top_10['is_target'] == True]),
                    len(df_target_extended),
                    len(set(progress['keywords_checked'])) - len(df_results[df_results['is_target'] == True]['keyword'].unique()),
                    progress['last_run_date'] or 'Never',
                    progress['status']
                ]
            }
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary', index=False)
            
            # Top 10 Competitors
            df_top_10_sorted = df_top_10.sort_values(['keyword', 'position'])
            df_top_10_sorted.to_excel(writer, sheet_name='Top 10 Competitors', index=False)
            
            # Target Rankings (all)
            df_target_all = df_results[df_results['is_target'] == True].sort_values('position')
            if not df_target_all.empty:
                df_target_all.to_excel(writer, sheet_name=f'{target_name} All Positions', index=False)
            
            # Target Extended (outside top 10)
            if not df_target_extended.empty:
                df_target_extended_sorted = df_target_extended.sort_values('position')
                df_target_extended_sorted.to_excel(writer, sheet_name=f'{target_name} Extended (11+)', index=False)
            
            # Competitor Analysis
            df_competitors = df_results[df_results['is_target'] == False].copy()
            if not df_competitors.empty:
                competitor_stats = df_competitors.groupby('domain').agg({
                    'keyword': 'count',
                    'position': 'mean'
                }).rename(columns={
                    'keyword': 'Appearances',
                    'position': 'Avg Position'
                }).sort_values('Appearances', ascending=False)
                
                competitor_stats.to_excel(writer, sheet_name='Competitor Analysis')
            
            # Keywords where target doesn't rank at all
            checked_keywords = set(df_results['keyword'].unique())
            target_ranking_keywords = set(df_target_all['keyword'].unique()) if not df_target_all.empty else set()
            not_ranking = checked_keywords - target_ranking_keywords
            
            if not_ranking:
                df_not_ranking = pd.DataFrame({'Keyword': list(not_ranking)})
                df_not_ranking.to_excel(writer, sheet_name=f'{target_name} Not Ranking', index=False)
            
            # Source breakdown
            source_counts = df_results['source'].value_counts()
            df_sources = pd.DataFrame({
                'Source': source_counts.index,
                'Count': source_counts.values
            })
            df_sources.to_excel(writer, sheet_name='Data Sources', index=False)
        
        log(f"✅ Results exported to: {output_file}")
        return output_file
        
    except Exception as e:
        log(f"Error exporting to Excel: {e}", "ERROR")
        return None


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def select_keyword_file():
    """Interactive file selection"""
    print_section("SELECT KEYWORD FILE")
    
    current_dir = os.getcwd()
    files = [f for f in os.listdir(current_dir) if f.endswith(('.xlsx', '.csv', '.xls'))]
    
    if not files:
        path = input("No Excel/CSV files found. Enter full path to keyword file: ").strip()
        return path
    
    print("\n📁 Available files:")
    for i, f in enumerate(files, 1):
        print(f"   {i}. {f}")
    
    choice = input("\nSelect file number (or enter custom path): ").strip()
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(files):
            return os.path.join(current_dir, files[idx])
    except:
        pass
    
    return choice


def load_keywords(file_path):
    """Load keywords from file"""
    try:
        if file_path.endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        
        keyword_col = None
        for col in df.columns:
            if 'keyword' in col.lower():
                keyword_col = col
                break
        
        if keyword_col is None:
            keyword_col = df.columns[0]
        
        log(f"✅ Loaded {len(df)} keywords from column '{keyword_col}'")
        
        df = df.rename(columns={keyword_col: 'Keyword'})
        
        return df
        
    except Exception as e:
        log(f"Error loading keywords: {e}", "ERROR")
        return None


def run_analysis():
    """Main execution function"""
    
    print_banner()
    
    config = load_config()
    
    if not config:
        print("⚠️ No configuration found. Let's set up your credentials.")
        config = setup_credentials()
    else:
        target_name = config.get('target_name', config.get('target_domain', 'Not set'))
        print("📋 Configuration loaded")
        print(f"   Google CSE: {'✓ Enabled' if config.get('google_cse', {}).get('enabled') else '✗ Disabled'}")
        print(f"   SERP API: {'✓ Enabled (' + config['serp_api']['service'] + ')' if config.get('serp_api', {}).get('enabled') else '✗ Disabled'}")
        print(f"   Scraping: {'✓ Enabled' if config.get('scraping', {}).get('enabled') else '✗ Disabled'}")
        print(f"   Target: {target_name} ({config.get('target_domain', 'Not set')})")
        print(f"   Market: 🇬🇧 {config.get('country', 'uk').upper()}")
        
        reconfigure = input("\n❓ Reconfigure? (yes/no): ").strip().lower()
        if reconfigure in ('yes', 'y'):
            config = setup_credentials()
    
    if not any([
        config.get('google_cse', {}).get('enabled'),
        config.get('serp_api', {}).get('enabled'),
        config.get('scraping', {}).get('enabled')
    ]):
        print("\n❌ No search method enabled! Please configure at least one method.")
        config = setup_credentials()
    
    existing_progress = list_existing_progress()
    in_progress_files = [p for p in existing_progress if p['status'] == 'in_progress' and p['remaining'] > 0]
    
    progress = None
    keywords_df = None
    
    if in_progress_files:
        print_section("EXISTING PROGRESS FOUND")
        print("\n📂 You have unfinished keyword files:\n")
        
        for i, p in enumerate(in_progress_files, 1):
            filename = os.path.basename(p['input_file'])
            print(f"   {i}. {filename}")
            print(f"      ✅ Checked: {p['checked']}/{p['total']}")
            print(f"      ⏳ Remaining: {p['remaining']}")
            if p['failed_scraping'] > 0:
                print(f"      🔄 Failed scraping (retry): {p['failed_scraping']}")
            print(f"      📅 Last run: {p['last_run']}")
            print()
        
        print(f"   {len(in_progress_files) + 1}. 📄 Start NEW keyword file")
        
        choice = input(f"\nSelect option (1-{len(in_progress_files) + 1}): ").strip()
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(in_progress_files):
                selected = in_progress_files[idx]
                progress = load_progress(selected['input_file'])
                keywords_df = load_keywords(selected['input_file'])
                
                if keywords_df is None:
                    print("❌ Could not load original keyword file.")
                    progress = None
                else:
                    print(f"\n✅ Resuming: {os.path.basename(selected['input_file'])}")
        except:
            pass
    
    if progress is None:
        file_path = select_keyword_file()
        keywords_df = load_keywords(file_path)
        
        if keywords_df is None:
            print("❌ Failed to load keywords. Exiting.")
            return
        
        progress = load_progress(file_path)
        
        if progress['status'] == 'in_progress' and progress.get('keywords_remaining'):
            print(f"\n📊 Found existing progress for this file:")
            print(f"   Checked: {len(progress['keywords_checked'])}/{progress['total_keywords']}")
            print(f"   Remaining: {len(progress['keywords_remaining'])}")
            
            resume = input("\n❓ Resume? (yes/no): ").strip().lower()
            
            if resume not in ('yes', 'y'):
                progress = initialize_progress()
                progress['input_file'] = file_path
                progress['_progress_file'] = get_progress_file(file_path)
                progress['total_keywords'] = len(keywords_df)
                progress['keywords_remaining'] = keywords_df['Keyword'].tolist()
                progress['status'] = 'in_progress'
        else:
            progress['input_file'] = file_path
            progress['_progress_file'] = get_progress_file(file_path)
            progress['total_keywords'] = len(keywords_df)
            progress['keywords_remaining'] = keywords_df['Keyword'].tolist()
            progress['status'] = 'in_progress'
    
    total_keywords = len(progress['keywords_remaining'])
    today_usage = get_today_api_usage(progress)
    target_name = config.get('target_name', config.get('target_domain', 'Target'))
    
    google_quota = config.get('google_cse', {}).get('daily_quota', 0) if config.get('google_cse', {}).get('enabled') else 0
    google_remaining = max(0, google_quota - today_usage.get('google_cse', 0))
    
    print_section("ANALYSIS PLAN")
    print(f"\n📁 File: {os.path.basename(progress['input_file'])}")
    print(f"📊 Keywords to check: {total_keywords}")
    print(f"🇬🇧 Market: {config.get('country', 'uk').upper()} (google.co.{config.get('country', 'uk')})")
    print(f"🎯 Target: {target_name} ({config.get('target_domain', 'Not set')})")
    print(f"📈 Google CSE quota remaining today: {google_remaining}")
    print(f"📍 Extended tracking: Top 10 competitors + {target_name} position (up to pos 100)")
    
    if progress.get('keywords_failed_scraping'):
        print(f"🔄 Failed scraping to retry: {len(progress['keywords_failed_scraping'])}")
    
    proceed = input("\n❓ Proceed? (yes/no): ").strip().lower()
    if proceed not in ('yes', 'y'):
        print("❌ Cancelled")
        return
    
    print_section("RUNNING ANALYSIS")
    
    # Retry failed scraping keywords first
    if progress.get('keywords_failed_scraping'):
        today_usage = get_today_api_usage(progress)
        google_used = today_usage.get('google_cse', 0)
        
        if google_used == 0 and config.get('google_cse', {}).get('enabled'):
            failed_count = len(progress['keywords_failed_scraping'])
            print(f"\n🔄 Found {failed_count} keywords that failed scraping yesterday")
            print("   Will retry these first with fresh API quota!")
            
            retry_keywords = progress['keywords_failed_scraping'].copy()
            progress['keywords_failed_scraping'] = []
            
            for kw in retry_keywords:
                if kw in progress['keywords_checked']:
                    progress['keywords_checked'].remove(kw)
                if kw not in progress['keywords_remaining']:
                    progress['keywords_remaining'].insert(0, kw)
    
    keywords_to_check = progress['keywords_remaining'].copy()
    
    for i, keyword in enumerate(keywords_to_check, 1):
        print(f"\n[{i}/{len(keywords_to_check)}] 🔍 {keyword}")
        
        results, source, used_api = smart_search(keyword, config, progress)
        
        if results:
            top_10_count = len([r for r in results if r['position'] <= 10])
            extended_count = len([r for r in results if r['position'] > 10])
            
            print(f"   ✅ Found {top_10_count} top-10 results via {source}")
            if extended_count > 0:
                print(f"   📍 + {extended_count} extended {target_name} result(s)")
            
            progress['results'].extend(results)
            progress['keywords_checked'].append(keyword)
            progress['keywords_remaining'].remove(keyword)
        else:
            print(f"   ❌ Failed to get results")
            
            if source == 'scraping_failed':
                print(f"   📌 Marked for retry with API tomorrow")
                if keyword not in progress.get('keywords_failed_scraping', []):
                    if 'keywords_failed_scraping' not in progress:
                        progress['keywords_failed_scraping'] = []
                    progress['keywords_failed_scraping'].append(keyword)
                progress['keywords_remaining'].remove(keyword)
            else:
                progress['results'].append({
                    'keyword': keyword,
                    'position': -1,
                    'url': 'FAILED',
                    'domain': 'FAILED',
                    'title': 'Failed to retrieve',
                    'snippet': '',
                    'source': 'Failed',
                    'is_target': False
                })
                progress['keywords_checked'].append(keyword)
                progress['keywords_remaining'].remove(keyword)
        
        if i % 10 == 0:
            progress['last_run_date'] = datetime.now().strftime('%Y-%m-%d')
            save_progress(progress)
            print(f"   💾 Progress saved ({len(progress['keywords_checked'])}/{progress['total_keywords']})")
        
        today_usage = get_today_api_usage(progress)
        google_exhausted = today_usage.get('google_cse', 0) >= google_quota if google_quota > 0 else True
        
        if google_exhausted and not config.get('serp_api', {}).get('enabled') and not config.get('scraping', {}).get('enabled'):
            remaining = len(progress['keywords_remaining'])
            if remaining > 0:
                print(f"\n⚠️ API quota exhausted. {remaining} keywords remaining.")
                print("   Run again tomorrow to continue.")
                break
    
    progress['last_run_date'] = datetime.now().strftime('%Y-%m-%d')
    if not progress['keywords_remaining']:
        progress['status'] = 'completed'
    save_progress(progress)
    
    print_section("EXPORTING RESULTS")
    output_file = export_to_excel(progress, config)
    
    print_section("SUMMARY")
    print(f"✅ Keywords checked: {len(progress['keywords_checked'])}")
    print(f"⏳ Keywords remaining: {len(progress['keywords_remaining'])}")
    print(f"🔄 Keywords to retry (scraping failed): {len(progress.get('keywords_failed_scraping', []))}")
    print(f"📊 Total results: {len(progress['results'])}")
    
    if output_file:
        print(f"📁 Results saved to: {output_file}")
    
    if progress['keywords_remaining']:
        print(f"\n💡 Run this script again tomorrow to check remaining {len(progress['keywords_remaining'])} keywords.")
    
    if progress.get('keywords_failed_scraping'):
        print(f"💡 {len(progress['keywords_failed_scraping'])} keywords will be retried with API quota tomorrow.")


def main():
    """Entry point"""
    try:
        run_analysis()
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user. Progress has been saved.")
        print("   Run again to continue from where you left off.")
    except Exception as e:
        log(f"Fatal error: {e}", "ERROR")
        raise


if __name__ == '__main__':
    print("\n📦 Checking dependencies...")
    
    missing = []
    if not BS4_AVAILABLE:
        missing.append("beautifulsoup4")
    if not FAKE_UA_AVAILABLE:
        missing.append("fake-useragent")
    if not CLOUDSCRAPER_AVAILABLE:
        missing.append("cloudscraper")
    
    if missing:
        print(f"⚠️ Optional packages not installed: {', '.join(missing)}")
        print("   Install with: pip install " + " ".join(missing))
        print("   (Scraping fallback may not work without these)\n")
    else:
        print("✅ All dependencies available\n")
    
    main()