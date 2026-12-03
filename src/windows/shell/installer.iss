[Setup]
AppId=iegy.MoDocs.R05
AppName=MoDocs
AppVersion=0.5.0
AppPublisher=Mohammed Hussein | iegy.net
DefaultDirName={localappdata}\Programs\MoDocs-R05
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputBaseFilename=MoDocs-setup-x64
Compression=zip/1
UninstallDisplayIcon={app}\MoDocs.exe
DisableProgramGroupPage=yes
[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userprograms}\MoDocs"; Filename: "{app}\MoDocs.exe"
