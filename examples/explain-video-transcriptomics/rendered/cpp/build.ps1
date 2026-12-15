$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $cxx = $env:CXX
    if (-not $cxx) {
        $cxx = if (Get-Command g++ -ErrorAction SilentlyContinue) { 'g++' } else { 'clang++' }
    }
    $py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'python3' }
    $missing = @($cxx, $py, 'node', 'ffmpeg') | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) }
    if ($missing) {
        throw @"
Missing: $($missing -join ', '). Building video requires a C++20 compiler, Python 3 for audio, Node for captions and FFmpeg with libx264 and AAC.
Install the missing tools, reopen PowerShell and retry cpp\build.ps1:
winget install BrechtSanders.WinLibs.POSIX.UCRT
winget install Python.Python.3.13
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg
"@
    }
    New-Item -ItemType Directory -Force out | Out-Null
    & $cxx -std=c++20 -O2 -Wall -Wextra cpp\main.cpp -o out\tokn_explainer.exe
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $timeline = & .\out\tokn_explainer.exe --timeline
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $sb = $timeline | ConvertFrom-Json
    & .\out\tokn_explainer.exe --keyframes out\keyframes
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $py cpp\narration.py storyboard.json out\narration.wav
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $mix = Get-Content -Raw out\audio_manifest.json | ConvertFrom-Json
    if (-not (Test-Path out\narration.wav) -or -not $mix.speech_rendered -or $mix.channels -ne 2) {
        throw 'Stereo narration missing. Enable a Windows SAPI English voice or install eSpeak NG and retry cpp\build.ps1.'
    }
    & node cpp\captions.cjs storyboard.json out
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    # Windows PowerShell converts native pipelines to text. Pump the binary
    # streams directly and check both processes, including an early producer EOF.
    $size = "$($sb.width)x$($sb.height)"
    $producer = New-Object System.Diagnostics.Process
    $encoder = New-Object System.Diagnostics.Process
    foreach ($proc in @($producer, $encoder)) {
        $proc.StartInfo.UseShellExecute = $false
        $proc.StartInfo.WorkingDirectory = $PWD.Path
    }
    $producer.StartInfo.FileName = (Resolve-Path 'out\tokn_explainer.exe').Path
    $producer.StartInfo.Arguments = '--raw-rgba'
    $producer.StartInfo.RedirectStandardOutput = $true
    $encoder.StartInfo.FileName = (Get-Command ffmpeg).Source
    $encoder.StartInfo.Arguments = "-hide_banner -loglevel error -y -f rawvideo -pix_fmt rgba -s $size -r $($sb.fps) -i - -i out\narration.wav -c:v libx264 -crf 21 -preset medium -movflags +faststart -pix_fmt yuv420p -c:a aac -ac 2 -b:a 128k out\explainer_cpp.mp4"
    $encoder.StartInfo.RedirectStandardInput = $true
    try {
        [void]$encoder.Start()
        try {
            [void]$producer.Start()
            try {
                $producer.StandardOutput.BaseStream.CopyTo($encoder.StandardInput.BaseStream, 1048576)
            } finally {
                $producer.StandardOutput.Close()
                $producer.WaitForExit()
            }
        } finally {
            $encoder.StandardInput.Close()
            $encoder.WaitForExit()
        }
        if ($producer.ExitCode -ne 0) { throw "Renderer failed ($($producer.ExitCode))." }
        if ($encoder.ExitCode -ne 0) { throw "FFmpeg failed ($($encoder.ExitCode))." }
    } finally {
        $producer.Dispose()
        $encoder.Dispose()
    }
    Write-Host 'BUILT: out\explainer_cpp.mp4'
} finally {
    Pop-Location
}
