; PyPOS installer (Inno Setup 6). Compiled by scripts\build.ps1 -> dist\PyPOS-Setup-<version>.exe
; What the installer does for the shop owner, with no technical steps:
;   * copies PyPOS to C:\Program Files\PyPOS
;   * installs + starts the "PyPOS" Windows service (auto start, auto restart on failure)
;   * creates Start-menu / desktop shortcuts, optionally opens the firewall for other tills
;   * upgrades in place (data in C:\ProgramData\PyPOS is never touched)
;   * uninstaller stops/removes the service but keeps the data

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "PyPOS"
#define ServiceName "PyPOS"
#define Port "8765"

[Setup]
AppId={{8F3C2A51-6B7E-4D2A-9C1F-2E5B7A9D4C10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=PyPOS
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=PyPOS-Setup-{#AppVersion}
SetupIconFile=..\assets\pypos.ico
UninstallDisplayIcon={app}\PyPOS.exe
UninstallDisplayName={#AppName} Point of Sale
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "lan"; Description: "Let other computers/tills on this network use this PC as the POS server"; GroupDescription: "Network:"; Flags: unchecked

[Dirs]
Name: "{commonappdata}\PyPOS"; Flags: uninsneveruninstall; AfterInstall: WriteConfig

[Files]
Source: "..\dist\PyPOS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PyPOS"; Filename: "{app}\PyPOS.exe"
Name: "{autoprograms}\PyPOS data & backups folder"; Filename: "{commonappdata}\PyPOS"
Name: "{autodesktop}\PyPOS"; Filename: "{app}\PyPOS.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\PyPOS-Service.exe"; Parameters: "--startup auto install"; Flags: runhidden waituntilterminated; StatusMsg: "Installing the PyPOS background service..."
Filename: "{sys}\sc.exe"; Parameters: "failure {#ServiceName} reset= 86400 actions= restart/5000/restart/5000/restart/30000"; Flags: runhidden waituntilterminated
Filename: "{sys}\sc.exe"; Parameters: "description {#ServiceName} ""PyPOS point-of-sale server (sales, returns, purchases, inventory)."""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""PyPOS Server"" dir=in action=allow protocol=TCP localport={#Port}"; Flags: runhidden waituntilterminated; Tasks: lan
Filename: "{sys}\net.exe"; Parameters: "start {#ServiceName}"; Flags: runhidden waituntilterminated; StatusMsg: "Starting PyPOS..."
Filename: "{app}\PyPOS.exe"; Description: "Open PyPOS now"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\net.exe"; Parameters: "stop {#ServiceName}"; Flags: runhidden waituntilterminated; RunOnceId: "StopService"
Filename: "{app}\PyPOS-Service.exe"; Parameters: "remove"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveService"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PyPOS Server"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveFirewall"

[Messages]
FinishedLabel=PyPOS is installed and running in the background (it starts automatically with Windows).%n%nFirst sign-in: user admin, password admin123 – you will then be asked to name your shop and choose a new password.

[Code]
function RunHidden(const Exe, Params: String): Integer;
var Code: Integer;
begin
  Exec(Exe, Params, '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := Code;
end;

{ Before copying files: stop and remove an existing service so an upgrade can replace the program files. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  RunHidden(ExpandConstant('{sys}\net.exe'), 'stop {#ServiceName}');
  RunHidden(ExpandConstant('{sys}\sc.exe'), 'delete {#ServiceName}');
  Sleep(1500);
  Result := '';
end;

{ Technical settings for the service (shop details are set inside the app). }
procedure WriteConfig();
var
  Lines, NewLines: TArrayOfString;
  I, N: Integer;
  Path, HostLine: String;
begin
  Path := ExpandConstant('{commonappdata}\PyPOS\config.env');
  if WizardIsTaskSelected('lan') then HostLine := 'POS_HOST=0.0.0.0' else HostLine := 'POS_HOST=127.0.0.1';
  N := 0;
  if LoadStringsFromFile(Path, Lines) then
    for I := 0 to GetArrayLength(Lines) - 1 do
      if Pos('POS_HOST=', Lines[I]) <> 1 then
      begin
        SetArrayLength(NewLines, N + 1);
        NewLines[N] := Lines[I];
        N := N + 1;
      end;
  SetArrayLength(NewLines, N + 1);
  NewLines[N] := HostLine;
  SaveStringsToFile(Path, NewLines, False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssDone) and WizardIsTaskSelected('lan') and not WizardSilent then
    MsgBox('Other tills can now connect to this PC.' + #13#10 + #13#10 +
           'On another computer, open a web browser at:' + #13#10 +
           '    http://' + GetComputerNameString + ':{#Port}' + #13#10 + #13#10 +
           '(or install PyPOS there and start it with --url http://' + GetComputerNameString + ':{#Port})',
           mbInformation, MB_OK);
end;
