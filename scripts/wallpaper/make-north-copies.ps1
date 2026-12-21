# Makes screen-sized copies of Plasma's "North" wallpaper for the Lumia 950 (Windows PowerShell, System.Drawing).
#
# North ships one image per colour scheme, 5120x2880.png in images/ (8.4 MB) and in images_dark/ (16.6 MB, the one
# the dark theme shows), 14.7 Mpx each. On every turn between portrait and landscape plasmashell decodes and scales
# it again for the new screen size, on the phone's slow cores: the turn animation of 2026-12-21
# revealed the desktop before that was done, and the rest of the screen stayed black for a while. Plasma picks the
# image in a wallpaper package that is closest to the screen in shape and size (its own "Next" package ships
# 1080x1920, 720x1440, ... next to 2560x1440, ...), so these copies are what it decodes instead:
#   2560x1440.jpg  landscape: the image at half size
#   1440x2560.jpg  portrait: the image scaled to 2560 high, its middle 1440 columns (what Plasma's default
#                  "scaled and cropped" shows on a portrait screen)
# for each of images\ and images_dark\. build-firstboot.sh puts them into the overlay at
# usr/share/wallpapers/North/contents/images*/.
#
# The sources (copied read only out of the image) and the copies stay local (out\ is not in git: North is
# CC BY-SA, by Andrey Koshelev).
#   .\scripts\wallpaper\make-north-copies.ps1 -SourceDir out\wallpaper\src -OutDir out\wallpaper\North
#   (SourceDir\images\5120x2880.png and SourceDir\images_dark\5120x2880.png -> OutDir\images*\*.jpg)
param(
    [Parameter(Mandatory = $true)] [string] $SourceDir,
    [Parameter(Mandatory = $true)] [string] $OutDir,
    [int] $Quality = 92
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Save-Scaled([System.Drawing.Image] $img, [int] $w, [int] $h, [string] $path) {
    # Scale the source to cover w x h (keeping its shape) and keep the middle; high-quality bicubic, edge pixels
    # mirrored so that the borders do not darken.
    $scale = [Math]::Max($w / $img.Width, $h / $img.Height)
    $sw = $w / $scale
    $sh = $h / $scale
    $src = New-Object System.Drawing.RectangleF ((($img.Width - $sw) / 2), (($img.Height - $sh) / 2), $sw, $sh)
    $bmp = New-Object System.Drawing.Bitmap ($w, $h, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $attr = New-Object System.Drawing.Imaging.ImageAttributes
    try {
        $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $g.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
        $attr.SetWrapMode([System.Drawing.Drawing2D.WrapMode]::TileFlipXY)
        $dst = New-Object System.Drawing.Rectangle (0, 0, $w, $h)
        $g.DrawImage($img, $dst, $src.X, $src.Y, $src.Width, $src.Height, [System.Drawing.GraphicsUnit]::Pixel, $attr)
        $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
        $params = New-Object System.Drawing.Imaging.EncoderParameters (1)
        $params.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, [long]$Quality)
        $bmp.Save($path, $codec, $params)
    } finally {
        $attr.Dispose(); $g.Dispose(); $bmp.Dispose()
    }
    $f = Get-Item $path
    '{0}: {1}x{2}, from the source''s {3:N0},{4:N0} {5:N0}x{6:N0}, {7:N0} bytes' -f $f.Name, $w, $h, $src.X, $src.Y, $src.Width, $src.Height, $f.Length
}

foreach ($folder in 'images', 'images_dark') {
    # full paths: .NET resolves relative ones against the process's folder, not PowerShell's
    $srcPath = (Resolve-Path (Join-Path $SourceDir "$folder\5120x2880.png")).Path
    $dir = Join-Path $OutDir $folder
    New-Item -ItemType Directory -Force $dir | Out-Null
    $dir = (Resolve-Path $dir).Path
    $img = [System.Drawing.Image]::FromFile($srcPath)
    try {
        if ($img.Width -ne 5120 -or $img.Height -ne 2880) { throw "$srcPath`: expected 5120x2880, got $($img.Width)x$($img.Height)" }
        "$folder\"
        Save-Scaled $img 2560 1440 (Join-Path $dir '2560x1440.jpg')
        Save-Scaled $img 1440 2560 (Join-Path $dir '1440x2560.jpg')
    } finally {
        $img.Dispose()
    }
}
