# Pakistan MCQs: MCQ website (Pakistani job aur entry tests ke liye)

## Is mein kya hai
- **210 original MCQs** (8 subjects, Urdu bhi shamil), aur roz ~12 naye MCQs (2 subjects). Har sawal ke saath jawab aur aasaan wazahat hai.
- **Daily MCQs page:** roz ke naye sawal tareekh ke saath.
- **Progress:** visitor ka score uske apne browser mein yaad rehta hai.
- **Share image** (`assets/og.png`): WhatsApp ya Facebook par link share karne par yeh tasveer nazar aati hai.
- **10 test guide pages:** NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA, OTS, PTS aur ETC (HEC).
- **Timed test:** 20 sawal aur 20 minute, aakhir mein score aur har sawal ki wazahat.
- **Search box:** koi bhi sawal dhoondein.
- **SEO:** har page ka title aur description, sitemap.xml, robots.txt, canonical links, aur structured data (Quiz, FAQ, Breadcrumb).
- **AI SEO:** AI search engines (ChatGPT, Perplexity, Google AI) ko allow kiya gaya hai, `llms.txt` file hai, aur jawab saaf aur seedhe likhe gaye hain.
- **Mobile friendly** hai, aur phone ki dark mode mein bhi theek dikhti hai.
- **Auto posting (past paper system):** har roz ~12 naye MCQs khud add hote hain:
  1. `data/topics.json` mein woh topics hain jo past papers mein baar baar aate hain. Jo topic sab se kam cover hua ho, woh pehle chunta hai.
  2. Gemini Google Search se PPSC, FPSC, NTS waghera ke past papers dhoond kar sirf **facts** nikalta hai (kisi website ke alfaaz nahi).
  3. Un facts par apne alfaaz mein naye sawal banata hai (rephrase).
  4. Har sawal dobara bina jawab dekhe hal karta hai (Google Search ke saath). Jawab na mile to sawal hata deta hai. Milte-julte sawal bhi hat jaate hain.
  5. Har Sunday naye "baar baar aane wale" topics dhoond kar list mein add karta hai.
  6. Aise sawalon par website par "Past paper topic" ka label lagta hai.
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
5. Domain lene ke baad `data/site.json` mein `site_url` ko `https://pakistanmcqs.com` kar dein. Abhi yeh `https://sarmads050.github.io/pakistanmcqs.com` hai. `contact_email` bhi bhar dein.
   - Google Search Console ka code mile to usay `google_site_verification` mein daal dein.
6. Jab website par 30 se 50 din ka content ho jaye, to **Google Search Console** mein sitemap submit karein, phir **AdSense** ke liye apply karein.
7. AdSense approve ho jaye to `adsense_client` mein apna code daal dein (jaise `ca-pub-123...`). Ads aur `ads.txt` file khud ban jayenge.

## Apne computer par dekhna
```bash
python3 build.py
python3 -m http.server -d dist 8000
```
Phir browser mein `http://localhost:8000` kholein.

## AdSense kaise on karein (jab approval mil jaye)

`data/site.json` mein sirf 2 cheezen likhni hain:

- `"adsense_client": "ca-pub-XXXXXXXXXXXXXXXX"` — AdSense ki publisher ID
- `"adsense_slot": "1234567890"` — AdSense mein banaya hua ek "Display ad" unit ka number

Phir push karo. Website khud ye sab kar degi: har page par AdSense script, `ads.txt` file, aur ad ki jagahen.

Ads sirf content ke beech aati hain:
- subject page par 5th aur 15th MCQ ke baad, aur page ke aakhir mein
- test ke dauran koi ad nahi, sirf result ke baad
- koi pop-up ya chipakne wala (sticky) ad nahi

AdSense dashboard mein Auto ads ke "Anchor" aur "Vignette" (full screen) ads OFF rakhna, taake students tang na hon.

Bina asli ID ke ad ki jagahen dekhne ke liye: `python3 build.py --ads-demo`
