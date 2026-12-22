; Installatore Windows di Tag Brani (Inno Setup 6)
; Uso: ISCC /DVersione=1.0.0 installa\TagBrani.iss   (dopo PyInstaller, con dist\TagBrani pronta)
#ifndef Versione
  #error Manca la versione: usa /DVersione=x.y.z
#endif

[Setup]
; AppId non va mai cambiato: serve a riconoscere e aggiornare le versioni gia' installate
AppId={{7C0B5E0E-6B0D-4C53-9E55-2B1F0C9A7D41}
AppName=Tag Brani
AppVersion={#Versione}
AppVerName=Tag Brani {#Versione}
AppPublisher=Tag Brani
AppPublisherURL=https://github.com/paolopapinutto-rgb/tag-brani
VersionInfoVersion={#Versione}
; installazione per il solo utente: non chiede la password di amministratore
PrivilegesRequired=lowest
DefaultDirName={autopf}\Tag Brani
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..
OutputDir=.
OutputBaseFilename=TagBrani-Windows-Setup
SetupIconFile=icona.ico
UninstallDisplayIcon={app}\TagBrani.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; negli aggiornamenti toglie i componenti della versione precedente
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\TagBrani\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Tag Brani"; Filename: "{app}\TagBrani.exe"
Name: "{autodesktop}\Tag Brani"; Filename: "{app}\TagBrani.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\TagBrani.exe"; Description: "{cm:LaunchProgram,Tag Brani}"; Flags: nowait postinstall skipifsilent
; aggiornamento dal pulsante nel programma: riapre la versione nuova
Filename: "{app}\TagBrani.exe"; Flags: nowait; Check: Aggiornamento

[Code]
function Aggiornamento: Boolean;
begin
  Result := ExpandConstant('{param:AGGIORNA|0}') = '1';
end;

function InitializeSetup: Boolean;
begin
  if Aggiornamento then
    Sleep(3000);   // lascia chiudere la versione vecchia
  Result := True;
end;
