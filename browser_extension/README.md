# Browser Extension: JD Clipper (`browser_extension/`)

A minimal Manifest V3 browser extension that reads selected text or the main job posting description from the active page **only when you click it**, and opens your own AI Campus Placement Agent instance with the job description prefilled.

## Permissions Requested (Least Privilege)
- **`activeTab`**: Grants temporary read access to the currently active tab *only* when you explicitly click the extension button. No background access to other tabs or sites.
- **`scripting`**: Injects the extraction helper into the active tab on click to read selected text or the job description block.
- **`storage`**: Saves your own configured app instance URL locally (`chrome.storage.local`).

**Not requested:** `history`, `tabs`, `<all_urls>`, or any persistent content scripts. The extension never collects browsing history and never makes network requests to any third-party server.

## Supported Job Sites
- **LinkedIn** (`.jobs-description__content`, `.jobs-box__html-content`, `.show-more-less-html__markup`)
- **Indeed** (`#jobDescriptionText`, `.jobsearch-jobDescriptionText`)
- **Internshala** (`#internship_details`, `.internship_details`)
- **Naukri** (`.job-desc`)
- **Greenhouse / Lever** (`.posting-page .section-wrapper`, `#content .section-wrapper`)
- Any other site via highlighted text selection or `<main>`/`<article>` fallback.

## Load Unpacked (Chrome / Edge / Brave)
1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select the `browser_extension/` folder.
3. Open a job posting, click the **JD Clipper** icon, verify your app URL (default `http://127.0.0.1:5000`), and click **Clip & Send to App**.
