# PowerShell 7. Run from the project root with Docker in Linux container mode.
param([int] $HttpsPort = 3443, [int] $RecoveryPort = 3497)
$ErrorActionPreference = 'Stop'
$suffix = [Guid]::NewGuid().ToString('N').Substring(0, 10)
$stage = @('-p', "ids-stage-$suffix", '-f', 'compose.yaml', '-f', 'infra/docker/compose.production.yaml', '-f', 'infra/docker/compose.ingress.yaml')
$restore = @('-p', "ids-restore-$suffix", '-f', 'compose.yaml', '-f', 'infra/docker/compose.production.yaml')
$secret = New-TemporaryFile
$certificate = New-TemporaryFile
$archive = New-TemporaryFile

function Invoke-Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose command failed.' }
}

try {
    $env:IDS_ENROLLMENT_SOURCE = $secret.FullName
    Set-Content -LiteralPath $secret.FullName -Value ([Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))) -NoNewline
    $env:IDS_DOMAIN = 'localhost'
    $env:IDS_CADDY_TLS_DIRECTIVE = 'tls internal'
    $env:IDS_HTTPS_BIND = '127.0.0.1'
    $env:IDS_HTTPS_PORT = "$HttpsPort"
    $env:WEB_PORT = "$RecoveryPort"
    $env:FRONTEND_URL = "https://localhost:$HttpsPort"
    $env:NODE_EXTRA_CA_CERTS = $certificate.FullName
    Invoke-Compose @stage up --build --wait --wait-timeout 90
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        docker compose @stage cp ingress:/data/caddy/pki/authorities/local/root.crt $certificate.FullName 2>$null
        if ($LASTEXITCODE -eq 0) { break }
        Start-Sleep -Seconds 1
    }
    if ($certificate.Length -eq 0 -and (Get-Item -LiteralPath $certificate.FullName).Length -eq 0) {
        throw 'Staging certificate was unavailable.'
    }
    node infra/scripts/smoke.mjs
    if ($LASTEXITCODE -ne 0) { throw 'Trusted HTTPS smoke failed.' }

    @'
import assert from 'node:assert/strict'
const samples = []
for (let batch = 0; batch < 4; batch++) {
  await Promise.all(Array.from({ length: 6 }, async () => {
    const start = performance.now()
    const response = await fetch(new URL('/api/chat', process.env.FRONTEND_URL), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: 'How can I apply least privilege?' }),
      signal: AbortSignal.timeout(10000),
    })
    assert.equal(response.status, 200)
    assert.equal((await response.json()).citations[0].id, 'access-control')
    samples.push(performance.now() - start)
  }))
}
samples.sort((a, b) => a - b)
console.log(`HTTPS load sample: ${samples.length}/24 succeeded at concurrency 6, p95 ${Math.round(samples[22])} ms.`)
'@ | node --input-type=module
    if ($LASTEXITCODE -ne 0) { throw 'HTTPS load sample failed.' }

    Invoke-Compose @stage exec -T backend python -m app.backup create /var/lib/ids/rehearsal.sqlite
    Invoke-Compose @stage cp backend:/var/lib/ids/rehearsal.sqlite $archive.FullName
    Invoke-Compose @restore build backend frontend
    Invoke-Compose @restore run --rm --no-deps --volume "$($archive.FullName):/rehearsal.sqlite:ro" backend python -m app.backup restore /rehearsal.sqlite
    Invoke-Compose @restore up --wait --wait-timeout 90
    Invoke-Compose @restore exec -T backend python -c "from pathlib import Path; import os; from app.jobs import JobStore; s=JobStore(Path(os.environ['IDS_DB_PATH'])); assert s.counts().get('succeeded',0)==4; print('Fresh volume recovered all four completed jobs.')"
}
finally {
    docker compose @restore down --volumes
    docker compose @stage down --volumes
    Remove-Item -LiteralPath $secret.FullName,$certificate.FullName,$archive.FullName
    foreach ($name in @('IDS_ENROLLMENT_SOURCE','IDS_DOMAIN','IDS_CADDY_TLS_DIRECTIVE','IDS_HTTPS_BIND','IDS_HTTPS_PORT','WEB_PORT','FRONTEND_URL','NODE_EXTRA_CA_CERTS')) {
        Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
    }
}
