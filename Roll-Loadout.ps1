#Requires -Version 5.1
# Thin launcher — logic lives in roll_loadout.py (uses official game data pools).
$ErrorActionPreference = 'Stop'
$root = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
$py = Join-Path $root 'roll_loadout.py'
python $py
exit $LASTEXITCODE
