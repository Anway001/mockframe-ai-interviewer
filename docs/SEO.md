# SEO audit, Streamlit Cloud limitations, and free indexing checklist

Audit date: 2026-12-25
Live app: <https://anway-mockframe.streamlit.app/>
Repository: <https://github.com/Anway001/mockframe-ai-interviewer>

## 1. Audit findings (before changes)

| Area | Finding |
| --- | --- |
| Page title | `st.set_page_config` used `MockFrame \| AI Mock Interviewer`. Working, but did not include the primary "free AI mock interview practice" phrase. |
| Meta description | No `<meta name="description">` in the document head. Streamlit's `st.set_page_config` has no description parameter (verified against the Streamlit API docs and open Streamlit issues #16634, #16878, and #16987). Community Cloud emits `og:description` from the GitHub repository description instead. |
| Favicon | `page_icon="M"` produced `<link rel="shortcut icon" href="M">`, a broken relative favicon link. Changed to a standard emoji icon (`🎤`). |
| Heading structure | One `H1` ("Make your next interview feel familiar.") and six `H2`s existed, but most headings were slogan-style and did not describe the product in search-friendly language. |
| Introductory copy | Hero copy was short and did not clearly state "free AI mock interviewer", "upload your resume", "text or video interviews", or "AI-powered feedback". |
| Keywords | The target phrases (free AI mock interview, AI interview practice, resume-based mock interview, interview preparation tool, AI interviewer, technical interview practice) appeared rarely or not at all. |
| Internal navigation | Section anchors existed ("Flow", "Modes", "Scoring", "Auth & Demo", "Stack") but labels were terse; no footer navigation or GitHub link. |
| Start-practice link | Present in the header and hero, but the hero CTA was generic ("Start Free Interview"). |
| Footer | Minimal footer with no navigation, no CTA, and no descriptive product copy. |
| Crawlability | Public HTTPS URL returns HTTP 200 without login. For Googlebot and Bingbot user agents, Streamlit Cloud serves a prerendered HTML page (about 84 KB) containing the title, canonical link, Open Graph tags, and the full landing markup. Regular browsers receive the JavaScript app shell (about 9.8 KB). |
| Canonical URL | Streamlit Cloud emits `<link rel="canonical" href="https://anway-mockframe.streamlit.app">`. No action needed. |
| `robots.txt` / `sitemap.xml` | Requests to `/robots.txt` and `/sitemap.xml` return the app HTML shell (HTTP 200, `text/html`), not real files. Community Cloud does not let apps serve custom root-level files, so no fake sitemap or robots file was added. |
| Subdomain | `anway-mockframe.streamlit.app` is HTTPS, public, free, and brand-recognizable. Community Cloud lets you customize the subdomain under App settings → General → App URL (6–63 characters) if a shorter name is desired. Changing it changes the canonical URL, so only do it once and update links afterward. |
| Unused prototype | `landing.html` is a static design prototype that is not served by Streamlit Cloud and is not linked from the app. It does not affect search indexing. |
| Requirements | `streamlit>=1.40.0` lets Community Cloud install the current Streamlit release, which provides crawler prerendering. Do not pin to the older local 1.40.2 unless you intentionally want to lose that behavior. |

## 2. Changes made

- `app.py`
  - Added `SEO_TITLE`, `SEO_DESCRIPTION`, and `SEO_GITHUB_URL` constants.
  - Updated `st.set_page_config` with the title `MockFrame – Free AI Mock Interview Practice`, `page_icon="🎤"`, and `menu_items` (Get help, Report a bug, About).
  - Rewrote the landing page:
    - One `H1`: "Free AI mock interview practice, built around your resume."
    - Hero intro paragraph equal to the suggested meta description.
    - Descriptive `H2`/`H3` headings for how it works, interview modes, scorecard, demo/account, and tech stack.
    - Natural use of the target phrases; no hidden text or keyword stuffing.
    - Renamed section nav labels ("How it works", "Interview modes", "Scorecard", "Demo", "Tech stack").
    - Clear start links in the header, hero, and footer (`?mf_action=start`).
    - Descriptive footer with product summary, start CTA, GitHub link, footer navigation, and copyright line.
