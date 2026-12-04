# Arabic native Writer tooltip verification at f500ee0

GitHub's artifact SHA-256 is `a5fc4b73c47c95a9b47bc1ba2aed26a66c259b8c842f546cd5664a7bac92001e`. The native writer probe opened each control under the pointer and waited for a real tooltip window to appear and disappear. Both accessibility trees, matched distribution digests, desktop screenshots and four unmodified tooltip crops are archived.

| Command | Rendered tooltip |
|---|---|
| Start alignment | حاذِ إلى البداية |
| End alignment | حاذِ إلى النهاية |
| Outline format | جدد نسَق المخطط |
| New style from selection | إنشاء طراز من التحديد (Shift+F11) |

The style command was verified after moving the wide frame horizontally and mirroring the item offset from its accessibility toolbar. The fourth target was x=794 and the resulting native tooltip appeared at x=626 with a width of 172. Independent visual inspection matched all four crops. Arabic OCR separately matched the alignment and style text, while the compact outline crop was checked visually.

[Native Windows result](https://github.com/iegy/modocs/actions/runs/47221027433/artifacts/15782046859)

The desktop artifact SHA-256 is `278b2effd5c61afb9f4174f3bffe104ee22eef27278ebc0af6cfcc14c293858f`. Both distributions independently passed advanced Arabic ODT creation, RTL landscape, table and comments, native Find and Replace, revision review, spelling, protected recovery and live PDF. Both produced independently verified virtual-printer PDFs. The installed preview screenshot shows the Arabic toolbar and real bilingual page. The portable preview screenshot was taken before the page painted, so Portable still needs a visible preview capture. Both image scenarios left the file picker open. Direct window text injection was readable from the edit control immediately before submission, but the real picker later showed an empty filename. The next harness types the path through native Unicode input, verifies it and physically clicks Open.

[Windows desktop archive](https://github.com/iegy/modocs/actions/runs/47221027433/artifacts/15782873106) · [Independent virtual print job](https://github.com/iegy/modocs/actions/runs/47221027433)

Use `python3 verify-odt.py` with Poppler installed to repeat independent inspection of the archived ODT and live PDFs. The script checks actual RTL landscape properties, revision and spelling results, and bilingual PDF markers. [Results](odt-inspection.log)
