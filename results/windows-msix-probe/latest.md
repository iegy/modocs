# windows-msix-probe

- status: **success**
- commit: 4682bca9281b4e6d41f908cbda6165f94c7be91d
- run: https://github.com/iegy/modocs/actions/runs/46560462586
- finished (UTC): 2026-12-01T02:23:05Z
- runner: Windows/X64, 4 cpu,  GB RAM, free disk: 122G

## log (last 400 lines)
```
dotnet 11.0.100 tfm=net11.0
  Determining projects to restore...
  Restored D:\a\modocs\modocs\src\windows\pipeline-probe\MoDocs.csproj (in 6.47 sec).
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

launched 2026-12-01T02:22:18.7141310Z
args: 
base: C:\Program Files\WindowsApps\iegy.netMOHAMMEDHUSSEIN.MoDocs_0.0.1.0_x64__g4tsa1896qc42\
Successfully reset the testing configuration.
    Beginning execution of task Detect app type from package.
    Task Detect app type from package execution result was success.
    Note: Test application type - Centennial.
    Note: Running tests without application deployment.
    Beginning execution of task Clear the network isolation loopback exemption.
    Beginning execution of task Extract files from package.
    Task Clear the network isolation loopback exemption execution result was success.
    Task Extract files from package execution result was success.
    Beginning execution of task Performs app package deployment/cleanup in the IDE scenario..
    Beginning execution of task Modify status of the TAEF service.
    Task Modify status of the TAEF service execution result was success.
    Task Performs app package deployment/cleanup in the IDE scenario. execution result was success.
    Beginning execution of task Program inventory.
    Task Program inventory execution result was success.
    Beginning execution of task App resources.
    Beginning execution of task File association verbs.
    Task App resources execution result was success.
    Task File association verbs execution result was success.
    Beginning execution of task Registry checks.
    Beginning execution of task Decompress app files.
    Task Decompress app files execution result was success.
    Task Registry checks execution result was success.
    Beginning execution of task ExclusiveTo attribute.
    Beginning execution of task Type location.
    Task Type location execution result was success.
    Task ExclusiveTo attribute execution result was success.
    Beginning execution of task Type name case-sensitivity.
    Beginning execution of task Type name correctness.
    Task Type name correctness execution result was success.
    Task Type name case-sensitivity execution result was success.
    Beginning execution of task General metadata correctness.
    Beginning execution of task Properties.
    Task Properties execution result was success.
    Task General metadata correctness execution result was success.
    Beginning execution of task Banned file analyzer.
    Beginning execution of task Resource Packages.
    Task Resource Packages execution result was success.
    Task Banned file analyzer execution result was success.
    Beginning execution of task Install signed driver and executable files.
    Beginning execution of task Special use capabilities.
    Task Special use capabilities execution result was success.
    Task Install signed driver and executable files execution result was success.
    Beginning execution of task User account control run level.
    Task User account control run level execution result was success.
    Beginning execution of task Archive files usage.
    Beginning execution of task Dependency information.
    Task Archive files usage execution result was success.
    Task Dependency information execution result was success.
    Beginning execution of task Platform appropriate files.
    Task Platform appropriate files execution result was success.
    Beginning execution of task Application count.
    Beginning execution of task App manifest.
    Task Application count execution result was success.
    Task App manifest execution result was success.
    Beginning execution of task Branding.
    Beginning execution of task Debug configuration.
    Task Debug configuration execution result was success.
    Task Branding execution result was success.
    Beginning execution of task Blocked executables.
    Beginning execution of task DPIAwarenessValidation.
    Task DPIAwarenessValidation execution result was success.
    Task Blocked executables execution result was success.
    Beginning execution of task Enterprise Features.
    Beginning execution of task Private code signing.
    Task Private code signing execution result was success.
    Task Enterprise Features execution result was success.
    Beginning execution of task Decompress app files.
    Beginning execution of task Extract files from package.
    Task Decompress app files execution result was success.
    Task Extract files from package execution result was success.
    Beginning execution of task Performs app package deployment/cleanup in the IDE scenario..
    Beginning execution of task Modify status of the TAEF service.
    Task Modify status of the TAEF service execution result was success.
    Task Performs app package deployment/cleanup in the IDE scenario. execution result was success.
Windows App Certification Kit has finished testing your app. Please verify the results generated at D:\a\modocs\modocs\dist\wack.xml before submitting your app to the Microsoft Store.
WACK overall: WARNING
WACK : Digitally signed file test
WACK : User account control (UAC) test
WACK : Package compliance test
WACK : Windows security features test
WACK : App manifest resources tests
WACK : Debug configuration test
WACK : App Capabilities test
WACK : Windows Runtime metadata validation
WACK : Package sanity test
WACK : High-DPI support
appcert.exe: C:\Program Files (x86)\Windows Kits\10\App Certification Kit\appcert.exe
```
