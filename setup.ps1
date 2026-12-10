<#
.SYNOPSIS
  One-command setup for the AI Video & 3D Motion Studio on a new Windows PC.
  Installs FFmpeg, Python TTS/Whisper deps, Remotion, Three.js animation-skills,
  creates local .env, and prompts for local brand/about_me/ creator profile.
#>
param(
  [switch]$SkipPrompts
)

$ErrorActionPreference = 'Stop'
$ROOT = $PSScriptRoot

function Say($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Refresh-Path {
  $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
              [System.Environment]::GetEnvironmentVariable('Path', 'User')
}

Refresh-Path

# 1. System prerequisites
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  throw 'Node.js 18+ is required. Install via: winget install OpenJS.NodeJS.LTS'
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  throw 'Python 3.10+ is required. Install via: winget install Python.Python.3.13'
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
  Say 'Installing FFmpeg via winget...'
  winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
  Refresh-Path
}

# 2. Python audio/TTS/Whisper packages
Say 'Installing Python TTS & transcription packages...'
python -m pip install --upgrade elevenlabs edge-tts python-dotenv mutagen openai-whisper anthropic

# 3. Remotion dependencies + headless browser
Push-Location $ROOT
try {
  Say 'Installing Remotion studio dependencies...'
  if (Get-Command pnpm -ErrorAction SilentlyContinue) {
    pnpm install --config.node-linker=hoisted
  } else {
    npm install
  }
  Say 'Ensuring Remotion Chrome Headless Shell...'
  npx remotion browser ensure

  # 4. Three.js 3D animation-skills kit
  $KIT = Join-Path $ROOT 'animation-skills\kit'
  if (Test-Path $KIT) {
    Say 'Installing 3D animation-skills kit dependencies (three, playwright)...'
    if (Get-Command pnpm -ErrorAction SilentlyContinue) {
      pnpm install --dir $KIT --config.node-linker=hoisted
    } else {
      npm install --prefix $KIT --no-audit --no-fund
    }
    # Link any existing project engine folders to kit\node_modules
    Get-ChildItem (Join-Path $ROOT 'videos') -Directory -ErrorAction SilentlyContinue | ForEach-Object {
      $eng = Join-Path $_.FullName 'engine'
      $nm = Join-Path $eng 'node_modules'
      if ((Test-Path $eng) -and -not (Test-Path $nm)) {
        New-Item -ItemType Junction -Path $nm -Target (Join-Path $KIT 'node_modules') | Out-Null
      }
    }
  }
} finally {
  Pop-Location
}

# 5. Create local .env from .env.example
$envPath = Join-Path $ROOT '.env'
if (-not (Test-Path $envPath)) {
  Copy-Item (Join-Path $ROOT '.env.example') $envPath
  if (-not $SkipPrompts) {
    Say 'API Key Setup (stored locally in .env, gitignored)'
    $elKey = Read-Host 'Enter ElevenLabs API key (or press Enter to skip and use free edge-tts)'
    if ($elKey) {
      (Get-Content $envPath) -replace '^ELEVENLABS_API_KEY=.*', "ELEVENLABS_API_KEY=$elKey" | Set-Content $envPath
    }
    $anKey = Read-Host 'Enter Anthropic API key for the idea-to-reel planner (or press Enter to skip and use `ant auth login`)'
    if ($anKey) {
      (Get-Content $envPath) -replace '^ANTHROPIC_API_KEY=.*', "ANTHROPIC_API_KEY=$anKey" | Set-Content $envPath
    }
  }
}

# 6. First-run About Me setup (stored locally in brand/about_me/, gitignored)
$aboutDir = Join-Path $ROOT 'brand\about_me'
if (-not (Test-Path $aboutDir)) {
  New-Item -ItemType Directory -Force $aboutDir | Out-Null
  if (-not $SkipPrompts) {
    Say 'Creator "About Me" Setup (stored locally in brand/about_me/, never pushed to Git)'
    Write-Host 'Answer briefly or press Enter to skip (your AI assistant will interview you later).' -ForegroundColor Gray
    $who = Read-Host 'Who are you & what is your main stack/niche?'
    $goal = Read-Host 'Who is your target audience & channel goal?'
    $tone = Read-Host 'What voice/tone do you want for scripts? (e.g. casual, witty, direct)'
    $inspo = Read-Host 'Any inspiration channels/styles? (e.g. Fireship, Zack D. Films)'
    $work = Read-Host 'Workflow preference? (default: step-by-step check-ins before building)'

    $today = (Get-Date).ToString('yyyy-MM-dd')
    if (-not $who) { $who = 'Creator profile pending — run about-me interview before first script.' }
    if (-not $goal) { $goal = 'Define audience & channel goal.' }
    if (-not $tone) { $tone = 'Conversational, clear, zero generic AI cliches.' }
    if (-not $inspo) { $inspo = 'None added yet.' }
    if (-not $work) { $work = 'Step-by-step check-ins: confirm script beats, assets, and SFX before rendering.' }

    @"
# Who I Am
Updated: $today

- Profile & stack: $who
- Audience & goal: $goal
"@ | Set-Content (Join-Path $aboutDir 'who_i_am.md') -Encoding UTF8

    @"
# How You Work
Updated: $today

- Video workflow preference: $work
- Never leave fake or placeholder metrics/UI text in renders.
"@ | Set-Content (Join-Path $aboutDir 'how_you_work.md') -Encoding UTF8

    @"
# Voice
Updated: $today

- Tone: $tone
- Cut generic AI cliches ("game-changer", "dive in", "in today's world", "unlock").
"@ | Set-Content (Join-Path $aboutDir 'voice.md') -Encoding UTF8

    @"
# Competitors & Inspiration Channels
Updated: $today

- Inspiration: $inspo
"@ | Set-Content (Join-Path $aboutDir 'competitors.md') -Encoding UTF8
  }
}

Say 'Setup complete! Test with: npm run check && python tools/voiceover.py --help'
