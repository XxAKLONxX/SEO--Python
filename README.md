 ***Files***
fetcher.py        # Main script
credentials.txt   # Your API credentials (fill this!)
keywords.xlsx     # Your keyword list (you create this)
──serp_progress/    # Auto-created: stores progress
└── progress_*.json -- To keep progress and continu working on the same file the next 24h (Rate refresh)
serp_config.json        # Auto-created: your configuration
serp_scraper.log        # Auto-created: log file


 ***Install***
pip install pandas requests openpyxl

Optional 
pip install beautifulsoup4 fake-useragent cloudscraper


***Setup & Configurations***

Google Custom Search API Setup
You need a Google API Key and Search Engine ID (cx).

Step 1: Get API Key

Go to Google Cloud Console
Create a new project (or select existing)
Enable "Custom Search API"
Go to Credentials → Create Credentials → API Key
Copy your API key


Step 2: Create Search Engine


Go to Programmable Search Engine
Click "Add" to create new search engine
Under "Sites to search" enter * (searches entire web)
Name it (e.g., "SERP Tracker")
Click "Create"
Copy the Search Engine ID (cx)


Step 3: Configure for UK Results (Important!)


In your search engine settings
Scroll to "Search features" → "Region"
Select "United Kingdom" (or your target country)
Toggle "Region-restricted results" to ON


***credentials.txt Format***

Fill in your credentials:
txt# Google Custom Search API Credentials
api_key=AIzaSyD_YOUR_ACTUAL_API_KEY_HERE
cx=a1b2c3d4e5f6g7h8i:YOUR_CX_ID


***Keywords File Format***

Create an Excel file (.xlsx) or CSV with your keywords:


***How to Run***

CMD 
Navigate to path cd path 
python fetcher.py
