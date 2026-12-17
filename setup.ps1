<#
.SYNOPSIS
    Set up a fresh clone of the Darko MP3 Board project on this computer.

.DESCRIPTION
    Run once after cloning, from the project folder:

        powershell -ExecutionPolicy Bypass -File .\setup.ps1

    1. Checks the clone's location (long or non-ASCII paths break the ESP32 toolchain).
    2. Checks every requirement and offers to install what's missing (winget for programs, pip for Python packages).
       Required: Git, Python 3.10+, PlatformIO, Black, Markdown, a host GCC (WinLibs) and clang-format.
       Optional: CadQuery (enclosure models), PyMuPDF (mock-up PDFs), VS Code + the PlatformIO extension, KiCad 10 (only for the frozen rev A
       scripts) and Altium Designer 25 (the PCB; licensed, installed by hand).
    3. Configures the clone: the pre-commit hook, long paths, and the host GCC on PATH.
    4. Downloads the PlatformIO toolchains and libraries for every environment in firmware\platformio.ini.
    5. Writes the HTML copies of the docs (git-ignored), then runs the full test run: format check, enclosure fit,
       unit tests and both ESP32 firmware builds (firmware\bin\firmware.bin), in standard and house style.

    Every path in the project is relative to the clone, so nothing is rewritten. The Altium files keep a few paths
    of the machine they were last saved on (sheet templates, DRC report); step 3 lists them, and Altium replaces
    them the next time each document is saved.

.PARAMETER Yes
    Install everything that's missing without asking (winget still shows its own license prompts).
.PARAMETER CheckOnly
    Only report what's installed and what's missing; change nothing and run nothing.
.PARAMETER Quick
    Run the unit tests only, without the ESP32 builds.
.PARAMETER SkipTests
    Set everything up but don't run the tests or builds.
#>
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$CheckOnly,
    [switch]$Quick,
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
Set-Location $Root

# clang-format major version the committed C/C++ is formatted with. Another major version may format some lines
# differently, which fails the format check.
$ClangFormatMajor = 23
$WinLibsId = 'BrechtSanders.WinLibs.POSIX.UCRT'

$script:Problems = New-Object System.Collections.Generic.List[string]
$script:Notes = New-Object System.Collections.Generic.List[string]

function Write-Step([string]$Text) { Write-Host ''; Write-Host "== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "   [ok]      $Text" -ForegroundColor Green }
function Write-Missing([string]$Text) { Write-Host "   [missing] $Text" -ForegroundColor Yellow }
function Write-Info([string]$Text) { Write-Host "   $Text" }

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = ($machine, $user | Where-Object { $_ }) -join ';'
}

function Confirm-Action([string]$Question) {
    if ($Yes) { return $true }
    $answer = Read-Host "   $Question [Y/n]"
    return ($answer -eq '' -or $answer -match '^[Yy]')
}

function Install-WithWinget([string]$Id, [string]$Name) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        $script:Problems.Add("$Name is missing and winget isn't available: install it by hand (winget id $Id).")
        return $false
    }
    if (-not (Confirm-Action "Install $Name with winget ($Id)?")) {
        $script:Problems.Add("$Name not installed (skipped).")
        return $false
    }
    & winget install --id $Id --exact
    Update-SessionPath
    if ($LASTEXITCODE -ne 0) {
        $script:Problems.Add("winget couldn't install $Name ($Id), exit code $LASTEXITCODE.")
        return $false
    }
    return $true
}

# ---- Finding the tools ------------------------------------------------------------------------------------------

function Find-Python {
    # The Microsoft Store alias "python.exe" exists even without Python, so ask each candidate for its version.
    foreach ($cmd in @('python', 'py')) {
        if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { continue }
        $prefix = @()
        if ($cmd -eq 'py') { $prefix = @('-3') }
        try {
            # Single quotes only inside the code: Windows PowerShell 5.1 drops double quotes passed to programs.
            $out = & $cmd @prefix -c "import sys; print(sys.executable); print('%d.%d' % sys.version_info[:2])" 2>$null
            $exe = $out | Select-Object -First 1
            $ver = $out | Select-Object -Skip 1 -First 1
        } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $exe -and $ver) {
            return [pscustomobject]@{ Exe = "$exe".Trim(); Version = [version]"$ver".Trim() }
        }
    }
    return $null
}

function Find-WinLibsBin {
    $pattern = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\$WinLibsId*\mingw64\bin"
    $found = Get-Item $pattern -ErrorAction SilentlyContinue | Sort-Object FullName | Select-Object -Last 1
    if ($found) { return $found.FullName }
    return $null
}

