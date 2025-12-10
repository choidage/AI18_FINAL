import asyncio, sys 
if sys.platform.startswith("win"): 
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy()) 
from playwright.sync_api import sync_playwright 
with sync_playwright() as p: 
    browser = p.chromium.launch(headless=True) 
    page = browser.new_page() 
    page.goto("https://example.com") 
    print("title:", page.title()) 
    browser.close() 
