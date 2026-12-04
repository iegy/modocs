# First R09 Windows candidate

Windows engine proof completed the offline runtime round trip at bb86ceda. In the synthetic XLSX, C2 changed from the input addition to A2*B2. Independent openpyxl inspection of the actual Windows output found A2 = 7, B2 = 6, C2 formula =A2*B2, cached C2 = 42, worksheet Fixtures and unchanged A1 text. The job logged 45 active outbound block rules. [Windows engine run](https://github.com/iegy/modocs/actions/runs/47349887239) · [Original engine evidence](https://github.com/iegy/modocs/actions/runs/47349887239/artifacts/15849262856)

Staged Windows close, insertion, selection removal, Undo and desktop keyboard input passed. The package job assembled Setup and Portable and published the [manifest](SHA256SUMS). The [packaged desktop](https://github.com/iegy/modocs/actions/runs/47349887182/job/145102719997) tests the new template on both distributions. [Full Windows run](https://github.com/iegy/modocs/actions/runs/47349887182)

[Mohammed Hussein | iegy.net](https://iegy.net)
