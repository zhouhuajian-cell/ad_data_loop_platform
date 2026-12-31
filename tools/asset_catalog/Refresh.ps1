param([switch]$NoOpen)
$ErrorActionPreference = 'Stop'
$view = Join-Path $HOME 'ADLoop/catalog-view'
if ((Get-Item -LiteralPath $view).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected output link' }
if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($view)).DriveType -ne 'Fixed') { throw 'Local disk required' }
$next = Join-Path $view ("catalog-" + [Guid]::NewGuid().ToString("N") + ".tmp")
$dest = Join-Path $view 'overview.html'
scp -q -o BatchMode=yes -o ConnectTimeout=8 root@10.2.248.34:/opt/ue5_releases/adloop-catalog-20261231/data/overview.html $next
if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $next)) { throw 'Sync failed. Last snapshot retained.' }
$content = [IO.File]::ReadAllText($next)
if (!$content.Contains('const d=') -or !$content.Contains('</html>') -or $content.Contains('__CATALOG__')) { throw 'Snapshot invalid' }
if (Test-Path -LiteralPath $dest) { [IO.File]::Replace($next,$dest,(Join-Path $view 'previous.html')) } else { [IO.File]::Move($next,$dest) }
if (!$NoOpen) { Start-Process -FilePath $dest }
