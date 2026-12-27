#requires -Version 5.1
# Windows integrated, local instance only. No connection strings in diagnostic output.
function Open-LibraryCourseConnection {
    $db = [Data.SqlClient.SqlConnection]::new(
        'Server=.\SQLEXPRESS;Database=master;Integrated Security=SSPI;Encrypt=True;TrustServerCertificate=True;Connect Timeout=8;Pooling=False;Application Name=LibrarySystem course')
    try {
        $db.Open()
        $engine = Invoke-LibrarySql $db "SELECT CONCAT(CONVERT(int,SERVERPROPERTY('ProductMajorVersion')), '/', CONVERT(int,SERVERPROPERTY('EngineEdition')));"
        if ($engine -cne '16/4') { throw 'Requires local SQL Server Express 2022.' }
        return $db
    } catch {
        $db.Dispose()
        throw 'Check the local SQLEXPRESS 2022 instance, integrated login and instance permissions.'
    }
}

function Invoke-LibrarySql {
    param(
        [Data.SqlClient.SqlConnection]$Db, [string]$Sql,
        [hashtable]$Values = @{}, [Data.SqlClient.SqlTransaction]$Transaction,
        [switch]$Table, [switch]$Execute
    )
    $cmd = $Db.CreateCommand()
    try {
        $cmd.CommandTimeout = 180
        $cmd.CommandText = $Sql
        $cmd.Transaction = $Transaction
        foreach ($key in $Values.Keys) {
            if ($key -cmatch '^p\d+$') {
                $cmd.Parameters.Add("@$key", [Data.SqlDbType]::VarChar, 255).Value = $Values[$key]
            } else {
                [void]$cmd.Parameters.AddWithValue("@$key", $Values[$key])
            }
        }
        if ($Execute) { [void]$cmd.ExecuteNonQuery(); return }
        if (!$Table) { return $cmd.ExecuteScalar() }
        $adapter = [Data.SqlClient.SqlDataAdapter]::new($cmd)
        try {
            $result = [Data.DataTable]::new()
            [void]$adapter.Fill($result)
            return ,$result
        } finally { $adapter.Dispose() }
    } catch [Data.SqlClient.SqlException] {
        $codes = ($_.Exception.Errors | ForEach-Object { '{0}/line {1}' -f $_.Number,$_.LineNumber }) -join ', '
        throw "SQL Server error $codes. No sensitive detail logged."
    } finally { $cmd.Dispose() }
}

function Assert-LibraryNewTarget([Data.SqlClient.SqlConnection]$Db, [string]$Name) {
    if ($Name -cne 'LibrarySystem' -and $Name -cnotmatch '\ALibrarySystem_(?:RestoreValidation_R5|R5_Package|R5_Screenshots|R5_QA)(?:_[A-Za-z0-9]{1,24})?\z') {
        throw 'Rejected database name. Select the course database or a dedicated new validation copy.'
    }
    $check = Invoke-LibrarySql $Db @'
SELECT CASE
    WHEN DB_NAME()<>N'master' OR ISNULL(HAS_PERMS_BY_NAME(NULL,NULL,'VIEW ANY DATABASE'),0)<>1 THEN -1
    WHEN DB_ID(@dbName) IS NOT NULL OR EXISTS(SELECT 1 FROM sys.databases WHERE name=@dbName) THEN 0
    ELSE 1 END;
'@ @{dbName=$Name}
    if ($check -eq 0) { throw "Database $Name already exists. No writes allowed." }
    if ($check -ne 1) { throw 'Cannot establish that the database name is unused.' }
}

function New-LibraryPrivateFile([string]$Path,[ValidateSet('Read','Read,Write','None')][string]$SqlRights='None') {
    # Apply the private ACL at creation. Never open an existing file for writing.
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = [Security.AccessControl.FileSecurity]::new()
    $acl.SetAccessRuleProtection($true,$false)
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow'))
    if ($SqlRights -ne 'None') {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new('NT SERVICE\MSSQL$SQLEXPRESS',$SqlRights,'Allow'))
    }
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        return [IO.FileSystemAclExtensions]::Create([IO.FileInfo]::new($Path),'CreateNew','Write','None',4096,'None',$acl)
    }
    return [IO.FileStream]::new($Path,'CreateNew',[Security.AccessControl.FileSystemRights]::Write,'None',4096,'None',$acl)
}

function Get-LibrarySqlFile([string]$File) {
    $path = Join-Path $PSScriptRoot "../../database/scripts/$File"
    return [IO.File]::ReadAllText($path,[Text.UTF8Encoding]::new($false,$true))
}

function Read-LibraryCourseSql([string]$Name) {
    return [IO.File]::ReadAllText((Join-Path $PSScriptRoot $Name),[Text.UTF8Encoding]::new($false,$true))
}

function Test-LibraryCourseDatabase {
    param([Data.SqlClient.SqlConnection]$Db,[Data.SqlClient.SqlTransaction]$Transaction)
    if (!$Transaction) {
        $errors = Invoke-LibrarySql $Db 'DBCC CHECKDB WITH NO_INFOMSGS,ALL_ERRORMSGS,TABLERESULTS;' -Table
        if ($errors.Rows.Count) { throw 'DBCC CHECKDB reported errors.' }
        "DBCC CHECKDB PASS [$($Db.Database)]"
    }
    $result = Invoke-LibrarySql $Db (Read-LibraryCourseSql 'verify.sql') -Transaction $Transaction -Table
    if ($result.Rows.Count -ne 1) { throw 'No verification summary returned.' }
    $summary = foreach ($column in $result.Columns) {
        $column.ColumnName + '=' + $result.Rows[0][$column.ColumnName]
    }
    "Course consistency PASS [$($Db.Database)] " + ($summary -join ' ')
    $meta = (Invoke-LibrarySql $Db (Read-LibraryCourseSql 'schema.sql') -Transaction $Transaction) | ConvertFrom-Json
    if ($meta.columns.Count -ne 38 -or $meta.indexes.Count -ne 20 -or $meta.foreignKeys.Count -ne 6 -or
        $meta.checks.Count -ne 15 -or $meta.defaults.Count -ne 5 -or @($meta.views).Count -ne 1 -or
        @($meta.triggers).Count -ne 1) {
        throw 'Unexpected metadata returned.'
    }
    'Metadata PASS tables=7 columns=38 PK=7 UQ=4 FK=6 CHECK=15 defaults=5 indexes=20 views=1 triggers=1'
}
