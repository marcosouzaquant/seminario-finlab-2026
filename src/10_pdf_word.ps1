# Atualiza campos (sumário) de um .docx e exporta PDF pelo Microsoft Word.
# Uso: powershell -NoProfile -File src/10_pdf_word.ps1 <caminho.docx>
param([Parameter(Mandatory = $true)][string]$Docx)
$caminho = (Resolve-Path $Docx).Path
$pdf = [System.IO.Path]::ChangeExtension($caminho, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($caminho)
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)   # 17 = wdExportFormatPDF
    "paginas=" + $doc.ComputeStatistics(2)
    $doc.Close()
} finally {
    $word.Quit()
}
$pdf
