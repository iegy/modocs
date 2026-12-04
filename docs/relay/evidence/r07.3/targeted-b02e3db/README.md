# Targeted Windows desktop evidence for the first R07.3 candidate

The Windows Server run exercised Setup and Portable from commit `b02e3db28a3f283fce53c7acce31fa20b9600e59`. The package manifest matches the staged archive. The original PNGs and the scenario logs are from GitHub artifact 15838354489. Logs use LF in Git. [Windows job](https://github.com/iegy/modocs/actions/runs/47330773196/job/145036477506) · [Original archive](https://github.com/iegy/modocs/actions/runs/47330773196/artifacts/15838354489)

- All four palettes passed on a live editor in both Arabic tab orientations. At 640 × 420 and 96 DPI the editor held a 255 × 286 viewport. At the measured 120 DPI scaled minimum of 796 × 513 it held a 294 × 352 viewport. [Arabic layout](hybrid-layout/) · [125% DPI](scaled-layout/)
- A physical pointer hovered the live Writer line-spacing button at (330, 165). The captured native tooltip pixels show «اضبط تباعد الأسطر». [Tooltip crop](native-hover/ar-native-line-spacing-tooltip.png) · [Uncropped Windows desktop](native-hover/ar-office-hover-desktop.png)
- Protected restoration checked pinned state, skipped unsafe and missing files and preserved originals. The Arabic Setup wizard passed real pointer navigation, attribution placement, optional association registration and uninstall. [Protected restore](protected-restore/) · [Setup wizard](localized-setup/)

This evidence applies to the first candidate. The later Home clipping correction needs its own Windows captures before owner review.
