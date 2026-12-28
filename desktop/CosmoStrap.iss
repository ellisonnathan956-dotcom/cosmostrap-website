#define MyAppName "CosmoStrap"
#define MyAppVersion "2.2.7"
#define MyAppPublisher "CosmoStrap Community"
#define MyAppExeName "CosmoStrap.exe"

[Setup]
AppId={{B2D3A4E5-8B22-4F39-9D12-3D4C5B6A7E80}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\CosmoStrap
DefaultGroupName=CosmoStrap
OutputDir=installer
OutputBaseFilename=CosmoStrap-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=yes
CloseApplicationsFilter=CosmoStrap.exe
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "dist\CosmoStrap.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\CosmoStrap"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\CosmoStrap"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch CosmoStrap"; Flags: postinstall nowait skipifsilent