function Find-ClangFormat {
    # Same search order as software/tools/format_code.py
    $candidates = @()
    if ($env:CLANG_FORMAT) { $candidates += $env:CLANG_FORMAT }
    $onPath = Get-Command clang-format -ErrorAction SilentlyContinue
    if ($onPath) { $candidates += $onPath.Source }
    $candidates += Get-Item (Join-Path $HOME '.vscode\extensions\ms-vscode.cpptools-*\LLVM\bin\clang-format.exe') `
        -ErrorAction SilentlyContinue | Sort-Object FullName | ForEach-Object { $_.FullName }
    $candidates += Join-Path $env:ProgramFiles 'LLVM\bin\clang-format.exe'
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { return $c }
    }
    return $null
}

function Get-PipPackageVersion([string]$Python, [string]$Package) {
    $code = "import importlib.metadata as m; v = {(d.metadata['Name'] or '').lower(): d.version for d in m.distributions()}; print(v.get('$Package', ''))"
    $out = & $Python -c $code 2>$null
    if ($out) { return "$out".Trim() }
    return $null
}

# ---- 1. Location ------------------------------------------------------------------------------------------------

Write-Step "Project folder: $Root"
if ($Root -match '[^\x20-\x7E]') {
    $script:Problems.Add('The project path has non-ASCII characters; the ESP32 toolchain may fail. Clone it to a plain path such as C:\src\Darko_MP3_Board.')
} elseif ($Root.Length -gt 80) {
    $script:Notes.Add("The project path is $($Root.Length) characters long; the ESP32 build can hit Windows' 260-character limit. A shorter path is safer.")
} else {
    Write-Ok 'Path is short and plain ASCII'
}
if (-not (Test-Path (Join-Path $Root 'firmware\platformio.ini'))) {
    throw 'firmware\platformio.ini not found: run setup.ps1 from the project folder it came with.'
}

# ---- 2. Requirements --------------------------------------------------------------------------------------------

Write-Step 'Requirements'

# Git
if (Get-Command git -ErrorAction SilentlyContinue) {
    Write-Ok ((& git --version) -join ' ')
} else {
    Write-Missing 'Git'
    if (-not $CheckOnly) { [void](Install-WithWinget 'Git.Git' 'Git') }
}

# Python
$py = Find-Python
if ($py -and $py.Version -ge [version]'3.10') {
    Write-Ok "Python $($py.Version) ($($py.Exe))"
} else {
    if ($py) { Write-Missing "Python 3.10 or newer (found $($py.Version))" } else { Write-Missing 'Python 3.10 or newer' }
    if (-not $CheckOnly -and (Install-WithWinget 'Python.Python.3.13' 'Python 3.13')) { $py = Find-Python }
}

# Python packages
$required = [ordered]@{
    'platformio' = 'PlatformIO: builds the firmware and runs the unit tests'
    'black'      = 'Black: formats software/tools/*.py'
    'markdown'   = 'Markdown: HTML copies of the docs'
}
$optional = [ordered]@{
    'cadquery' = 'CadQuery: enclosure STEP/STL models and the interference check (large download)'
    'pymupdf'  = 'PyMuPDF: the printable mock-up PDFs (make_mockup_prints.py, with Chrome or Edge)'
}
if ($py) {
    foreach ($pair in @(@($required, $true), @($optional, $false))) {
        $packages = $pair[0]; $isRequired = $pair[1]
        foreach ($name in $packages.Keys) {
            $ver = Get-PipPackageVersion $py.Exe $name
            if ($ver) { Write-Ok "$name $ver"; continue }
            $what = $packages[$name]
            if ($isRequired) { Write-Missing $what } else { Write-Missing "$what (optional)" }
            if ($CheckOnly) {
                if ($isRequired) { $script:Problems.Add("Python package $name is missing.") }
                continue
            }
            if (Confirm-Action "pip install $name?") {
                & $py.Exe -m pip install $name
                if ($LASTEXITCODE -ne 0) { $script:Problems.Add("pip couldn't install $name.") }
            } elseif ($isRequired) {
                $script:Problems.Add("Python package $name not installed (skipped).")
            }
        }
    }
} else {
    $script:Problems.Add('Python is missing, so the Python packages and the tests were skipped.')
}

# Host GCC for the unit tests
$gcc = Get-Command gcc -ErrorAction SilentlyContinue
$winlibs = Find-WinLibsBin
if ($gcc) {
    Write-Ok "gcc ($($gcc.Source))"
} elseif ($winlibs) {
    Write-Ok "gcc (WinLibs, not on PATH yet: $winlibs)"
} else {
    Write-Missing 'Host GCC for the unit tests (WinLibs MinGW-w64)'
    if (-not $CheckOnly -and (Install-WithWinget $WinLibsId 'WinLibs GCC')) { $winlibs = Find-WinLibsBin }
}

# clang-format
$clang = Find-ClangFormat
if (-not $clang) {
    Write-Missing "clang-format $ClangFormatMajor (formats the C/C++; comes with LLVM or the VS Code C/C++ extension)"
    if (-not $CheckOnly -and (Install-WithWinget 'LLVM.LLVM' 'LLVM (clang-format)')) { $clang = Find-ClangFormat }
}
if ($clang) {
    $verText = (& $clang --version) -join ' '
    if ($verText -match 'version (\d+)\.') {
        $major = [int]$Matches[1]
        if ($major -eq $ClangFormatMajor) {
            Write-Ok "clang-format $major ($clang)"
        } else {
            Write-Ok "clang-format $major ($clang)"
            $script:Notes.Add("clang-format is version $major; the code is formatted with $ClangFormatMajor, so the format check may flag lines. Install LLVM $ClangFormatMajor and set CLANG_FORMAT to its clang-format.exe if it does.")
        }
    }
}

# VS Code and the PlatformIO extension (optional)
$code = Get-Command code -ErrorAction SilentlyContinue
if (-not $code) {
    Write-Missing 'VS Code (optional: the editor this project is set up for)'
    if (-not $CheckOnly -and (Install-WithWinget 'Microsoft.VisualStudioCode' 'VS Code')) {
        $code = Get-Command code -ErrorAction SilentlyContinue
    }
}
if ($code) {
    $extensions = & code --list-extensions 2>$null
    if ($extensions -contains 'platformio.platformio-ide') {
        Write-Ok 'VS Code with the PlatformIO extension'
    } else {
        Write-Missing 'PlatformIO extension for VS Code (optional)'
        if (-not $CheckOnly -and (Confirm-Action 'Install the PlatformIO VS Code extension?')) {
            & code --install-extension platformio.platformio-ide
        }
    }
}

# KiCad 10 (optional) and Altium Designer 25 (installed by hand)
$kicad = Join-Path $env:LOCALAPPDATA 'Programs\KiCad\10.0\bin\kicad-cli.exe'
if (-not (Test-Path $kicad)) { $kicad = Join-Path $env:ProgramFiles 'KiCad\10.0\bin\kicad-cli.exe' }
if (Test-Path $kicad) {
    Write-Ok "KiCad 10 ($kicad)"
} else {
    Write-Info '[info]    KiCad 10 not found: only needed to rerun the frozen rev A scripts (software/tools/make_pcb.py, make_altium_import.py)'
}
$altium = Get-Item (Join-Path $env:ProgramFiles 'Altium\AD*\X2.EXE') -ErrorAction SilentlyContinue | Select-Object -Last 1
if ($altium) {
    Write-Ok "Altium Designer ($($altium.FullName))"
} else {
    Write-Info '[info]    Altium Designer 25 not found: needed to edit hardware\pcb (licensed; install it from altium.com)'
}

if ($CheckOnly) {
    Write-Step 'Check only: nothing was changed'
    foreach ($p in $script:Problems) { Write-Host "   ! $p" -ForegroundColor Yellow }
    foreach ($n in $script:Notes) { Write-Host "   - $n" }
    if ($script:Problems.Count -gt 0) { exit 1 }
    exit 0
}

# ---- 3. Configure the clone -------------------------------------------------------------------------------------

Write-Step 'Configure the clone'
if (Get-Command git -ErrorAction SilentlyContinue) {
    & git config core.hooksPath software/githooks
    Write-Ok 'Pre-commit format hook enabled (core.hooksPath = software/githooks)'
    & git config core.longpaths true
    Write-Ok 'Long paths enabled for this repository (core.longpaths = true)'
}

# The dotfiles that git and editors need at the top (.gitignore, .gitattributes, .editorconfig, .vscode): hidden in
# Explorer (hidden attribute) and in VS Code (files.exclude in the git-ignored .vscode\settings.json).
foreach ($name in '.gitignore', '.gitattributes', '.editorconfig', '.vscode') {
    $item = Get-Item -LiteralPath (Join-Path $Root $name) -Force -ErrorAction SilentlyContinue
    if ($item) { $item.Attributes = $item.Attributes -bor [IO.FileAttributes]::Hidden }
}
$vsSettings = Join-Path $Root '.vscode\settings.json'
if (-not (Test-Path $vsSettings)) {
    New-Item -ItemType Directory -Force (Split-Path $vsSettings) | Out-Null
    $hide = '{ "files.exclude": { "**/.git": true, ".gitignore": true, ".gitattributes": true, ".editorconfig": true, "**/.clang-format": true, "**/.pio": true } }'
    [IO.File]::WriteAllText($vsSettings, $hide + "`n")
}
Write-Ok 'Root dotfiles hidden in Explorer and VS Code (show them with: View > Show > Hidden items)'

