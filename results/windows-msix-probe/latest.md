# windows-msix-probe

- status: **failure**
- commit: 0016fcf0a26a3f19fe09078d7bdaccc7c74bc412
- run: https://github.com/iegy/modocs/actions/runs/46559050719
- finished (UTC): 2026-12-01T02:10:55Z
- runner: Windows/X64, 4 cpu,  GB RAM, free disk: 121G

## log (last 400 lines)
```
dotnet 11.0.100 tfm=net11.0
  Determining projects to restore...
C:\Program Files\dotnet\sdk\11.0.100\Sdks\Microsoft.NET.Sdk\targets\Microsoft.NET.TargetFrameworkInference.targets(109,5): error NETSDK1241: The TargetFramework property is empty. Specify a value for the TargetFramework property in your project file. [D:\a\modocs\modocs\src\windows\pipeline-probe\MoDocs.csproj]
appcert.exe: C:\Program Files (x86)\Windows Kits\10\App Certification Kit\appcert.exe
```
