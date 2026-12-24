; Builds dist\FoldorgSetup.exe from the PyInstaller output in dist\Foldorg.
[Setup]
AppId={{7E0C2B5A-9D1F-4C3E-A6B8-2F4D9E1C7A53}
AppName=Foldorg
AppVersion=0.2.0
; Installs for the current user only, so no administrator password is needed.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Foldorg
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=FoldorgSetup
SetupIconFile=..\resources\foldorg.ico
UninstallDisplayIcon={app}\Foldorg.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[InstallDelete]
; Remove the previous version's libraries when upgrading.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Foldorg\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Foldorg"; Filename: "{app}\Foldorg.exe"
Name: "{autodesktop}\Foldorg"; Filename: "{app}\Foldorg.exe"

[Run]
Filename: "{app}\Foldorg.exe"; Description: "Open Foldorg"; Flags: nowait postinstall skipifsilent