if (-not (Get-Command gcc -ErrorAction SilentlyContinue) -and $winlibs) {
    # software/tools/run_tests.py finds WinLibs on its own; PATH is for running "pio test" directly.
    if (Confirm-Action "Add WinLibs GCC to your user PATH ($winlibs)?") {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        $newPath = (@($userPath, $winlibs) | Where-Object { $_ }) -join ';'
        [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
        Update-SessionPath
        Write-Ok 'WinLibs GCC added to the user PATH (new terminals pick it up)'
    }
}

# Altium keeps a few absolute paths of the machine it last saved on. They're harmless (Altium falls back to the
# file next to the document, and rewrites them on save), so only list them.
$altiumFiles = Get-ChildItem (Join-Path $Root 'hardware\pcb') -Include *.SchDoc, *.PcbDoc, *.PcbLib -Recurse -ErrorAction SilentlyContinue
$stale = @()
foreach ($f in $altiumFiles) {
    $text = [System.Text.Encoding]::GetEncoding(28591).GetString([System.IO.File]::ReadAllBytes($f.FullName))
    foreach ($m in [regex]::Matches($text, '(?:TemplateFileName|REPORTFILENAME)=([A-Za-z]:\\[^|\r\n\x00]*)')) {
        $path = $m.Groups[1].Value
        if (-not (Test-Path $path)) { $stale += "$($f.Name): $path" }
    }
}
if ($stale.Count -gt 0) {
    $script:Notes.Add("Altium documents still point at another machine's files (harmless; rewritten when saved). If Altium reports a missing sheet template, pick the *_template.SCHDOT next to the sheet under Design > Templates. $($stale.Count) path(s), for example: $($stale[0])")
} else {
    Write-Ok 'No stale absolute paths in the Altium documents'
}

# ---- 4. PlatformIO environments ---------------------------------------------------------------------------------

if ($py -and (Get-PipPackageVersion $py.Exe 'platformio')) {
    Write-Step 'PlatformIO toolchains and libraries (first run downloads a few hundred MB)'
    & $py.Exe -m platformio pkg install -d (Join-Path $Root 'firmware') -e esp32s3 -e darko_pcb -e native
    if ($LASTEXITCODE -eq 0) { Write-Ok 'All environments installed' }
    else { $script:Problems.Add('PlatformIO could not install the environments (see above).') }
}

# ---- 5. Docs, tests and builds ----------------------------------------------------------------------------------

if ($py -and (Get-PipPackageVersion $py.Exe 'markdown')) {
    Write-Step 'HTML copies of the docs'
    & $py.Exe software/tools/export_html.py | Select-Object -Last 2
}

if ($SkipTests) {
    $script:Notes.Add('Tests skipped (-SkipTests). Run them with: python software/tools/run_tests.py')
} elseif ($py -and $script:Problems.Count -eq 0) {
    $testArgs = @('software/tools/run_tests.py')
    if ($Quick) { $testArgs += '--quick' }
    Write-Step "Tests and builds: python $($testArgs -join ' ') (several minutes)"
    & $py.Exe @testArgs
    if ($LASTEXITCODE -ne 0) { $script:Problems.Add('The test run failed (see above).') }
    elseif (-not $Quick) { Write-Ok 'Firmware: firmware\bin\firmware.bin (SD card), firmware\bin\<env>\ (flash set)' }
} else {
    $script:Notes.Add('Tests not run because requirements are missing. Fix the items below and run setup.ps1 again.')
}

# ---- Summary ----------------------------------------------------------------------------------------------------

Write-Step 'Summary'
foreach ($n in $script:Notes) { Write-Host "   - $n" }
if ($script:Problems.Count -gt 0) {
    foreach ($p in $script:Problems) { Write-Host "   ! $p" -ForegroundColor Yellow }
    Write-Host '   Setup is not complete.' -ForegroundColor Yellow
    exit 1
}
Write-Host '   Setup complete. Open firmware\ in VS Code (PlatformIO), and hardware\pcb\design\darko_mp3.PrjPcb in Altium.' -ForegroundColor Green
exit 0