- `src/styles.py`
  - Added styles for `.section-lead`, footer CTA buttons, and footer navigation links; adjusted footer meta layout and mobile behavior.
- `README.md`
  - Added product description, live demo link, feature list, technology stack, screenshots note, SEO section, and updated smoke check text.
- `docs/SEO.md`
  - This document.

## 3. Metadata before and after

| Item | Before | After |
| --- | --- | --- |
| `page_title` | `MockFrame \| AI Mock Interviewer` | `MockFrame – Free AI Mock Interview Practice` |
| Favicon | `page_icon="M"` (broken `href="M"`) | `page_icon="🎤"` |
| Meta description | Not available in Streamlit Cloud's top-level `<head>` | Same limitation; the suggested description is now the visible hero intro paragraph and the `About` menu text, which Google can use for snippets. |
| Menu items | Streamlit defaults | Get help → README, Report a bug → GitHub issues, About → SEO description |
| `H1` | Make your next interview feel familiar. | Free AI mock interview practice, built around your resume. |
| Landing headings | Slogan-style `H2`s | Descriptive `H2`s about how it works, AI interview practice modes, resume-based feedback, demo/account, and interview preparation tooling |
| Footer | One line | Descriptive summary, CTA, GitHub link, footer navigation |
| Canonical | Emitted by Community Cloud | Unchanged (`https://anway-mockframe.streamlit.app`) |

## 4. Google Search Console verification: why the meta tag cannot be installed

The supplied verification token is an HTML-tag token:

```html
<meta name="google-site-verification" content="VcUcq-cvQg9R0gwCxAyRg-KofnxwBPXl_3ZIjbKb85I" />
```

Official Search Console verification methods were checked against Google's "Verify your site ownership" documentation and the live `*.streamlit.app` deployment:

| Method | Works on `*.streamlit.app`? | Why |
| --- | --- | --- |
| HTML tag | No | Google requires the `<meta>` tag inside the `<head>` of the non-logged-in homepage. Streamlit Community Cloud controls the top-level HTML document; app code only renders inside `<body>` after the app connects. `st.markdown` cannot edit `<head>`. |
| HTML file upload | No | Requires placing a specific HTML file at the root of the host (for example `https://anway-mockframe.streamlit.app/googleXXXX.html`). Community Cloud has no root-file upload or static-root hosting. |
| Google Analytics / Tag Manager | No | Requires the snippet directly in the `<head>`. Streamlit Cloud does not expose the document head for custom tags. |
| Domain DNS record | No | Requires control of the `streamlit.app` DNS zone, which belongs to Streamlit. |
| Google Sites / Blogger | Not applicable | The app is hosted on Streamlit Community Cloud. |

The live checks also confirmed:

