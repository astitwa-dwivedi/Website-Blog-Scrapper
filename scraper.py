import requests
from bs4 import BeautifulSoup
import openpyxl
from urllib.parse import urljoin, urlparse

def scrape_blogs(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36'
    }
    
    # Ensure URL has scheme
    if not url.startswith('http://') and not url.startswith('https://'):
        url = 'https://' + url

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
    except Exception as e:
        return {"error": f"Failed to fetch URL: {str(e)}"}

    soup = BeautifulSoup(response.content, 'html.parser')
    results = []
    
    base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

    # 0. Check for WordPress REST API (This allows fetching ALL posts, up to 1000, perfectly)
    try:
        wp_api_url = f"{base_url}/wp-json/wp/v2/posts?per_page=100"
        wp_resp = requests.get(wp_api_url, headers=headers, timeout=10)
        if wp_resp.status_code == 200:
            posts_data = wp_resp.json()
            if isinstance(posts_data, list) and len(posts_data) > 0:
                all_posts = []
                page = 1
                while True:
                    api_url = f"{base_url}/wp-json/wp/v2/posts?per_page=100&page={page}"
                    r = requests.get(api_url, headers=headers, timeout=10)
                    if r.status_code != 200:
                        break
                    page_data = r.json()
                    if not isinstance(page_data, list) or len(page_data) == 0:
                        break
                    for p in page_data:
                        title_raw = p.get('title', {}).get('rendered', 'No Title')
                        link = p.get('link', url)
                        date = p.get('date', 'Unknown Date')
                        excerpt_raw = p.get('excerpt', {}).get('rendered', '')
                        content_raw = p.get('content', {}).get('rendered', '')
                        if not content_raw:
                            content_raw = excerpt_raw
                        
                        # Clean html
                        title = BeautifulSoup(title_raw, 'html.parser').get_text(strip=True)
                        full_content = BeautifulSoup(content_raw, 'html.parser').get_text(separator="\n", strip=True)
                        excerpt = full_content[:300] + ('...' if len(full_content) > 300 else '')
                        
                        # Format Date
                        date = date.replace('T', ' ')
                        
                        all_posts.append({
                            "Title": title,
                            "Link": link,
                            "Date": date,
                            "Excerpt": excerpt,
                            "Content": full_content
                        })
                    
                    page += 1
                    # Increased limit to 10,000 posts (100 pages) to fetch ALL blogs!
                    if page > 100: 
                        break
                        
                if all_posts:
                    return {"data": all_posts}
    except Exception as e:
        pass # Fall back to RSS
        
    # 1. Check for RSS/Atom feed
    feed_url = None
    # Look in the <head> for <link rel="alternate" type="application/rss+xml">
    for link in soup.find_all('link', rel='alternate'):
        if 'type' in link.attrs and ('rss' in link['type'] or 'atom' in link['type'] or 'xml' in link['type']):
            feed_url = link.get('href')
            if feed_url:
                feed_url = urljoin(url, feed_url)
                break
                
    if not feed_url:
        # Try common feed paths
        base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
        for path in ['/feed', '/rss', '/blog/feed']:
            try:
                r = requests.get(base_url + path, headers=headers, timeout=5)
                if r.status_code == 200 and ('xml' in r.headers.get('Content-Type', '') or 'rss' in r.text.lower()[:200]):
                    feed_url = base_url + path
                    break
            except:
                pass

    if feed_url:
        try:
            feed_resp = requests.get(feed_url, headers=headers, timeout=15)
            # We use bs4 with xml parser (html.parser works ok for basic xml tags too if lxml is missing)
            feed_soup = BeautifulSoup(feed_resp.content, 'html.parser') # fallback xml parsing
            
            items = feed_soup.find_all(['item', 'entry'])
            if items:
                for item in items:
                    title_tag = item.find('title')
                    link_tag = item.find('link')
                    date_tag = item.find(['pubdate', 'published', 'updated', 'date'])
                    desc_tag = item.find(['description', 'summary', 'content'])
                    
                    title = title_tag.get_text(strip=True) if title_tag else "No Title"
                    
                    link = url
                    if link_tag:
                        if link_tag.get('href'): # Atom
                            link = link_tag['href']
                        else: # RSS
                            link = link_tag.get_text(strip=True)
                            
                    date = date_tag.get_text(strip=True) if date_tag else "Unknown Date"
                    
                    content = desc_tag.get_text(strip=True) if desc_tag else ""
                    # Strip HTML from content if present
                    content_soup = BeautifulSoup(content, 'html.parser')
                    full_content = content_soup.get_text(separator="\n", strip=True)
                    excerpt = full_content[:300] + ('...' if len(full_content) > 300 else '')
                    
                    results.append({
                        "Title": title,
                        "Link": link,
                        "Date": date[:50],
                        "Excerpt": excerpt,
                        "Content": full_content
                    })
                
                # If RSS worked, we return immediately!
                if results:
                    return {"data": results}
        except Exception as e:
            pass # Fall back to HTML scraping if feed fails

    # Heuristics to find blog posts
    articles = soup.find_all('article')
    
    # If no articles or just 1 big wrapper article, look for common blog classes
    if len(articles) <= 1:
        classes_to_check = ['post', 'blog-post', 'entry', 'item', 'card', 'article', 'hentry']
        for c in classes_to_check:
            found = soup.find_all(class_=lambda x: x and isinstance(x, list) and any(c in cl.lower() for cl in x))
            if not found:
                 found = soup.find_all(class_=lambda x: x and isinstance(x, str) and c in x.lower())
                 
            # Filter out elements that contain other found elements (we want the individual posts, not the wrapper)
            if len(found) > 1:
                articles = [el for el in found if not any(child in found for child in el.find_all(True))]
                if len(articles) > 1:
                    break
                
    if articles:
        for article in articles:
            # Title
            title_tag = article.find(['h1', 'h2', 'h3', 'h4'])
            title = title_tag.get_text(strip=True) if title_tag else ""
            
            # Link
            link_tag = article.find('a', href=True)
            if link_tag:
                link = urljoin(url, link_tag['href'])
            else:
                if title_tag and title_tag.parent.name == 'a':
                     link = urljoin(url, title_tag.parent['href'])
                else:
                     link = url
                     
            # Date
            date = "Unknown Date"
            time_tag = article.find('time')
            if time_tag:
                date = time_tag.get_text(strip=True)
            else:
                # Look for common date classes
                date_tag = article.find(class_=lambda x: x and ('date' in x.lower() or 'time' in x.lower() or 'published' in x.lower() or 'meta' in x.lower()))
                if date_tag:
                    date = date_tag.get_text(strip=True)
            
            # Content / Excerpt
            p_tags = article.find_all('p')
            full_content = " ".join([p.get_text(strip=True) for p in p_tags])
            if not full_content:
                full_content = article.get_text(separator=" ", strip=True)
            
            excerpt = full_content[:300] + ('...' if len(full_content) > 300 else '')
                
            if title and title != "No Title" and len(title) > 5:
                results.append({
                    "Title": title,
                    "Link": link,
                    "Date": date[:50],  # Limit date length in case we grabbed a big chunk of text
                    "Excerpt": excerpt,
                    "Content": full_content
                })
    
    # Fallback: Extract meaningful links (Generic scraping)
    if not results:
        base_domain = urlparse(url).netloc
        
        # In Fallback, also grab any link that looks like a blog post from the entire site
        for a in soup.find_all('a', href=True):
            link = urljoin(url, a['href'])
            if urlparse(link).netloc == base_domain:
                title = a.get_text(strip=True)
                
                # Check if it looks like an article link (e.g. has hyphens, date, or long path)
                path = urlparse(link).path
                is_likely_blog = len(path.split('/')) > 2 or path.count('-') > 2 or '/blog/' in path or '/post/' in path
                
                if len(title) > 25 or is_likely_blog: 
                    parent = a.parent
                    
                    date = "Unknown Date"
                    if parent:
                        time_tag = parent.find('time')
                        if time_tag:
                            date = time_tag.get_text(strip=True)
                            
                    full_text = parent.get_text(separator="\n", strip=True) if parent else ""
                    excerpt = full_text[:300] + "..." if full_text else "No excerpt"
                    
                    if title and len(title) > 5:
                        results.append({
                            "Title": title,
                            "Link": link,
                            "Date": date,
                            "Excerpt": excerpt,
                            "Content": full_text
                        })

    # Deduplicate by link and aggressively fetch missing full content
    unique_results = []
    seen = set()
    for r in results:
        if r['Link'] not in seen:
            seen.add(r['Link'])
            
            # If the content we got is suspiciously short (e.g. just an excerpt), visit the actual post URL and scrape the full article text!
            if len(r.get("Content", "")) < 800 and r['Link'].startswith('http'):
                try:
                    article_resp = requests.get(r['Link'], headers=headers, timeout=5)
                    article_soup = BeautifulSoup(article_resp.content, 'html.parser')
                    main_body = article_soup.find('article') or article_soup.find('main') or article_soup.find(class_=lambda x: x and ('content' in x.lower() or 'post-body' in x.lower()))
                    if main_body:
                        # Extract all paragraphs properly
                        p_texts = [p.get_text(strip=True) for p in main_body.find_all('p')]
                        if p_texts:
                            r["Content"] = "\n\n".join(p_texts)
                        else:
                            r["Content"] = main_body.get_text(separator="\n\n", strip=True)
                except Exception as e:
                    pass
                    
            unique_results.append(r)
            
    return {"data": unique_results}

import io

def export_to_excel(data):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Scraped Blogs"
    
    # Formatting headers
    headers = ["Title", "Link", "Date", "Full Content"]
    ws.append(headers)
    
    for cell in ws[1]:
        cell.font = openpyxl.styles.Font(bold=True)
    
    for row in data:
        content = row.get("Content") or row.get("Excerpt", "")
        ws.append([row.get("Title"), row.get("Link"), row.get("Date"), content])
        
    # Adjust column widths
    ws.column_dimensions['A'].width = 40
    ws.column_dimensions['B'].width = 50
    ws.column_dimensions['C'].width = 20
    ws.column_dimensions['D'].width = 100
        
    # Save to memory instead of disk
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output
