param([string]$ImagePath = "")
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $asTaskGeneric = [System.WindowsRuntimeSystemExtensions].GetMethods() | 
        Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod } | 
        Select-Object -First 1

    function Await($winRtTask, $resultType) {
        $asTask = $asTaskGeneric.MakeGenericMethod($resultType)
        $netTask = $asTask.Invoke($null, @($winRtTask))
        $netTask.Wait(-1) | Out-Null
        $netTask.Result
    }

    [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
    [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
    [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
    [Windows.Storage.StorageFile, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null

    $lang = [Windows.Globalization.Language]::new("en-US")
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
    if (-not $engine) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    }
    if (-not $engine) { exit 1 }

    function Process-Image([string]$p) {
        if (-not (Test-Path $p)) {
            return '{"text":"","words":[]}'
        }
        $fullPath = (Resolve-Path $p).Path
        $fileTask = [Windows.Storage.StorageFile]::GetFileFromPathAsync($fullPath)
        $file = Await $fileTask ([Windows.Storage.StorageFile])

        $streamTask = $file.OpenAsync([Windows.Storage.FileAccessMode]::Read)
        $stream = Await $streamTask ([Windows.Storage.Streams.IRandomAccessStream])

        $decoderTask = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)
        $decoder = Await $decoderTask ([Windows.Graphics.Imaging.BitmapDecoder])

        $bitmapTask = $decoder.GetSoftwareBitmapAsync()
        $bitmap = Await $bitmapTask ([Windows.Graphics.Imaging.SoftwareBitmap])

        $ocrTask = $engine.RecognizeAsync($bitmap)
        $result = Await $ocrTask ([Windows.Media.Ocr.OcrResult])

        $words = @()
        foreach ($line in $result.Lines) {
            foreach ($word in $line.Words) {
                $words += @{
                    text = $word.Text
                    x = [int]$word.BoundingRect.X
                    y = [int]$word.BoundingRect.Y
                    w = [int]$word.BoundingRect.Width
                    h = [int]$word.BoundingRect.Height
                }
            }
        }
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        return (@{ text = $result.Text; words = $words } | ConvertTo-Json -Compress)
    }

    if ($ImagePath) {
        $json = Process-Image $ImagePath
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        [Console]::Out.WriteLine($json)
    } else {
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        [Console]::Out.WriteLine("READY")
        [Console]::Out.Flush()
        while ($line = [Console]::In.ReadLine()) {
            $line = $line.Trim()
            if (-not $line) { continue }
            if ($line -eq "QUIT") { break }
            try {
                $resJson = Process-Image $line
                [Console]::Out.WriteLine($resJson)
                [Console]::Out.Flush()
            } catch {
                [Console]::Out.WriteLine('{"text":"","words":[]}')
                [Console]::Out.Flush()
            }
        }
    }
} catch {
    exit 2
}
