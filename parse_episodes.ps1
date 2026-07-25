function Get-Season($epNum) {
    if ($epNum -le 80) { return 1 }
    if ($epNum -le 130) { return 2 }
    if ($epNum -le 190) { return 3 }
    if ($epNum -le 259) { return 4 }
    if ($epNum -le 321) { return 5 }
    if ($epNum -le 389) { return 6 }
    if ($epNum -le 439) { return 7 }
    if ($epNum -le 490) { return 8 }
    if ($epNum -le 548) { return 9 }
    return 10
}

$text = [System.IO.File]::ReadAllText((Resolve-Path 'episodes_raw.txt'), [System.Text.Encoding]::UTF8)
$lines = $text -split "`n"

$merged = @()
foreach ($line in $lines) {
    $t = $line.Trim()
    if ($t -match '^\d+\.[^\t]' -and $t -notmatch '^\d+\.\t') {
        if ($merged.Count -gt 0) {
            $merged[-1] = $merged[-1].TrimEnd() + " " + $t
        } else {
            $merged += $line
        }
    } else {
        $merged += $line
    }
}

$episodes = @()
foreach ($line in $merged) {
    $t = $line.Trim()
    if (-not $t -or $t -match '^Сезон' -or $t -match '^№') { continue }

    $parts = $t -split "`t"
    if ($parts.Count -lt 2) { continue }

    if ($parts[0] -match '^(\d+)\.') {
        $epNum = [int]$Matches[1]
        $title = ($parts[1].Trim() -replace '\[\d+\]','').Trim()
        $summary = ""
        if ($parts.Count -gt 2) { $summary = $parts[2].Trim() }
        if (-not $title) { continue }

        $episodes += [PSCustomObject]@{
            id = $episodes.Count + 1
            episode_number = $epNum
            title = $title
            summary = $summary
            season = Get-Season $epNum
            image = "/static/images/$($episodes.Count + 1).jpg"
            video = ""
        }
    }
}

$json = $episodes | ConvertTo-Json -Depth 10
[System.IO.File]::WriteAllText((Resolve-Path 'episodes.json'), $json, [System.Text.Encoding]::UTF8)

$seasonCount = @{}
foreach ($ep in $episodes) { $s = $ep.season; $seasonCount[$s] = if ($seasonCount.ContainsKey($s)) { $seasonCount[$s] + 1 } else { 1 } }

Write-Host ("Parsed {0} episodes" -f $episodes.Count)
Write-Host "Season distribution:"
foreach ($s in ($seasonCount.Keys | Sort-Object)) {
    Write-Host ("  Season {0}: {1} episodes" -f $s, $seasonCount[$s])
}
