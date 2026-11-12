<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}

function xlsxEscape(string $text): string {
    $clean = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F]/', '', $text) ?? '';
    return htmlspecialchars($clean, ENT_XML1 | ENT_QUOTES, 'UTF-8');
}

function xlsxColLetter(int $colIndex): string {
    $letter = '';
    $n = $colIndex;
    while ($n > 0) {
        $n--;
        $letter = chr(65 + ($n % 26)) . $letter;
        $n = intdiv($n, 26);
    }
    return $letter;
}

function streamWorkbookDownload(array $sheets, string $filenameBase): void {
    if (!class_exists('ZipArchive')) {
        $csvName = preg_replace('/\.xlsx$/i', '', $filenameBase) . '.csv';
        header('Content-Type: text/csv; charset=UTF-8');
        header("Content-Disposition: attachment; filename=\"{$csvName}\"");
        header('Access-Control-Expose-Headers: Content-Disposition');
        $out = fopen('php://output', 'w');
        fwrite($out, "\xEF\xBB\xBF");
        foreach ($sheets as $sheet) {
            fputcsv($out, ['--- ' . $sheet['title'] . ' ---']);
            fputcsv($out, $sheet['headers']);
            foreach ($sheet['rows'] as $r) {
                $safeRow = array_map(fn($v) => is_numeric($v) ? $v : csvSafeCell($v), $r);
                fputcsv($out, $safeRow);
            }
            fputcsv($out, []);
        }
        fclose($out);
        exit;
    }

    $tmpPath = tempnam(sys_get_temp_dir(), 'pos_xlsx_');
    if ($tmpPath === false) {
        sendError('No se pudo generar archivo temporal Excel.', 500);
    }

    $zip = new ZipArchive();
    if ($zip->open($tmpPath, ZipArchive::OVERWRITE) !== true) {
        @unlink($tmpPath);
        sendError('No se pudo empaquetar el archivo Excel.', 500);
    }

    $sheetCount = count($sheets);
    $contentTypesSheets = '';
    $workbookSheets = '';
    $workbookRels = '';

    for ($i = 0; $i < $sheetCount; $i++) {
        $idx = $i + 1;
        $title = mb_substr(preg_replace('/[:\\\\\/\?\*\[\]]/', ' ', $sheets[$i]['title']), 0, 31, 'UTF-8');
        $escTitle = xlsxEscape($title);
        $contentTypesSheets .= "<Override PartName=\"/xl/worksheets/sheet{$idx}.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml\"/>";
        $workbookSheets .= "<sheet name=\"{$escTitle}\" sheetId=\"{$idx}\" r:id=\"rId{$idx}\"/>";
        $workbookRels .= "<Relationship Id=\"rId{$idx}\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"worksheets/sheet{$idx}.xml\"/>";

        $headers = $sheets[$i]['headers'] ?? [];
        $rows = $sheets[$i]['rows'] ?? [];
        $moneyCols = $sheets[$i]['moneyCols'] ?? [];
        $pctCols = $sheets[$i]['pctCols'] ?? [];

        $colWidths = [];
        foreach ($headers as $cIdx => $hVal) {
            $colWidths[$cIdx + 1] = max(12, mb_strlen((string)$hVal, 'UTF-8') + 4);
        }

        $rowsXml = '';
        $rowsXml .= '<row r="1">';
        foreach ($headers as $cIdx => $hVal) {
            $cNum = $cIdx + 1;
            $ref = xlsxColLetter($cNum) . '1';
            $rowsXml .= '<c r="' . $ref . '" t="inlineStr" s="1"><is><t>' . xlsxEscape((string)$hVal) . '</t></is></c>';
        }
        $rowsXml .= '</row>';

        $rowNum = 2;
        foreach ($rows as $row) {
            $rowsXml .= '<row r="' . $rowNum . '">';
            foreach ($row as $cIdx => $val) {
                $cNum = $cIdx + 1;
                $ref = xlsxColLetter($cNum) . $rowNum;
                $len = mb_strlen((string)$val, 'UTF-8') + 3;
                if ($len > ($colWidths[$cNum] ?? 12)) {
                    $colWidths[$cNum] = min(46, $len);
                }
                if (is_int($val) || is_float($val)) {
                    $style = 0;
                    if (in_array($cNum, $moneyCols, true)) $style = 2;
                    elseif (in_array($cNum, $pctCols, true)) $style = 3;
                    $rowsXml .= '<c r="' . $ref . '" s="' . $style . '"><v>' . $val . '</v></c>';
                } else {
                    $rowsXml .= '<c r="' . $ref . '" t="inlineStr"><is><t xml:space="preserve">' . xlsxEscape(csvSafeCell((string)$val)) . '</t></is></c>';
                }
            }
            $rowsXml .= '</row>';
            $rowNum++;
        }

        $colsXml = '<cols>';
        foreach ($colWidths as $cNum => $w) {
            $colsXml .= "<col min=\"{$cNum}\" max=\"{$cNum}\" width=\"{$w}\" customWidth=\"1\"/>";
        }
        $colsXml .= '</cols>';

        $sheetXml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            . '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            . $colsXml
            . '<sheetData>' . $rowsXml . '</sheetData>'
            . '</worksheet>';
        $zip->addFromString("xl/worksheets/sheet{$idx}.xml", $sheetXml);
    }

    $stylesIdx = $sheetCount + 1;
    $workbookRels .= "<Relationship Id=\"rId{$stylesIdx}\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles\" Target=\"styles.xml\"/>";

    $zip->addFromString('[Content_Types].xml',
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        . '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        . '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.relationships+xml"/>'
        . '<Default Extension="xml" ContentType="application/xml"/>'
        . '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        . '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        . $contentTypesSheets
        . '</Types>'
    );

    $zip->addFromString('_rels/.rels',
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        . '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        . '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        . '</Relationships>'
    );

    $zip->addFromString('xl/workbook.xml',
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        . '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        . '<sheets>' . $workbookSheets . '</sheets>'
        . '</workbook>'
    );

    $zip->addFromString('xl/_rels/workbook.xml.rels',
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        . '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        . $workbookRels
        . '</Relationships>'
    );

    $zip->addFromString('xl/styles.xml',
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        . '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        . '<numFmts count="1"><numFmt numFmtId="164" formatCode="&quot;$&quot;#,##0"/></numFmts>'
        . '<fonts count="2">'
        . '<font><sz val="10"/><name val="Calibri"/></font>'
        . '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        . '</fonts>'
        . '<fills count="3">'
        . '<fill><patternFill patternType="none"/></fill>'
        . '<fill><patternFill patternType="gray125"/></fill>'
        . '<fill><patternFill patternType="solid"><fgColor rgb="FF0F293A"/></patternFill></fill>'
        . '</fills>'
        . '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        . '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        . '<cellXfs count="4">'
        . '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        . '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        . '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        . '<xf numFmtId="10" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        . '</cellXfs>'
        . '</styleSheet>'
    );

    $zip->close();
    $xlsxName = preg_replace('/\.xlsx$/i', '', $filenameBase) . '.xlsx';
    header('Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
    header("Content-Disposition: attachment; filename=\"{$xlsxName}\"");
    header('Access-Control-Expose-Headers: Content-Disposition');
    header('Content-Length: ' . filesize($tmpPath));
    header('X-Content-Type-Options: nosniff');
    readfile($tmpPath);
    @unlink($tmpPath);
    exit;
}
