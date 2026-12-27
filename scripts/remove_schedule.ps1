param(
    [string[]]$TaskNames = @('Tiny Feet$ - Daily Short', 'ViralUrdu AI - Morning', 'ViralUrdu AI - Evening')
)
foreach ($name in $TaskNames) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Removed (if present): $name"
}
