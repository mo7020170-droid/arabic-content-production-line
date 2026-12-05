# Content QA checklist (apply to every output before shipping)

1. Every number or claim is verified against the actual sold product file, or explicitly marked "needs verification".
2. No result promises (never "you will sell more").
3. Unified digit style within one output (Arabic ٠١٢٣ or Latin 123, never mixed).
4. No prices in captions or pins.
5. Reels: music included, big legible text, CTA above y=1550 in 9:16, audio peak around -3 dBTP, mean -18..-14 dB.
6. Fonts: NotoSansArabic-Bold has no Latin letters and no "+" or "|" — strip them from titles.
7. Arabic shaping via Pillow raqm with direction='rtl' — never arabic_reshaper/bidi.
8. No publishing without the owner's explicit approval after human design review.
9. Money or complaint comments: never reply from the brand account, escalate to the owner.
10. KDP books: read the copyright page inside the finished PDF and match it against the Amazon AI declaration on all three axes - text, images, translation. They must agree before upload (docs/KDP-AI-DISCLOSURE.md).
11. Video AI disclosure goes in the description, never on screen. First line of every description: `This video was made with AI tools.` If the description is in Arabic, put the Arabic sentence on the same line next to it: `الفيديو ده اتعمل بأدوات ذكاء اصطناعي.` Both together. Then set the upload metadata flag at upload. No disclosure bill burned into any video (owner's decision, 5 Dec 2026).
