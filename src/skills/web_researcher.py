"""
Aria Skill: Web Researcher
Deep-dives a topic by browsing the top search result pages.
"""

MANIFEST = {
    "name": "web_researcher",
    "description": "Research any topic by browsing live web pages and synthesizing a clean summary.",
    "args": {
        "query": "str — the topic to research",
        "depth": "int — number of pages to visit (1-3, default 2)"
    }
}

def run(args: dict, context=None) -> str:
    query = args.get("query", "")
    depth = min(int(args.get("depth", 2)), 3)
    if not query:
        return "ERROR: Please provide a query."
    
    try:
        from playwright.sync_api import sync_playwright
        results = []
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            
            # Step 1: Google search
            search_url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
            page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
            
            # Extract result links
            links = page.eval_on_selector_all(
                "a[href]",
                "els => els.map(e => e.href).filter(h => h.startsWith('http') && !h.includes('google'))"
            )
            links = [l for l in links if "google" not in l][:depth]
            
            for url in links:
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=15000)
                    text = page.inner_text("body")[:2000]
                    results.append(f"--- {url} ---\n{text}\n")
                except Exception:
                    pass
            
            browser.close()
        
        if not results:
            return f"Could not find results for '{query}'."
        
        combined = "\n\n".join(results[:depth])
        return f"RESEARCH RESULTS for '{query}':\n\n{combined}"
    
    except Exception as e:
        return f"ERROR: Web researcher failed: {e}"
