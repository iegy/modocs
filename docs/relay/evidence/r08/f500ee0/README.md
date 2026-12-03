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
