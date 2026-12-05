# Content QA checklist (apply to every output before shipping)

1. Every number or claim is verified against the actual sold product file, or explicitly marked "needs verification".
2. No result promises (never "you will sell more").
3. Unified digit style within one output (Arabic ٠١٢٣ or Latin 123, never mixed).
4. No prices in captions or pins.
5. Reels: music included, big legible text, CTA above y=1550 in 9:16. Audio: target -14 LUFS, accepted -13 to -15.5 LUFS, true peak never above -2.0 dBTP. Reem measures loudness on the delivered file; the teams' own figures are not taken as given.
6. Fonts: NotoSansArabic-Bold has no Latin letters and no "+" or "|" — strip them from titles.
7. Arabic shaping via Pillow raqm with direction='rtl' — never arabic_reshaper/bidi.
8. No publishing without the owner's explicit approval after human design review.
9. Money or complaint comments: never reply from the brand account, escalate to the owner.

10. AI disclosure goes in the description only, as the first line: `This video was made with AI tools.` + «الفيديو ده اتعمل بأدوات ذكاء اصطناعي.» Never on screen — no burned pill, badge or caption line in the video itself, and none in any template or preset used for new renders. A video that already shipped with a burned line is not re-uploaded to remove it. Why `with` and not the alternative: the alternative credits the tools as the maker of the video, which overstates it — the team makes the video, the tools assist — and `with` is the platforms' own wording (Meta labels AI content «Made with AI»). This line is copied verbatim from here into every description; a difference of even one word means a new file and a new hash.
11. KDP books: read the copyright page inside the finished PDF and match it against the Amazon AI declaration on all three axes - text, images, translation. They must agree before upload (docs/KDP-AI-DISCLOSURE.md).
12. Upload metadata flag: set the platform's AI-content metadata question at upload (YouTube Studio asks about altered or synthetic content). The description line does not replace it (owner's decision, 5 Dec 2026).
13. Upload session (provisional, from the 5 Dec 2026 diagnosis in docs/YOUTUBE-UPLOAD.md): if any page asks "Verify it's you" or re-verification, close that session and open a new one before uploading. Upload with `cloud_browser upload-file`, keep its full output (`bytes`, `loaded_size`, `uploaded`), and before pressing Next measure the file size shown on the page against the approved file. Max two attempts, then a new session, then a re-encode with a new hash and Reem's approval.
