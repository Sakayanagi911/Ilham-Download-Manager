; ═══════════════════════════════════════════════════════════
;  Ilham Download Manager v1.0.5 — Inno Setup Installer Script
;  Rust + Tauri 2 Thin Installer Edition
;  Compile with Inno Setup 6+ :  iscc installer.iss
; ═══════════════════════════════════════════════════════════

#define MyAppName "Ilham Download Manager"
#define MyAppVersion "1.0.5"
#define MyAppPublisher "Ilham"
#define MyAppExeName "IlhamDownloadManager.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-4789-ABCD-EF0123456789}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
DefaultGroupName={#MyAppName}
OutputDir=installer_output
OutputBaseFilename=IlhamDownloadManager_Setup_{#MyAppVersion}
SetupIconFile=app_icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
AppMutex=IlhamDownloadManager_SingleInstance
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Additional icons:"
Name: "startuprun"; Description: "Run minimized at Windows startup"; GroupDescription: "Startup options:"; Flags: unchecked

; Clean up legacy PyInstaller v1.0.x folders on upgrade while preserving user settings & history
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\bin"

[Files]
Source: "dist\IlhamDownloadManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Quick Start Guide"; Filename: "{app}\README.txt"
Name: "{group}\Browser Extension Folder"; Filename: "{app}\browser-extension"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "IlhamDownloadManager"; ValueData: """{app}\{#MyAppExeName}"" --minimized"; Flags: uninsdeletevalue; Tasks: startuprun

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName} now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\IlhamDownloadManager"

[Messages]
FinishedLabel=Installation of {#MyAppName} v{#MyAppVersion} (Rust Native Edition) is complete!%n%nOn first launch, yt-dlp and FFmpeg are downloaded automatically into your user data folder — direct HTTP & image downloads work immediately.%n%nBrowser Extension Setup (Chrome / Brave / Edge):%n1. Open Extensions page (chrome://extensions)%n2. Enable "Developer mode" (top-right toggle)%n3. Click "Load unpacked" and select:%n%n  {app}\browser-extension
