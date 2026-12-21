; Inno Setup script for Ghosted (Windows installer).
; Build: iscc /DAppVersion=1.0.0 packaging\windows\ghosted.iss   (after PyInstaller and fetching the driver)

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Ghosted"
#define AppPublisher "jaayala03dev"
#define AppURL "https://github.com/jaayala03/ghosted-camera-app"
#define CamName "Ghosted Camera"
#define Root "..\.."

[Setup]
AppId={{6A3E2F4B-9C1D-4E57-8B2A-0F7C5D1E9A63}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://jonathanayala.com.co
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile={#Root}\LICENSE
OutputDir={#Root}\dist
OutputBaseFilename=Ghosted-{#AppVersion}-Windows-Setup
SetupIconFile={#Root}\assets\logo.ico
UninstallDisplayIcon={app}\Ghosted.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} installer

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
english.RegisterCam=Installing the "{#CamName}" virtual camera...
spanish.RegisterCam=Instalando la cámara virtual "{#CamName}"...
english.Launch=Launch {#AppName}
spanish.Launch=Abrir {#AppName}

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Root}\dist\Ghosted\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Root}\packaging\vendor\unitycapture\UnityCaptureFilter64.dll"; DestDir: "{app}\driver"; Flags: onlyifdoesntexist uninsrestartdelete
Source: "{#Root}\packaging\vendor\unitycapture\UnityCaptureFilter32.dll"; DestDir: "{app}\driver"; Flags: onlyifdoesntexist uninsrestartdelete
Source: "{#Root}\packaging\windows\UnityCapture-LICENSE.txt"; DestDir: "{app}\driver"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\Ghosted.exe"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Ghosted.exe"; Tasks: desktopicon

[Registry]
; "Start with the system" is written by the app itself: only clean it up when uninstalling.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Ghosted"; Flags: uninsdeletevalue

[Run]
; The Unity Capture filter (MIT) reads the device name from the regsvr32 command line.
Filename: "{sys}\regsvr32.exe"; Parameters: "/s ""{app}\driver\UnityCaptureFilter64.dll"" ""/i:UnityCaptureName={#CamName}"""; StatusMsg: "{cm:RegisterCam}"; Flags: runhidden waituntilterminated
Filename: "{syswow64}\regsvr32.exe"; Parameters: "/s ""{app}\driver\UnityCaptureFilter32.dll"" ""/i:UnityCaptureName={#CamName}"""; StatusMsg: "{cm:RegisterCam}"; Flags: runhidden waituntilterminated
Filename: "{app}\Ghosted.exe"; Description: "{cm:Launch}"; Flags: nowait postinstall skipifsilent
; In-app updates run the installer with /SILENT /RELAUNCH=1: reopen Ghosted as the normal user when done.
Filename: "{app}\Ghosted.exe"; Flags: nowait runasoriginaluser; Check: WantRelaunch

[UninstallRun]
Filename: "{sys}\regsvr32.exe"; Parameters: "/u /s ""{app}\driver\UnityCaptureFilter64.dll"""; Flags: runhidden waituntilterminated; RunOnceId: "UnregCam64"
Filename: "{syswow64}\regsvr32.exe"; Parameters: "/u /s ""{app}\driver\UnityCaptureFilter32.dll"""; Flags: runhidden waituntilterminated; RunOnceId: "UnregCam32"

[Code]
function WantRelaunch: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:RELAUNCH|0}') = '1');
end;
