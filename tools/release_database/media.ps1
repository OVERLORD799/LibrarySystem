#requires -Version 5.1
. (Join-Path $PSScriptRoot 'common.ps1')

function New-LibraryMediaDirectory([string]$Path,[switch]$Backup) {
    # A new, private directory. Do not grant the SQL Server service rights on the user's project or downloads.
    if (Test-Path -LiteralPath $Path) { throw 'Media directory already exists. Choose a new one.' }
    $parent = [IO.Path]::GetDirectoryName($Path)
    if (![IO.Directory]::Exists($parent) -or $Path -cnotmatch '^[A-Za-z]:\\') {
        throw 'Select an unused child of an existing local directory.'
    }
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true,$false)
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
    $access = if ($Backup) { 'ReadAndExecute,Write' } else { 'ReadAndExecute' }
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        'NT SERVICE\MSSQL$SQLEXPRESS',$access,'ContainerInherit,ObjectInherit','None','Allow'))
    $folder = [IO.DirectoryInfo]::new($Path)
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        [IO.FileSystemAclExtensions]::Create($folder,$acl)
    } else { $folder.Create($acl) }
    if (!$folder.Exists -or ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'A private media directory is required.'
    }
}

function Test-LibraryBackupMedia([Data.SqlClient.SqlConnection]$Db,[string]$Path) {
    $params = @{file=$Path}
    $headers = Invoke-LibrarySql $Db 'RESTORE HEADERONLY FROM DISK=@file;' $params -Table
    if ($headers.Rows.Count -ne 1) { throw 'A single complete SQL backup set is required.' }
    $h = $headers.Rows[0]
    if ($h.DatabaseName -cne 'LibrarySystem' -or $h.BackupType -ne 1 -or $h.Position -ne 1 -or
        !$h.IsCopyOnly -or !$h.HasBackupChecksums -or $h.IsDamaged -or $h.SoftwareVersionMajor -ne 16 -or
        $h.CompatibilityLevel -ne 160) { throw 'Unexpected source, backup type, version or media flags.' }
    "HEADERONLY PASS Database=$($h.DatabaseName) BackupType=$($h.BackupType) FULL Position=1 COPY_ONLY CHECKSUM"
    "SQL Server $($h.SoftwareVersionMajor).$($h.SoftwareVersionMinor).$($h.SoftwareVersionBuild) databaseVersion=$($h.DatabaseVersion) compatibility=$($h.CompatibilityLevel) backupBytes=$($h.BackupSize)"
    $files = Invoke-LibrarySql $Db 'RESTORE FILELISTONLY FROM DISK=@file WITH FILE=1;' $params -Table
    if ($files.Rows.Count -ne 2) { throw 'Expected one data and one log file.' }
    foreach ($row in $files.Rows) {
        if (!$row.IsPresent -or !(
            ($row.Type -ceq 'D' -and $row.LogicalName -ceq 'LibrarySystem') -or
            ($row.Type -ceq 'L' -and $row.LogicalName -ceq 'LibrarySystem_log'))) {
            throw 'Unexpected logical files.'
        }
        "FILELISTONLY $($row.LogicalName) type=$($row.Type) size=$($row.Size) bytes"
    }
    Invoke-LibrarySql $Db 'RESTORE VERIFYONLY FROM DISK=@file WITH FILE=1,CHECKSUM;' $params -Execute
    'RESTORE VERIFYONLY WITH CHECKSUM PASS'
}

function Compare-LibraryCourseDatabase([Data.SqlClient.SqlConnection]$Db) {
    $target = $Db.Database
    if ($target -ceq 'LibrarySystem') { throw 'Source and destination must be different.' }
    $schemaSql = Read-LibraryCourseSql 'schema.sql'
    $restored = Invoke-LibrarySql $Db $schemaSql
    $Db.ChangeDatabase('LibrarySystem')
    try {
        $source = Invoke-LibrarySql $Db $schemaSql
        if ($source -cne $restored) { throw 'Source and restored schema definitions differ.' }
        'Schema definitions match: columns, defaults, identity, keys, constraints, indexes, views and triggers.'
    } finally { $Db.ChangeDatabase($target) }

    # Both directions and all columns, including account version and credential fields. Only the verdict leaves SQL.
    foreach ($name in 'Accounts','BookCategories','BookCopies','Books','Loans','ReaderCategories','Readers') {
        Invoke-LibrarySql $Db @"
IF EXISTS (SELECT * FROM dbo.[$name] EXCEPT SELECT * FROM [LibrarySystem].dbo.[$name])
   OR EXISTS (SELECT * FROM [LibrarySystem].dbo.[$name] EXCEPT SELECT * FROM dbo.[$name])
    THROW 51521,'Source and restored table contents differ.',1;
"@ -Execute
        "Source/restored comparison PASS $name"
    }
}
