# Compares the DAX measures with reports/*.csv and data_quality.json.
# Open flotation.pbip in Power BI Desktop, refresh, then run: powershell -File powerbi\check_measures.ps1
$ErrorActionPreference = 'Stop'
$invariant = [Globalization.CultureInfo]::InvariantCulture
$reports = Join-Path $PSScriptRoot '..\reports'

$desktop = @(Get-Process PBIDesktop -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'flotation*' })
if ($desktop.Count -ne 1) { throw "Open flotation.pbip in one Power BI Desktop window first (found $($desktop.Count))." }
$engine = Get-CimInstance Win32_Process -Filter "Name='msmdsrv.exe' AND ParentProcessId=$($desktop[0].Id)"
$port = (Get-NetTCPConnection -OwningProcess $engine.ProcessId -State Listen | Select-Object -First 1).LocalPort
[void][Reflection.Assembly]::LoadFrom((Join-Path (Split-Path $desktop[0].Path) 'Microsoft.PowerBI.AdomdClient.dll'))
$connection = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$port"
$connection.Open()

function Invoke-Dax($query) {
    $command = $connection.CreateCommand()
    $command.CommandText = $query
    $table = New-Object Data.DataTable
    [void](New-Object Microsoft.AnalysisServices.AdomdClient.AdomdDataAdapter $command).Fill($table)
    , $table
}

$script:checked = 0
$script:failed = 0
function Test-Value($name, $dax, $expected) {
    $script:checked++
    # The CSV files hold three decimals.
    if ([math]::Abs([double]$dax - [double]::Parse($expected, $invariant)) -gt 0.00051) {
        $script:failed++
        "DIFFERENT $name : DAX $dax, report $expected"
    }
}

function Compare-Report($file, $keys, $columns) {
    $rows = @{}
    foreach ($r in (Invoke-Dax "EVALUATE SUMMARIZECOLUMNS ( $columns, `"mae`", [MAE], `"rmse`", [RMSE], `"r2`", [R2], `"gain`", 100 * [MAE reduction %] )").Rows) {
        $rows[(0..($keys.Count - 1) | ForEach-Object { if ($r[$_] -is [datetime]) { $r[$_].ToString('yyyy-MM') } else { "$($r[$_])" } }) -join '|'] = $r
    }
    foreach ($line in Import-Csv (Join-Path $reports $file)) {
        $key = ($keys | ForEach-Object { $line.$_ }) -join '|'
        if (-not $rows.ContainsKey($key)) { $script:failed++; "MISSING $file $key"; continue }
        Test-Value "$file $key MAE" $rows[$key]['[mae]'] $line.mae
        Test-Value "$file $key RMSE" $rows[$key]['[rmse]'] $line.rmse
        Test-Value "$file $key R2" $rows[$key]['[r2]'] $line.r2
        Test-Value "$file $key reduction" $rows[$key]['[gain]'] $line.mae_reduction_pct
    }
}

$model = 'dim_model[algorithm], dim_model[feature_set]'
$oneHour = 'TREATAS ( { 1 }, dim_model[lab_delay_h] )'
Compare-Report 'metrics_overall.csv' @('algorithm', 'feature_set') "$model, $oneHour"
Compare-Report 'metrics_by_month.csv' @('month', 'algorithm', 'feature_set') "dim_time[month_start], $model, $oneHour"
Compare-Report 'metrics_by_delay.csv' @('lab_delay_h', 'algorithm', 'feature_set') "dim_model[lab_delay_h], $model"

$quality = Get-Content (Join-Path $reports 'data_quality.json') -Raw | ConvertFrom-Json
$row = (Invoke-Dax 'EVALUATE CALCULATETABLE ( ROW ( "hours", [Lab hours], "share", [Measured lab hours %] ), dim_assay[assay] = "silica_conc" )').Rows[0]
Test-Value 'Lab hours' $row['[hours]'] "$($quality.hours_present)"
Test-Value 'Measured lab hours %' $row['[share]'] (($quality.silica_measured_hours / $quality.hours_present).ToString($invariant))

$connection.Close()
"$script:checked values compared, $script:failed different"
if ($script:failed) { exit 1 }
