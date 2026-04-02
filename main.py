from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from bs4 import BeautifulSoup
import httpx
import urllib.parse

app = FastAPI()

BASE_URL = "https://uzbeklar.biz"

async def get_html(url: str, method="GET", data=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": BASE_URL,
        "Origin": BASE_URL
    }
    async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
        if method == "POST":
            # Sayt qidiruvni POST orqali qabul qiladi
            response = await client.post(url, data=data)
        else:
            response = await client.get(url)
        return response.text

def parse_movies(html: str):
    soup = BeautifulSoup(html, "html.parser")
    movies = []
    
    # Qidiruv natijalari uchun asosiy konteynerni topamiz
    # Uzbeklar.biz da qidiruv natijalari ham, asosiy sahifa ham "short-item" klassida bo'ladi
    items = soup.find_all("div", class_="short-item")
    
    if not items:
        # Ba'zida qidiruv natijalari boshqa klassda bo'lishi mumkin, shuni tekshiramiz
        items = soup.select(".short-item, .ber_item")

    for item in items:
        try:
            title_tag = item.find("a", class_="short-title")
            if not title_tag: continue
            
            title = title_tag.text.strip()
            movie_url = title_tag['href']
            if not movie_url.startswith("http"):
                movie_url = BASE_URL + movie_url
            
            img_tag = item.find("img")
            img_url = ""
            if img_tag:
                img_url = img_tag.get('src', '')
                if img_url.startswith("/"):
                    img_url = BASE_URL + img_url

            movies.append({
                "title": title,
                "url": movie_url,
                "image": img_url
            })
        except:
            continue
    return movies

@app.get("/api/movies")
async def api_movies(q: str = None):
    if q:
        # Qidiruv uchun POST parametrlari
        search_data = {
            "do": "search",
            "subaction": "search",
            "search_start": 0,
            "full_search": 0,
            "result_from": 1,
            "story": q
        }
        html = await get_html(f"{BASE_URL}/index.php?do=search", method="POST", data=search_data)
    else:
        html = await get_html(BASE_URL)
    
    results = parse_movies(html)
    return results

@app.get("/api/watch")
async def api_watch(url: str):
    html = await get_html(url)
    soup = BeautifulSoup(html, "html.parser")
    # Iframe qidirish (video pleyer uchun)
    iframe = soup.find("iframe")
    if not iframe:
        # Ba'zan pleyer boshqa elementda bo'lishi mumkin
        iframe = soup.find("div", class_="video-player").find("iframe") if soup.find("div", class_="video-player") else None

    if iframe:
        src = iframe.get("src")
        if src and src.startswith("//"):
            src = "https:" + src
        return {"video_url": src}
    return {"video_url": None}

@app.get("/", response_class=HTMLResponse)
async def index():
    # Bu yerda o'sha oldingi chiroyli HTML kodingiz turadi
    # Faqat Search funksiyasidagi xatoliklarni oldini olish uchun JS ni biroz to'g'irlaymiz
    return """
    <!DOCTYPE html>
    <html lang="uz">
    <head>
        <meta charset="UTF-8">
        <title>AllCinema - Qidiruv</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;700&display=swap" rel="stylesheet">
        <style>body { font-family: 'Plus Jakarta Sans', sans-serif; background-color: #0f172a; color: white; }</style>
    </head>
    <body class="p-6">
        <div class="max-w-5xl mx-auto">
            <div class="flex justify-between items-center mb-10">
                <h1 class="text-3xl font-bold text-blue-500">ALLCINEMA</h1>
                <div class="flex gap-2">
                    <input type="text" id="q" class="bg-slate-800 border border-slate-700 px-4 py-2 rounded-lg outline-none" placeholder="Kino nomi...">
                    <button onclick="search()" class="bg-blue-600 px-6 py-2 rounded-lg font-bold">Qidirish</button>
                </div>
            </div>

            <div id="player" class="hidden mb-10 p-4 bg-slate-800 rounded-2xl">
                <iframe id="video" src="" class="w-full aspect-video rounded-xl" frameborder="0" allowfullscreen></iframe>
            </div>

            <div id="grid" class="grid grid-cols-2 md:grid-cols-4 gap-6"></div>
        </div>

        <script>
            async function load(q = '') {
                const grid = document.getElementById('grid');
                grid.innerHTML = 'Yuklanmoqda...';
                const res = await fetch(`/api/movies?q=${encodeURIComponent(q)}`);
                const data = await res.json();
                grid.innerHTML = '';
                if(data.length === 0) { grid.innerHTML = 'Kino topilmadi.'; return; }
                data.forEach(m => {
                    grid.innerHTML += `
                        <div class="bg-slate-800 rounded-xl overflow-hidden cursor-pointer hover:scale-105 transition" onclick="watch('${m.url}')">
                            <img src="${m.image}" class="w-full h-60 object-cover">
                            <p class="p-3 text-sm font-bold">${m.title}</p>
                        </div>
                    `;
                });
            }
            async function watch(url) {
                const res = await fetch(`/api/watch?url=${encodeURIComponent(url)}`);
                const data = await res.json();
                if(data.video_url) {
                    document.getElementById('video').src = data.video_url;
                    document.getElementById('player').classList.remove('hidden');
                    window.scrollTo(0,0);
                } else { alert("Pleyer topilmadi"); }
            }
            function search() { load(document.getElementById('q').value); }
            load();
        </script>
    </body>
    </html>
    """

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)