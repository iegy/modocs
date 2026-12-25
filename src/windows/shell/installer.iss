[Setup]
AppId=iegy.MoDocs.R05
AppName=MoDocs
AppVersion=0.8.0-beta.2
AppPublisherURL=https://iegy.net
ChangesAssociations=yes
AppPublisher=Mohammed Hussein | iegy.net
DefaultDirName={localappdata}\Programs\MoDocs-R05
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputBaseFilename=MoDocs-setup-x64
#ifdef Release
Compression=lzma2/normal
SolidCompression=yes
LZMANumBlockThreads=4
#else
Compression=zip/1
#endif
UninstallDisplayIcon={app}\MoDocs.exe
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[CustomMessages]
english.AssociationTask=List MoDocs in Windows Default apps for supported documents
arabic.AssociationTask=إظهار MoDocs ضمن التطبيقات الافتراضية في ويندوز للمستندات المدعومة
english.WorkspaceDescription=MoDocs offline document workspace
arabic.WorkspaceDescription=مساحة MoDocs للعمل على المستندات دون اتصال
english.DocumentType=MoDocs Document
arabic.DocumentType=مستند MoDocs

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userprograms}\MoDocs"; Filename: "{app}\MoDocs.exe"

[Tasks]
Name: "associations"; Description: "{cm:AssociationTask}"; Flags: unchecked

[Registry]
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "MoDocs"; ValueData: "Software\iegy\MoDocs\Capabilities"; Tasks: associations; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "MoDocs"; Tasks: associations; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{cm:WorkspaceDescription}"; Tasks: associations
Root: HKCU; Subkey: "Software\Classes\iegy.MoDocs.Document"; ValueType: string; ValueData: "{cm:DocumentType}"; Tasks: associations; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\iegy.MoDocs.Document\DefaultIcon"; ValueType: string; ValueData: """{app}\MoDocs.exe"",0"; Tasks: associations
Root: HKCU; Subkey: "Software\Classes\iegy.MoDocs.Document\shell\open\command"; ValueType: string; ValueData: """{app}\MoDocs.exe"" ""%1"""; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".docx"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".xlsx"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pptx"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".txt"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pdf"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".png"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".jpg"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".jpeg"; ValueData: "iegy.MoDocs.Document"; Tasks: associations
Root: HKCU; Subkey: "Software\iegy\MoDocs\Capabilities\FileAssociations"; ValueType: string; ValueName: ".tmo"; ValueData: "iegy.MoDocs.Document"; Tasks: associations

[Code]
procedure OpenPublisher(Sender: TObject);
var
  ResultCode: Integer;
begin
  ShellExec('open', 'https://iegy.net', '', '', SW_SHOWNORMAL, ewNoWait, ResultCode);
end;

procedure InitializeWizard;
var
  PublisherButton: TNewButton;
begin
  PublisherButton := TNewButton.Create(WizardForm);
  PublisherButton.Parent := WizardForm;
  PublisherButton.Caption := 'Mohammed Hussein | iegy.net';
  { The Arabic wizard already mirrors child coordinates and anchors. }
  PublisherButton.SetBounds(ScaleX(8), WizardForm.NextButton.Top, ScaleX(170), WizardForm.NextButton.Height);
  PublisherButton.Anchors := [akLeft, akBottom];
  PublisherButton.OnClick := @OpenPublisher;
end;
