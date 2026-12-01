; Inno Setup script for the Hangman Windows installer.
; Build with build.ps1, or: ISCC /DAppVersion=1.0.0 packaging\windows\hangman.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define AppName "Hangman"
#define AppExe "hangman.exe"

[Setup]
AppId={{6B0D4C55-2E1F-4C35-9A4B-7F5E1C2B8D31}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Eduardo Schröder
AppPublisherURL=https://github.com/eduardosch/hangman-game
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Lets the user choose "all users" (admin, Program Files) or "only me" (no admin needed)
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\..\LICENSE.md
OutputDir=..\..\dist
OutputBaseFilename=Hangman-{#AppVersion}-Windows-Setup
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\hangman\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
// High scores live in %APPDATA%\Hangman. Ask before deleting them (default: keep).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\{#AppName}');
    if DirExists(DataDir) then
      if SuppressibleMsgBox('Do you also want to delete your Hangman high scores?',
           mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
