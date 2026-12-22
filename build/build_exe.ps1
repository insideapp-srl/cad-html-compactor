<#
.SYNOPSIS
  Builds the portable Windows executable (dist/CadHtmlCompactor.exe) with PyInstaller.

.DESCRIPTION
  Requires Python with the packages in requirements-build.txt. The version is written
  into the executable's file properties, which Windows shows in Explorer and SmartScreen.

.PARAMETER Version
  Version in MAJOR.MINOR.PATCH form. Default: __version__ from compact_html.py.
.PARAMETER OneDir
  Build a folder (dist/CadHtmlCompactor/) instead of a single file. Useful for local tests on machines
  whose Defender ASR rules block new unsigned single-file executables.

.EXAMPLE
  python -m pip install -r requirements-build.txt
  ./build/build_exe.ps1 -Version 0.1.0
#>
[CmdletBinding()]
param(
    [string] $Version,
    [switch] $OneDir
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    if (-not $Version) {
        $match = Select-String -Path compact_html.py -Pattern '^__version__ = "(.+)"$'
        if (-not $match) { throw '__version__ not found in compact_html.py.' }
        $Version = $match.Matches[0].Groups[1].Value
    }
    if ($Version -notmatch '^(\d+)\.(\d+)\.(\d+)$') { throw "Invalid version '$Version'." }
    $parts = "$($Matches[1]), $($Matches[2]), $($Matches[3]), 0"

    $work = Join-Path $root 'build\out'
    New-Item -ItemType Directory -Force $work | Out-Null
    $versionFile = Join-Path $work 'version_info.txt'
    @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($parts), prodvers=($parts), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'InsideApp S.r.l.'),
      StringStruct('FileDescription', 'CAD HTML Compactor'),
      StringStruct('FileVersion', '$Version'),
      StringStruct('InternalName', 'CadHtmlCompactor'),
      StringStruct('LegalCopyright', 'Copyright (c) InsideApp S.r.l. MIT License.'),
      StringStruct('OriginalFilename', 'CadHtmlCompactor.exe'),
      StringStruct('ProductName', 'CAD HTML Compactor'),
      StringStruct('ProductVersion', '$Version')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@ | Set-Content $versionFile -Encoding ascii # no BOM: PyInstaller evaluates this file as Python

    # PyInstaller logs to stderr: with 'Stop', Windows PowerShell would turn its log lines into errors.
    # Failure is detected from the exit code below.
    $ErrorActionPreference = 'Continue'
    python -m PyInstaller compact_html_gui.py `
        --name CadHtmlCompactor `
        $(if ($OneDir) { '--onedir' } else { '--onefile' }) --windowed --noupx --clean --noconfirm `
        --collect-all tkinterdnd2 `
        --icon (Join-Path $root 'assets\icon.ico') `
        --add-data "$(Join-Path $root 'assets\icon.ico');assets" `
        --add-data "$(Join-Path $root 'vendor\xzwasm.min.js');vendor" `
        --version-file $versionFile `
        --workpath $work --specpath $work --distpath (Join-Path $root 'dist')
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)." }

    $exe = if ($OneDir) { 'dist\CadHtmlCompactor\CadHtmlCompactor.exe' } else { 'dist\CadHtmlCompactor.exe' }
    Write-Host "Built: $(Join-Path $root $exe) ($Version)"
}
finally {
    Pop-Location
}
