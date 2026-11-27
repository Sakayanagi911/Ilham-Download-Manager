; ═══════════════════════════════════════════════════════════
;  Ilham Download Manager — Inno Setup Installer Script
;  Compile with Inno Setup 6+ :  iscc installer.iss
; ═══════════════════════════════════════════════════════════

#define MyAppName "Ilham Download Manager"
#define MyAppVersion "1.0.0"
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
Compression=lzma2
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
Name: "desktopicon"; Description: "Buat shortcut di Desktop"; GroupDescription: "Ikon tambahan:"
Name: "startuprun"; Description: "Jalankan otomatis di background saat Windows menyala"; GroupDescription: "Opsi tambahan:"; Flags: unchecked

[Files]
Source: "dist\IlhamDownloadManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Panduan & Cara Pakai"; Filename: "{app}\README.txt"
Name: "{group}\Folder Browser Extension"; Filename: "{app}\browser-extension"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "IlhamDownloadManager"; ValueData: """{app}\{#MyAppExeName}"" --minimized"; Flags: uninsdeletevalue; Tasks: startuprun

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Jalankan {#MyAppName} sekarang"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\IlhamDownloadManager"

[Messages]
FinishedLabel=Instalasi {#MyAppName} selesai!%n%nCatatan Browser Extension:%nUntuk menghubungkan ke Chrome / Brave / Edge:%n1. Buka halaman Extensions (chrome://extensions)%n2. Aktifkan "Developer mode" (pojok kanan atas)%n3. Klik "Load unpacked" lalu pilih folder:%n%n  {app}\browser-extension%n%nAplikasi sudah memiliki server lokal terintegrasi (Port 5000) dan FFmpeg bawaan — tidak perlu menjalankan Python atau terminal lagi!

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    ForceDirectories(ExpandConstant('{app}\bin'));
  end;
end;
