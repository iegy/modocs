# Packaged pivot refresh and Save modes

[Windows run 47404762856](https://github.com/iegy/modocs/actions/runs/47404762856) tested harness `68ac37c737ff14f20916be653bd8c3b1e942b647` on the exact f39460b Setup and Portable package hashes. Both distributions completed native XLSX pivot selection, source edit, refresh, Save As, Save a Copy, in-place Save, previous-version preservation and reopen. The input fixture hash stayed unchanged. [Full job and logs](https://github.com/iegy/modocs/actions/runs/47404762856/job/145292393652) · [Full GUI artifact](https://github.com/iegy/modocs/actions/runs/47404762856/artifacts/15880028080)

Independent XML inspection of all six archived workbooks verified the updated Sales!B2=12 and Summary!B4=21 in both the updated file and saved copy, and Sales!B2=7 and Summary!B4=16 in the preserved previous version, for both distributions. Sales!B3 kept 6. Both the pivot definition and displayed Summary!A4 retained إجمالي المبيعات in every file. [Inspection log](independent-pivot-inspection.log) · [Workbook hashes](SHA256SUMS)

The full mixed suites later stopped at the name-box commit in the conditional BIFF8 fixture (Portable typed B3 and landed on B4) and chart BIFF8 fixture (Installed typed B2 and landed on B3). In both cases native focus stayed on the grid's host HWND and the unexpected row was visible before any corresponding cell edit. [Portable logs and capture](portable/) · [Installed logs and capture](installed/) · [Earlier controlled replay](../name-box-8739728/)

[Mohammed Hussein | iegy.net](https://iegy.net)
