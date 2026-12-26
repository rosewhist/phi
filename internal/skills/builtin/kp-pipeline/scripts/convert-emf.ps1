# EMF/WMF -> PNG (Markdown can only show bitmaps). Rendered via .NET System.Drawing.
# ASCII-only on purpose: Windows PowerShell 5.1 reads .ps1 as ANSI without a BOM.
#   powershell -NoProfile -File convert-emf.ps1 -Dir <image dir> -Names a.emf,b.emf
param(
  [Parameter(Mandatory = $true)][string]$Dir,
  [Parameter(Mandatory = $true)][string]$Names
)
Add-Type -AssemblyName System.Drawing
$ok = $true
foreach ($name in $Names.Split(',')) {
  $src = Join-Path $Dir $name
  if (-not (Test-Path $src)) { continue }
  $dst = [System.IO.Path]::ChangeExtension($src, '.png')
  try {
    $img = [System.Drawing.Image]::FromFile($src)
    try {
      # 1.6x so wire labels survive; the EMF preview is small.
      $w = [int]($img.Width * 1.6); $h = [int]($img.Height * 1.6)
      $bmp = New-Object System.Drawing.Bitmap($w, $h)
      $g = [System.Drawing.Graphics]::FromImage($bmp)
      $g.Clear([System.Drawing.Color]::White)
      $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
      $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
      $g.DrawImage($img, 0, 0, $w, $h)
      $g.Dispose()
      $bmp.Save($dst, [System.Drawing.Imaging.ImageFormat]::Png)
      $bmp.Dispose()
      Write-Output ("{0} -> {1}" -f $name, (Split-Path $dst -Leaf))
    } finally { $img.Dispose() }
  } catch {
    Write-Error ("convert failed {0}: {1}" -f $name, $_.Exception.Message)
    $ok = $false
  }
}
if (-not $ok) { exit 1 }
