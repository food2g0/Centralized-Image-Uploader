# Complete RMS Build Script
# This script builds the app and prepares it for Inno Setup

Write-Host "=== RMS Build Script ===" -ForegroundColor Cyan

# Step 0: Resolve the project's venv Python explicitly. Plain "python" on
# PATH is not reliable here - it has resolved to the global Python install
# (no firebase_admin/pyrebase installed there) in some shells, which caused
# PyInstaller to silently exclude those packages from the build entirely
# (a much smaller .exe that can't reach Firebase at all, including login).
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "[FAILED] venv Python not found at $venvPython" -ForegroundColor Red
    Write-Host "Create it first: python -m venv .venv ; .venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}
Write-Host "Using Python: $venvPython" -ForegroundColor Cyan

# Sanity check: fail loudly now rather than silently shipping a broken build
foreach ($mod in @("firebase_admin", "pyrebase")) {
    & $venvPython -c "import $mod" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAILED] $mod is not installed in the venv Python - install it before building." -ForegroundColor Red
        exit 1
    }
}

# Step 1: Clean old builds
Write-Host "`n[1/4] Cleaning old builds..." -ForegroundColor Yellow
Remove-Item -Recurse -Force "dist\main", "build", "main.spec" -ErrorAction SilentlyContinue

# Step 2: Build with PyInstaller
Write-Host "[2/4] Building with PyInstaller..." -ForegroundColor Yellow
& $venvPython -m PyInstaller --windowed `
  --icon "Logo.ico" `
  --add-data "serviceAccountKey.json;." `
  --add-data "Logo.ico;." `
  --add-data "version.txt;." `
  --add-data "fonts;fonts" `
  --distpath "dist" `
  --name "main" `
  main.py

if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] PyInstaller build successful" -ForegroundColor Green
} else {
    Write-Host "[FAILED] PyInstaller build failed" -ForegroundColor Red
    exit 1
}

# Step 2b: Verify PyInstaller actually bundled Firebase - catches a repeat of
# the exact failure this build was broken by, instead of shipping a smaller,
# broken .exe silently again.
$warnFile = "build\main\warn-main.txt"
if (Test-Path $warnFile) {
    $missingFirebase = Select-String -Path $warnFile -Pattern "missing module named (firebase_admin|pyrebase)( |$)" -Quiet
    if ($missingFirebase) {
        Write-Host "[FAILED] PyInstaller did not bundle firebase_admin/pyrebase - see $warnFile" -ForegroundColor Red
        Write-Host "The build would produce an .exe that cannot log in. Aborting." -ForegroundColor Red
        exit 1
    }
}

$distSizeMB = [math]::Round((Get-ChildItem "dist\main" -Recurse | Measure-Object -Property Length -Sum).Sum / 1MB, 1)
Write-Host "  dist\main size: $distSizeMB MB" -ForegroundColor Cyan
if ($distSizeMB -lt 50) {
    Write-Host "[WARNING] dist\main is unusually small ($distSizeMB MB, expected 50MB+) - the build may be missing dependencies. Check build\main\warn-main.txt." -ForegroundColor Yellow
}

# Step 3: Copy essential files to dist\main
Write-Host "[3/4] Copying essential files..." -ForegroundColor Yellow
Copy-Item "serviceAccountKey.json" "dist\main\" -Force
Copy-Item "Logo.ico" "dist\main\" -Force
Copy-Item "version.txt" "dist\main\" -Force

# Verify files
$files = @("dist\main\main.exe", "dist\main\serviceAccountKey.json", "dist\main\Logo.ico", "dist\main\version.txt")
$all_present = $true
foreach ($file in $files) {
    if (Test-Path $file) {
        Write-Host "  [OK] $(Split-Path $file -Leaf)" -ForegroundColor Green
    } else {
        Write-Host "  [FAILED] $(Split-Path $file -Leaf) - MISSING!" -ForegroundColor Red
        $all_present = $false
    }
}

if ($all_present) {
    Write-Host "`n[4/4] Build complete!" -ForegroundColor Green
    Write-Host "`nNext steps:" -ForegroundColor Cyan
    Write-Host "1. Open Inno Setup Compiler"
    Write-Host "2. File -> Open -> setup.iss"
    Write-Host "3. Click Compile"
    Write-Host "4. Installer will be in: output\installer.exe"
} else {
    Write-Host "`n[FAILED] Build incomplete - some files are missing" -ForegroundColor Red
    exit 1
}
