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
function NeedsAddPath(Dir: string): Boolean;
var Paths: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Paths) then begin
    Result := True; exit;
  end;
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Paths) + ';') = 0;
end;