- The `Google-Site-Verification/1.0` user agent receives the JavaScript shell without the app's rendered HTML, so client-side DOM tricks would not be seen by Search Console's verifier anyway.
- Streamlit maintainers have open feature requests for head meta tags and Search Console verification (#16634, #16987). Until those ship, there is no supported workaround.
- JavaScript/iframe head-injection hacks are fragile, not visible in raw HTML, and against Google's verification requirements, so they were intentionally not implemented.
- No fake verification tag or misleading workaround was added anywhere in the code or README.

**Conclusion:** Google Search Console cannot verify a `*.streamlit.app` property without a custom domain you control. This is a platform limitation, not an app bug. The site can still be discovered and indexed by Google through normal crawling of public links; Search Console just cannot show you its data or let you request indexing for this subdomain.

## 5. Free Google/Bing indexing checklist (no custom domain)

1. **Keep the app public.** In Streamlit Community Cloud, confirm sharing is public (no viewer allowlist or private app setting).
2. **Link the live app from GitHub.**
   - Repository → About (gear icon) → Website: `https://anway-mockframe.streamlit.app/`.
   - Update the About description to a concise, keyword-aware sentence, because Community Cloud uses the GitHub repository description for the `og:description` preview tag. Example: "MockFrame is a free AI mock interview practice app with resume-based questions, text and video modes, and AI-powered feedback."
   - Add repository topics: `streamlit`, `ai-interview`, `mock-interview`, `interview-preparation`, `resume-parser`, `groq`, `python`, `seo`.
3. **README link:** already added at the top of `README.md` (link to `https://anway-mockframe.streamlit.app/`).
4. **Push the changes to GitHub** (Streamlit Community Cloud auto-redeploys from the repository).
5. **Confirm the public page renders.** Open the live URL in a private window and verify:
   - the browser tab title is `MockFrame – Free AI Mock Interview Practice`;
   - the page shows the new `H1` and landing copy;
   - `?mf_action=start`, `?mf_action=demo`, and `?mf_action=login` still work;
   - login, demo, resume upload, text interview, video mode, and scorecard flows are unchanged.
6. **Share the public link from free, legitimate places** to create discoverable paths for crawlers: your Streamlit Community Cloud profile, GitHub profile/repository, LinkedIn/GitHub posts, developer communities, and portfolio pages. Natural links are the main way Google discovers a page without Search Console.
7. **Check indexing with a normal search** after a few days (crawling is not instant): search `site:anway-mockframe.streamlit.app` on Google and Bing. You can also check `https://www.google.com/search?q=MockFrame+free+AI+mock+interview` and Bing equivalents.
8. **Bing Webmaster Tools:** the same verification limitation applies (it also requires a meta tag or root verification file), so do not add fake verification files. Bing still discovers the site through links and the GitHub repository.
9. **Do not add** `sitemap.xml`, `robots.txt`, or `google*.html` files in the repository expecting Streamlit Cloud to serve them at the site root; they would not be served there and would be misleading.
10. **If you ever want Search Console data**, the supported path is to serve the app on a domain you control (for example via a free-tier reverse proxy or custom domain hosting) and then use DNS or HTML-tag verification. That is optional and outside this task's no-domain/no-paid-services constraint.

## 6. Deployment on Streamlit Community Cloud

1. Commit and push the changes to the `main` branch of `https://github.com/Anway001/mockframe-ai-interviewer`:
   ```powershell
   git add app.py src/styles.py README.md docs/SEO.md
   git commit -m "Improve SEO metadata, landing content, and docs"
   git push
   ```
2. Streamlit Community Cloud watches the connected repository and usually redeploys within seconds to a couple of minutes. No dashboard changes are required for these code edits.
3. If the app does not refresh automatically, open <https://share.streamlit.io>, find the app, use the overflow menu (`⋮`) → **Reboot** (or **Clear cache** / hard-refresh the browser with Ctrl + Shift + R).
4. No new secrets or dependencies were added, so the existing app configuration stays valid.

## 7. Validation commands

```powershell
# Syntax checks
.\.venv\Scripts\python.exe -m py_compile app.py src\styles.py

# Landing page smoke check (no API key required)
.\.venv\Scripts\python.exe -c "from streamlit.testing.v1 import AppTest; app=AppTest.from_file('app.py').run(); print('exceptions:', len(app.exception)); print('landing:', any('Free AI mock interview practice' in x.value for x in app.markdown))"

# Test suite
.\.venv\Scripts\python.exe -m pytest -q

# After deployment: inspect what crawlers receive from Streamlit Cloud
$ua = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
$html = (Invoke-WebRequest -Uri "https://anway-mockframe.streamlit.app/" -UseBasicParsing -UserAgent $ua).Content
[regex]::Match($html, "<title>(.*?)</title>").Groups[1].Value
[regex]::Match($html, "<h1[^>]*>(.*?)</h1>").Groups[1].Value
```

Note: four pre-existing `AppTest` tests in `tests/test_interview_flow.py` and `tests/test_live_demo.py` assume stale landing-page widget indexes (they click `app.button[1]`, but the landing demo/start actions are HTML anchor links). These failures exist before and after the SEO changes and are unrelated to them.
