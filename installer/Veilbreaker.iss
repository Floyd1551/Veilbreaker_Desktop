#ifndef AppVersion
  #error Pass the release version: ISCC /DAppVersion=<version> (build-installer.ps1 does this)
#endif
[Setup]
AppId={{E143EBCB-CF84-4D13-A183-1C91B9D3B76D}
AppName=Veilbreaker
AppVersion={#AppVersion}
AppPublisher=Jesse C. Floyd
AppCopyright=Copyright (C) 2026 Jesse C. Floyd. All rights reserved.
AppContact=Floyd1551@gmail.com
; Personal-use release: no licence page. installer\LICENSE-AGREEMENT.txt is kept for the
; release to other users, after attorney review (owner decision, 2026-12-25).
DefaultDirName={localappdata}\Programs\Veilbreaker
DefaultGroupName=Veilbreaker
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Veilbreaker-{#AppVersion}-Setup-x64
SetupIconFile=..\src\veilbreaker\assets\app.ico
UninstallDisplayIcon={app}\VeilbreakerDesktop.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
[InstallDelete]
; Bundled data is replaced whole. Copying over an older install would otherwise
; keep its data snapshots beside the new ones. Files the operator saved
; elsewhere in the program folder are not touched. A build without its own
; offline data (such as a CI build) leaves the installed data in place.
#if FileExists(AddBackslash(SourcePath) + "..\dist\Veilbreaker\offline-data\manifest.json")
Type: filesandordirs; Name: "{app}\offline-data"
#endif

[Files]
Source: "..\dist\Veilbreaker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Veilbreaker"; Filename: "{app}\VeilbreakerDesktop.exe"; WorkingDir: "{app}"; AppUserModelID: "OutpostRelay.Veilbreaker"
Name: "{autodesktop}\Veilbreaker"; Filename: "{app}\VeilbreakerDesktop.exe"; WorkingDir: "{app}"; Tasks: desktopicon; AppUserModelID: "OutpostRelay.Veilbreaker"
[Run]
Filename: "{app}\VeilbreakerDesktop.exe"; Description: "Launch Veilbreaker"; Flags: nowait postinstall skipifsilent
