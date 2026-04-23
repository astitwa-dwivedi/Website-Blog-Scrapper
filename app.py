from flask import Flask, request, render_template, send_file, jsonify
import base64
from scraper import scrape_blogs, export_to_excel

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/scrape', methods=['POST'])
def scrape():
    data = request.json
    url = data.get('url')
    
    if not url:
        return jsonify({"error": "Please provide a valid URL"}), 400
        
    result = scrape_blogs(url)
    
    if "error" in result:
        return jsonify({"error": result["error"]}), 400
        
    scraped_data = result.get("data", [])
    
    if not scraped_data:
        return jsonify({"error": "Could not extract any blog posts from this URL. The site structure might not be supported."}), 404
        
    # Generate excel file in memory
    excel_io = export_to_excel(scraped_data)
    excel_base64 = base64.b64encode(excel_io.read()).decode('utf-8')
    
    return jsonify({
        "success": True,
        "message": f"Successfully scraped {len(scraped_data)} posts!",
        "count": len(scraped_data),
        "excel_base64": excel_base64,
        "sample": scraped_data[:3] # Send top 3 as sample
    })

if __name__ == '__main__':
    print("Starting Web Blog Scraper on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
