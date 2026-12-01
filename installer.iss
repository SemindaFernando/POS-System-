#define AppName "MotoParts POS"
#define AppVersion "1.0.0"

[Setup]
AppId={{ED4BB89D-4150-4DA8-968F-102538C03CBD}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\MotoParts POS
DefaultGroupName={#AppName}
OutputDir=dist
OutputBaseFilename=MotoPartsPOS-Setup
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\MotoPartsPOS.exe
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\MotoPartsPOS.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\MotoParts POS"; Filename: "{app}\MotoPartsPOS.exe"
Name: "{autodesktop}\MotoParts POS"; Filename: "{app}\MotoPartsPOS.exe"

[Run]
Filename: "{app}\MotoPartsPOS.exe"; Description: "Launch MotoParts POS"; Flags: postinstall nowait
