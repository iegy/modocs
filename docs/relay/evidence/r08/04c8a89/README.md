# Actual Arabic Writer tooltip crops at 04c8a89

GitHub's artifact SHA-256 is `b893f75d191f6f4d3ecf40b416234d705d9028e5f7f8baf37524bdba833f0402`. The recorded HWNDs and bounds are in the native harness log and both accessibility trees are retained.

| Control | Rendered tooltip crop | Native visual result |
|---|---|---|
| Start alignment | حاذِ إلى البداية | Verified |
| End alignment | حاذِ إلى النهاية | Verified |
| Outline format | جدد نسَق المخطط | Verified |
| New style from selection | لون الخط (أحمر غامق 2) | Incorrect target after frame movement |

Visual inspection confirmed the first three. Local Tesseract Arabic OCR also recognized both alignment crops and confirmed that the fourth displayed font-color quick help. The shifted frame moved from x=8 to x=-568 while VCL still reported the original toolbar x=8. The fourth hit had incorrectly used the shifted frame's left boundary to reinterpret the old accessibility coordinates. The harness now derives the control offset from the toolbar's own left boundary and applies it to the actual mirrored frame. The fourth rendered tooltip needs another actual pointer run.

[Windows artifact](https://github.com/iegy/modocs/actions/runs/47218973464/artifacts/15780412849)

The separate packaged format archive has SHA-256 `1a75bcc170bec3b3f68826dcdfbd6b2cfeed3831ce19001da30c1132fd29cd37`. It repeated the verified RTF, DOC and template results on the updated resource build. The old harness still displayed the same file-not-found picker on both ODT scenarios. The next candidate uses the corrected filename field, isolates image/print from editing and rechecks RTL page defaults. [Packaged format results](https://github.com/iegy/modocs/actions/runs/47218973464/artifacts/15781297502)
