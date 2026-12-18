# Select the x64 toolchain in an ordinary PowerShell session or reuse a Developer PowerShell.
$ErrorActionPreference = 'Stop'
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64' -or -not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $locator = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $locator)) {
        throw 'Install Visual Studio Build Tools with Desktop development with C++ to build vmtr.'
    }
    $vs = & $locator -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { throw 'Missing Visual Studio x64 C++ tools.' }
    & "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location -LiteralPath $PSScriptRoot
try {
    $files = @('hdp.c')
    foreach ($folder in @('sys','decode','encode')) {
        $files += Get-ChildItem -LiteralPath "idjxr/$folder" -Filter '*.c' |
            Sort-Object Name | ForEach-Object { "idjxr/$folder/$($_.Name)" }
    }
    & cl.exe /nologo /O2 /LD /MT /w /D__ANSI__ /DDISABLE_PERF_MEASUREMENT /D__LP64__=1 /D_byteswap_ulong=jxr_byteswap_ulong /Iidjxr /Iidjxr/common/include /Iidjxr/sys /Fe:hdp.dll @files /link /Brepro /NOLOGO
    if ($LASTEXITCODE -ne 0) { throw 'HDP codec build failed' }
} finally {
    Pop-Location
}
