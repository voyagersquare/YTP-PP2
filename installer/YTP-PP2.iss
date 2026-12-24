; Inno Setup 6 skripta za YTP-PP2 Windows 11 instaler

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

#define MyAppName "YTP-PP2"
#define MyAppDisplayName "YTP-PP2 — YouTube Downloader"
#define MyAppPublisher "voyagersquare"
#define MyAppURL "https://github.com/voyagersquare/YTP-PP2"
#define MyAppExeName "YTP-PP2.exe"

[Setup]
; Jedinstveni identifikator aplikacije (ne mijenjati izmedu verzija radi uredne nadogradnje)
AppId={{8F6E3B2A-9C41-4D7E-A8F5-2B1C9E4D7A31}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Instalacija po korisniku (bez UAC upita), uz opciju izbora za sve korisnike
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DisableProgramGroupPage=yes

; Izlazna datoteka i ikona
OutputDir=..\dist\installer
OutputBaseFilename=YTP-PP2-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppDisplayName}

; Kompresija i kompatibilnost s Windows 10/11 (64-bit)
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

; Moderni Windows 11 izgled instalera
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "croatian"; MessagesFile: "Croatian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\release_pkg\YTP-PP2.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\release_pkg\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\release_pkg\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\release_pkg\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme skipifsourcedoesntexist

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
