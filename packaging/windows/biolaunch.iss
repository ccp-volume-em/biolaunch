; Inno Setup script: a per-user Windows installer that needs NO administrator rights.
;   iscc /DVersion=1.2.3 packaging\windows\biolaunch.iss
; Input: dist\biolaunch\ (from PyInstaller). Output: dist\biolaunch-<version>-windows-setup.exe

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6D3A1C77-2B1E-4C9B-9E57-B10A0C0E7A11}
AppName=biolaunch
AppVersion={#Version}
AppPublisher=biolaunch contributors
AppPublisherURL=https://github.com/ccp-volume-em/biolaunch
DefaultDirName={localappdata}\Programs\biolaunch
DefaultGroupName=biolaunch
DisableProgramGroupPage=yes
; Install for the current user only: works on managed laptops without admin rights.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=biolaunch-{#Version}-windows-setup
SetupIconFile=..\..\build\icons\biolaunch.ico
UninstallDisplayIcon={app}\biolaunch-gui.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesEnvironment=yes

[Files]
Source: "..\..\dist\biolaunch\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\biolaunch"; Filename: "{app}\biolaunch-gui.exe"
Name: "{userdesktop}\biolaunch"; Filename: "{app}\biolaunch-gui.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "addtopath"; Description: "Let me use the 'biolaunch' command in a terminal"; Flags: unchecked

[Registry]
; Adds the install folder to the *user's* PATH (no admin needed), only if ticked.
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; \
  ValueData: "{olddata};{app}"; Tasks: addtopath; Check: NeedsAddPath(ExpandConstant('{app}'))

[Run]
Filename: "{app}\biolaunch-gui.exe"; Description: "Open biolaunch now"; Flags: nowait postinstall skipifsilent

[Code]
// Container engine page: shown only when neither Podman nor Docker is found.
// biolaunch also checks on first start, so skipping here is always safe.
var
  EnginePage: TInputOptionWizardPage;

const
  PodmanDesktopUrl = 'https://podman-desktop.io/downloads';

function EngineInstalled: Boolean;
var
  Pf: string;
begin
  // ProgramW6432 is the 64-bit Program Files even when setup runs as 32-bit.
  Pf := GetEnv('ProgramW6432');
  if Pf = '' then
    Pf := GetEnv('ProgramFiles');
  Result :=
    // Podman Desktop installs per user; its set-up adds podman.exe later.
    FileExists(ExpandConstant('{localappdata}\Programs\Podman Desktop\Podman Desktop.exe')) or
    FileExists(Pf + '\RedHat\Podman\podman.exe') or
    FileExists(Pf + '\Docker\Docker\resources\bin\docker.exe') or
    (FileSearch('podman.exe', GetEnv('PATH')) <> '') or
    (FileSearch('docker.exe', GetEnv('PATH')) <> '');
end;

function WingetPath: string;
begin
  // winget is an "app execution alias" in the user's WindowsApps folder.
  Result := ExpandConstant('{localappdata}\Microsoft\WindowsApps\winget.exe');
  if not FileExists(Result) then
    Result := FileSearch('winget.exe', GetEnv('PATH'));
end;

procedure InitializeWizard;
begin
  EnginePage := CreateInputOptionPage(wpSelectTasks,
    'Container engine',
    'biolaunch needs a container engine to run tools. None was found on this computer.',
    'We recommend Podman Desktop: it''s free. It needs Windows Subsystem for Linux ' +
    '(WSL 2), which needs administrator rights once; if you don''t have them, ' +
    'biolaunch''s Setup check writes a request you can send to IT.' + #13#10#13#10 +
    'Already have Docker Desktop and a licence for it? Choose the last option.',
    True, False);
  if WingetPath <> '' then
    EnginePage.Add('Install Podman Desktop now (a window shows the progress)')
  else
    EnginePage.Add('Open the Podman Desktop download page when setup finishes');
  EnginePage.Add('Not now: I''ll install one later, or ask IT');
  EnginePage.SelectedValueIndex := 0;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = EnginePage.ID) and EngineInstalled;
end;

procedure InstallEngine;
var
  Winget: string;
  Code: Integer;
begin
  Winget := WingetPath;
  if Winget <> '' then begin
    WizardForm.StatusLabel.Caption := 'Installing Podman Desktop...';
    if Exec(Winget, 'install --id RedHat.Podman-Desktop --exact', '', SW_SHOW,
            ewWaitUntilTerminated, Code) and (Code = 0) then
      exit;
    SuppressibleMsgBox('Podman Desktop wasn''t installed (winget exit code ' +
      IntToStr(Code) + '). The download page opens instead.', mbInformation, MB_OK, IDOK);
  end;
  ShellExec('open', PodmanDesktopUrl, '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and not WizardSilent and not ShouldSkipPage(EnginePage.ID)
     and (EnginePage.SelectedValueIndex = 0) then
    InstallEngine;
end;

function NeedsAddPath(Dir: string): Boolean;
var Paths: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Paths) then begin
    Result := True; exit;
  end;
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Paths) + ';') = 0;
end;
