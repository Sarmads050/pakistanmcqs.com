# Pakistan MCQs: MCQ website (Pakistani job aur entry tests ke liye)

## Is mein kya hai
- **183 original MCQs** (7 subjects). Har sawal ke saath jawab aur aasaan wazahat hai.
- **10 test guide pages:** NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA, OTS, PTS aur ETC (HEC).
- **Timed test:** 20 sawal aur 20 minute, aakhir mein score aur har sawal ki wazahat.
- **Search box:** koi bhi sawal dhoondein.
- **SEO:** har page ka title aur description, sitemap.xml, robots.txt, canonical links, aur structured data (Quiz, FAQ, Breadcrumb).
- **AI SEO:** AI search engines (ChatGPT, Perplexity, Google AI) ko allow kiya gaya hai, `llms.txt` file hai, aur jawab saaf aur seedhe likhe gaye hain.
- **Mobile friendly** hai, aur phone ki dark mode mein bhi theek dikhti hai.
- **Auto posting:** har roz 10 naye MCQs khud add hote hain, aur har sawal AI se do baar check hota hai.
- AdSense ke liye zaroori pages bhi hain: About, Contact, Privacy Policy, Terms aur Disclaimer.

## Files
| File | Kaam |
|---|---|
| `data/site.json` | Website ka naam, address, AdSense code, email, Instagram link |
| `data/mcqs/*.json` | Saare sawal (har subject ki alag file) |
| `data/tests.json` | Testing services ki maloomat |
| `build.py` | Website banata hai (`dist/` folder mein) |
| `scripts/auto_post.py` | Roz naye sawal add karta hai |
| `.github/workflows/daily.yml` | Roz khud chalta hai: naye sawal add karta hai aur website update karta hai |

## Chalane ke steps
1. **GitHub account** banayein aur yeh folder ek nayi repository mein daal dein.
2. Repository mein jayein: **Settings → Pages → Source: "GitHub Actions"**.
3. **Gemini key:** [aistudio.google.com](https://aistudio.google.com) se free API key banayein. Phir GitHub mein **Settings → Secrets and variables → Actions → New secret** par jayein. Naam `GEMINI_API_KEY` rakhein aur key paste kar dein.
4. **Domain** `pakistanmcqs.com` khareedein, aur GitHub Pages mein custom domain laga dein.
5. `data/site.json` mein `site_url` ki jagah apna domain likhein, aur `contact_email` bhi bharein.
6. Jab website par 30 se 50 din ka content ho jaye, to **Google Search Console** mein sitemap submit karein, phir **AdSense** ke liye apply karein.
7. AdSense approve ho jaye to `adsense_client` mein apna code daal dein (jaise `ca-pub-123...`). Ads aur `ads.txt` file khud ban jayenge.

## Apne computer par dekhna
```bash
python3 build.py
python3 -m http.server -d dist 8000
```
Phir browser mein `http://localhost:8000` kholein.
