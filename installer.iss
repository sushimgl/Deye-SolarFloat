[Setup]
AppName=Deye SolarFloat
AppVersion=1.0.0
DefaultDirName={autopf}\DeyeSolarFloat
DefaultGroupName=Deye SolarFloat
OutputBaseFilename=DeyeSolarFloat-Setup
PrivilegesRequired=lowest

[Files]
Source: "dist\DeyeSolarFloat.exe"; DestDir: "{app}"

[Icons]
Name: "{group}\Deye SolarFloat"; Filename: "{app}\DeyeSolarFloat.exe"

[Run]
Filename: "{app}\DeyeSolarFloat.exe"; Description: "Launch Deye SolarFloat"; Flags: postinstall nowait