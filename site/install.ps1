# Installs tir, Iran's calendar in your terminal: https://github.com/Abolfazlrwm/tir
#
#   irm https://abolfazlrwm.github.io/tir/install.ps1 | iex
#
# It downloads tir for Windows (no Python is needed) into %LOCALAPPDATA%\Programs\tir, adds
# that folder to your PATH and runs "tir setup", which shows the date in every new PowerShell.
# "tir setup --remove" undoes the setup.
#
#   $env:TIR_VERSION = 'v27.01.01.2'   install this version instead of the latest one
#   $env:TIR_NO_SETUP = '1'            do not touch the profile of PowerShell
#   $env:TIR_NO_PATH = '1'             do not change the PATH

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # the progress bar makes downloads very slow
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $repository = 'Abolfazlrwm/tir'
    if ($env:TIR_VERSION) {
        $url = "https://github.com/$repository/releases/download/$env:TIR_VERSION/tir-windows-x64.zip"
    } else {
        $url = "https://github.com/$repository/releases/latest/download/tir-windows-x64.zip"
    }
    if ($env:TIR_DOWNLOAD_URL) { $url = $env:TIR_DOWNLOAD_URL }
    $folder = Join-Path $env:LOCALAPPDATA 'Programs\tir'
    $archive = Join-Path ([IO.Path]::GetTempPath()) ("tir-" + [Guid]::NewGuid().ToString('N') + '.zip')

    Write-Host "Downloading $url"
    if (Test-Path -LiteralPath $url) {
        Copy-Item -LiteralPath $url -Destination $archive
    } else {
        Invoke-WebRequest -Uri $url -OutFile $archive -UseBasicParsing
    }
    try {
        if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
    } catch {
        throw "Could not replace $folder; close the programs that use tir (for example tir live) and try again."
    }
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    Expand-Archive -LiteralPath $archive -DestinationPath $folder -Force
    Remove-Item -LiteralPath $archive
    $tir = Join-Path $folder 'tir.exe'

    if (-not $env:TIR_NO_PATH) {
        $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
        $path = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $entries = @($path -split ';' | Where-Object { $_ })
        if ($entries -notcontains $folder) {
            $key.SetValue('Path', (($entries + $folder) -join ';'), [Microsoft.Win32.RegistryValueKind]::ExpandString)
            # Tell Windows that the environment changed, so that new terminals see the new PATH.
            [Environment]::SetEnvironmentVariable('TIR_INSTALLED', '1', 'User')
            [Environment]::SetEnvironmentVariable('TIR_INSTALLED', $null, 'User')
            Write-Host "Added $folder to your PATH."
        }
        $key.Close()
        if (($env:Path -split ';') -notcontains $folder) { $env:Path = "$env:Path;$folder" }
    }

    Write-Host "Installed $(& $tir --version) in $folder"
    if (-not $env:TIR_NO_SETUP) { & $tir setup }
}
