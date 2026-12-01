# windows-msix-probe

- status: **success**
- commit: a48546731df0ce403690c57a5584d5fdabd47292
- run: https://github.com/iegy/modocs/actions/runs/46560224222
- finished (UTC): 2026-12-01T02:20:38Z
- runner: Windows/X64, 4 cpu,  GB RAM, free disk: 122G

## log (last 400 lines)
```
dotnet 11.0.100 tfm=net11.0
  Determining projects to restore...
  Restored D:\a\modocs\modocs\src\windows\pipeline-probe\MoDocs.csproj (in 7.51 sec).
  MoDocs -> D:\a\modocs\modocs\src\windows\pipeline-probe\bin\Release\net11.0\win-x64\MoDocs.dll
  MoDocs -> D:\a\modocs\modocs\build\probe\
OK: manifest identity matches Partner Center values
Microsoft (R) MakeAppx Tool

Version 10.0.26100.9457

Copyright (C) Microsoft. All rights reserved.



The path (/p) parameter is: "\\?\D:\a\modocs\modocs\dist\MoDocs-Windows.msix"

The content directory (/d) parameter is: "\\?\D:\a\modocs\modocs\dist\stage"

Enumerating files from directory "\\?\D:\a\modocs\modocs\dist\stage"

Packing 7 file(s) in "\\?\D:\a\modocs\modocs\dist\stage" (content directory) to "\\?\D:\a\modocs\modocs\dist\MoDocs-Windows.msix" (output file name).

Memory limit defaulting to 8587180032 bytes.

Using "\\?\D:\a\modocs\modocs\dist\stage\AppxManifest.xml" as the manifest for the package.

Processing "\\?\D:\a\modocs\modocs\dist\stage\Assets\Square150x150Logo.png" as a payload file.  Its path in the package will be "Assets\Square150x150Logo.png".

Processing "\\?\D:\a\modocs\modocs\dist\stage\Assets\StoreLogo.png" as a payload file.  Its path in the package will be "Assets\StoreLogo.png".

Processing "\\?\D:\a\modocs\modocs\dist\stage\Assets\Square44x44Logo.png" as a payload file.  Its path in the package will be "Assets\Square44x44Logo.png".

Processing "\\?\D:\a\modocs\modocs\dist\stage\Assets\Wide310x150Logo.png" as a payload file.  Its path in the package will be "Assets\Wide310x150Logo.png".

Processing "\\?\D:\a\modocs\modocs\dist\stage\MoDocs.pdb" as a payload file.  Its path in the package will be "MoDocs.pdb".

Processing "\\?\D:\a\modocs\modocs\dist\stage\MoDocs.exe" as a payload file.  Its path in the package will be "MoDocs.exe".

Package creation succeeded.

OK: manifest identity matches Partner Center values
Done Adding Additional Store
Successfully signed: dist\MoDocs-Windows-TESTSIGNED.msix

launched 2026-12-01T02:20:33.5584567Z
args: 
base: C:\Program Files\WindowsApps\iegy.netMOHAMMEDHUSSEIN.MoDocs_0.0.1.0_x64__g4tsa1896qc42\
Successfully reset the testing configuration.

The '/reportoutputpath' argument must be valid path to the report file.

For more information, please run APPCERT.EXE /?
WACK produced no report
appcert.exe: C:\Program Files (x86)\Windows Kits\10\App Certification Kit\appcert.exe
```
