document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('scrape-form');
    const urlInput = document.getElementById('url-input');
    const loadingDiv = document.getElementById('loading');
    const errorDiv = document.getElementById('error-message');
    const errorText = document.getElementById('error-text');
    const resultsDiv = document.getElementById('results');
    const successText = document.getElementById('success-text');
    const sampleList = document.getElementById('sample-list');
    const downloadBtn = document.getElementById('download-btn');
    const submitBtn = document.getElementById('scrape-btn');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const url = urlInput.value.trim();
        if (!url) return;

        // Reset UI state
        errorDiv.classList.add('hidden');
        resultsDiv.classList.add('hidden');
        loadingDiv.classList.remove('hidden');
        submitBtn.disabled = true;
        submitBtn.style.opacity = '0.7';

        try {
            const response = await fetch('/api/scrape', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ url })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Something went wrong while scraping.');
            }

            // Success UI update
            successText.textContent = data.message;
            
            // Create download functionality using base64 memory buffer (Works in Vercel)
            downloadBtn.onclick = (e) => {
                e.preventDefault();
                const link = document.createElement('a');
                link.href = `data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,${data.excel_base64}`;
                link.download = `NexScrape_Blogs_${Math.floor(Math.random()*10000)}.xlsx`;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
            };
            // Render sample data
            sampleList.innerHTML = '';
            data.sample.forEach(item => {
                const li = document.createElement('li');
                li.innerHTML = `
                    <h5>${item.Title}</h5>
                    <small style="color: var(--accent-1); margin-bottom: 0.5rem; display: block;">
                        <i class="fa-regular fa-calendar" style="margin-right: 5px;"></i> ${item.Date || 'Unknown Date'}
                    </small>
                    <p>${item.Excerpt}</p>
                `;
                sampleList.appendChild(li);
            });

            resultsDiv.classList.remove('hidden');

        } catch (error) {
            // Error UI update
            errorText.textContent = error.message;
            errorDiv.classList.remove('hidden');
        } finally {
            loadingDiv.classList.add('hidden');
            submitBtn.disabled = false;
            submitBtn.style.opacity = '1';
        }
    });
});
