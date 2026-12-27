#requires -Version 5.1
# One-shot writes only on an untouched, independently restored validation copy.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ServerExe,
    [Parameter(Mandatory)][string]$CredentialFile,
    [Parameter(Mandatory)][ValidatePattern('\ALibrarySystem_RestoreValidation_R5(?:_[A-Za-z0-9]{1,24})?\z')][string]$Database
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'credentials.ps1')
Add-Type -AssemblyName System.Net.Http

function Start-LibraryValidationServer {
    $info = [Diagnostics.ProcessStartInfo]::new($binary,('--config "' + $configPath + '"'))
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $proc = [Diagnostics.Process]::Start($info)
    try {
        $line = $proc.StandardOutput.ReadLineAsync()
        if (!$line.Wait(15000) -or $proc.HasExited -or $line.Result -cne "Listening on $baseUrl/api/health") {
            throw 'Our server did not own the loopback socket.'
        }
        return $proc
    } catch {
        Stop-LibraryValidationServer $proc
        throw
    }
}

function Stop-LibraryValidationServer([Diagnostics.Process]$Proc) {
    try {
        if (!$Proc.HasExited) { $Proc.Kill() }
        if (!$Proc.WaitForExit(5000)) { throw 'Our validation process did not exit.' }
    } finally { $Proc.Dispose() }
}

function Invoke-LibraryValidationRequest {
    param([string]$Method,[string]$Path,[int]$Expected,[string]$Key,[hashtable]$Body,[string]$Code)
    if ($server.HasExited) { throw 'The owned validation server stopped.' }
    $request = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::new($Method),"$baseUrl/api/$Path")
    $reply = $null
    try {
        if ($Key) { $request.Headers.Authorization = [Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$Key) }
        if ($Body) {
            $request.Content = [Net.Http.StringContent]::new(($Body | ConvertTo-Json -Compress),[Text.Encoding]::UTF8,'application/json')
        }
        $reply = $client.SendAsync($request).GetAwaiter().GetResult()
        if ([int]$reply.StatusCode -ne $Expected -or $reply.Content.Headers.ContentType.MediaType -cne 'application/json') {
            throw "$Method $Path expected $Expected, got $([int]$reply.StatusCode)"
        }
        $data = $reply.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json
        if ($Code -and $data.error.code -cne $Code) { throw "Expected $Code on $Path" }
        return $data
    } finally {
        if ($reply) { $reply.Dispose() }
        $request.Dispose()
    }
}

function Connect-LibraryValidationAccount([string]$Login,[string]$Role) {
    $body = @{loginName=$Login}
    $body.Add('password',$accounts[$Login].GetNetworkCredential().Password)
    try {
        $data = Invoke-LibraryValidationRequest 'POST' 'auth/login' 200 -Body $body
        if (!$data.accessToken -or $data.role -cne $Role) { throw 'Unexpected login response.' }
        return $data.accessToken
    } finally { $body.Clear() }
}

function Disconnect-LibraryValidationAccount([string]$Key) {
    if (!(Invoke-LibraryValidationRequest 'POST' 'auth/logout' 200 $Key).ok) { throw 'Logout failed.' }
    $null = Invoke-LibraryValidationRequest 'GET' 'books/1' 401 $Key -Code 'UNAUTHENTICATED'
}

function Assert-LibraryLoan([object]$Loan,[string]$State,[int]$Available) {
    if ($Loan.status -cne $State -or $Loan.readerNumber -cne '20260001' -or $Loan.bookId -ne 1 -or
        $Loan.borrowPeriodDaysSnapshot -ne 30 -or !$Loan.readerCategorySnapshot -or
        ($State -ceq 'RETURNED' -and !$Loan.returnedAt) -or ($State -ceq 'CANCELLED' -and !$Loan.cancelledAt)) {
        throw "Unexpected loan response for $State"
    }
    $count = Invoke-LibrarySql $db @'
SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
    JOIN dbo.ReaderCategories rc ON rc.ReaderCategoryID=r.ReaderCategoryID
    JOIN dbo.BookCopies c ON c.CopyID=l.CopyID JOIN dbo.BookInventory i ON i.BookID=c.BookID
WHERE l.LoanID=@loan AND c.CopyID=@copy AND c.BookID=1 AND r.ReaderNumber=N'20260001'
    AND l.LoanStatus=@state AND l.BorrowPeriodDaysSnapshot=30 AND l.ReaderCategorySnapshot=rc.CategoryName
    AND l.DueAt=DATEADD(day,30,l.BorrowedAt) AND c.IsBorrowed=IIF(l.LoanStatus='BORROWED',1,0)
    AND i.AvailableCopies=@available AND i.TotalCopies=3;
'@ @{loan=[int]$Loan.loanId;copy=[int]$Loan.copyId;state=$State;available=$Available}
    if ($count -ne 1 -or (Invoke-LibraryValidationRequest 'GET' 'books/1' 200 $reader).availableCopies -ne $Available) {
        throw "Stored terms, loan status or availability mismatch for $State"
    }
    "HTTP + SQL PASS loan=$($Loan.loanId) copy=$($Loan.copyId) status=$State available=$Available/3 term=30 days"
}

$binary = (Resolve-Path -LiteralPath $ServerExe).Path
$accounts = Get-LibraryDemoAccounts -CredentialFile $CredentialFile
$db = Open-LibraryCourseConnection
$handler = [Net.Http.HttpClientHandler]::new()
$handler.UseProxy = $false
$handler.AllowAutoRedirect = $false
$client = [Net.Http.HttpClient]::new($handler)
$client.Timeout = [timespan]::FromSeconds(15)
$server = $null
try {
    $db.ChangeDatabase($Database)
    $trusted = Invoke-LibrarySql $db @'
SELECT COUNT(*) FROM msdb.dbo.restorehistory r JOIN msdb.dbo.backupset b ON b.backup_set_id=r.backup_set_id
WHERE r.destination_database_name=DB_NAME() AND b.database_name=N'LibrarySystem'
    AND r.restore_type='D' AND b.is_copy_only=1 AND b.has_backup_checksums=1 AND r.recovery=1;
'@
    if ($trusted -ne 1 -or (Invoke-LibrarySql $db 'SELECT DB_NAME();') -cne $Database) {
        throw 'Expected an independent restore of the course backup.'
    }
    Test-LibraryCourseDatabase $db
    "Release server SHA256=$((Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash)"
    $socket = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $socket.Start()
    try { $port = $socket.LocalEndpoint.Port } finally { $socket.Stop() }
    $baseUrl = "http://127.0.0.1:$port"
    $folder = Join-Path $PSScriptRoot ('../../build/r5/http_'+[guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($folder)
    $configPath = [IO.Path]::GetFullPath((Join-Path $folder 'server.local.json'))
    $settings = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../../config/server.example.json') -Raw -Encoding utf8 | ConvertFrom-Json
    if ($settings.database.server -cne '.\SQLEXPRESS') { throw 'Only a local server is allowed.' }
    $settings.http.port = $port
    $settings.database.name = $Database
    [IO.File]::WriteAllText($configPath,($settings | ConvertTo-Json),[Text.UTF8Encoding]::new($false))
    $server = Start-LibraryValidationServer
    if ((Invoke-LibraryValidationRequest 'GET' 'health' 200).database -cne 'up') { throw 'Database health failed.' }
    "Local server and database health PASS $baseUrl"

    $admin = Connect-LibraryValidationAccount 'librarian' 'ADMIN'
    $active = Invoke-LibraryValidationRequest 'GET' 'admin/loans?status=BORROWED' 200 $admin
    if ($active.total -ne 6 -or @($active.items | Where-Object isOverdue).Count -lt 1) { throw 'Expected an overdue loan.' }
    $book = Invoke-LibraryValidationRequest 'GET' 'books/1' 200 $admin
    $inputBook = @{title=($book.title+' R5');author=$book.author;bookCategoryId=$book.bookCategoryId;publisher=$null;isbn=$null}
    $created = Invoke-LibraryValidationRequest 'POST' 'books' 201 $admin $inputBook
    if ($created.bookId -le 24 -or $created.title -cne $inputBook.title) { throw 'Unexpected created book.' }
    $item = 'books/'+$created.bookId
    $inputBook.title += ' revised'
    $edited = Invoke-LibraryValidationRequest 'PUT' $item 200 $admin $inputBook
    if ($edited.title -cne $inputBook.title -or
        (Invoke-LibrarySql $db 'SELECT Title FROM dbo.Books WHERE BookID=@id;' @{id=[int]$created.bookId}) -cne $inputBook.title) {
        throw 'Book maintenance did not persist.'
    }
    if (!(Invoke-LibraryValidationRequest 'DELETE' $item 200 $admin).ok) { throw 'Delete failed.' }
    $null = Invoke-LibraryValidationRequest 'GET' $item 404 $admin -Code 'NOT_FOUND'
    if ((Invoke-LibrarySql $db 'SELECT COUNT(*) FROM dbo.Books;') -ne 24) { throw 'Book count not restored.' }
    Disconnect-LibraryValidationAccount $admin
    'PASS librarian login, active and overdue loans, book creation/update/read/delete, SQL, logout and rejection of old session'

    $full = Connect-LibraryValidationAccount '20260002' 'READER'
    if ((Invoke-LibraryValidationRequest 'GET' 'loans?status=BORROWED' 200 $full).total -ne 3) { throw 'Unexpected reader quota.' }
    $null = Invoke-LibraryValidationRequest 'POST' 'loans' 409 $full @{bookId=1} 'BORROW_LIMIT_REACHED'
    Disconnect-LibraryValidationAccount $full
    'PASS 20260002 login, 3 active, quota refusal 409 and logout'

    $reader = Connect-LibraryValidationAccount '20260001' 'READER'
    $null = Invoke-LibraryValidationRequest 'GET' 'admin/loans' 403 $reader -Code 'FORBIDDEN'
    $null = Invoke-LibraryValidationRequest 'POST' 'loans' 409 $reader @{bookId=2} 'NO_AVAILABLE_COPY'
    $search = Invoke-LibraryValidationRequest 'GET' ('books?keyword='+[Uri]::EscapeDataString($book.title)) 200 $reader
    if ($search.total -ne 1 -or $search.items[0].availableCopies -ne 3 -or $search.items[0].title -cne $book.title) {
        throw 'Unicode catalog search failed.'
    }
    'PASS 20260001 login, role isolation 403, no-available-copy 409 and Chinese title search'
    $first = Invoke-LibraryValidationRequest 'POST' 'loans' 201 $reader @{bookId=1}
    Assert-LibraryLoan $first 'BORROWED' 2
    $returned = Invoke-LibraryValidationRequest 'POST' ("loans/"+$first.loanId+"/return") 200 $reader
    Assert-LibraryLoan $returned 'RETURNED' 3
    $null = Invoke-LibraryValidationRequest 'POST' ("loans/"+$first.loanId+"/return") 409 $reader -Code 'LOAN_NOT_ACTIVE'
    $second = Invoke-LibraryValidationRequest 'POST' 'loans' 201 $reader @{bookId=1}
    Assert-LibraryLoan $second 'BORROWED' 2
    $cancelled = Invoke-LibraryValidationRequest 'DELETE' ("loans/"+$second.loanId) 200 $reader
    Assert-LibraryLoan $cancelled 'CANCELLED' 3
    $history = Invoke-LibraryValidationRequest 'GET' 'loans?includeCancelled=true' 200 $reader
    if ($history.total -ne 5 -or (Invoke-LibraryValidationRequest 'GET' 'loans' 200 $reader).total -ne 3) {
        throw 'History visibility mismatch.'
    }
    Disconnect-LibraryValidationAccount $reader
    'PASS duplicate return rejected, cancelled history retained, current reader logged out'

    Stop-LibraryValidationServer $server
    $server = $null
    $server = Start-LibraryValidationServer
    $admin = Connect-LibraryValidationAccount 'librarian' 'ADMIN'
    foreach ($loan in $returned,$cancelled) {
        $stored = Invoke-LibraryValidationRequest 'GET' ('admin/loans/'+$loan.loanId) 200 $admin
        if ($stored.status -cne $loan.status -or $stored.copyId -ne $loan.copyId) { throw 'History lost on restart.' }
    }
    Disconnect-LibraryValidationAccount $admin
    Invoke-LibrarySql $db @'
IF (SELECT COUNT(*) FROM dbo.Loans)<>15 OR (SELECT SUM(AvailableCopies) FROM dbo.BookInventory)<>50
   OR EXISTS (SELECT 1 FROM dbo.BookCopies c LEFT JOIN dbo.Loans l ON c.CopyID=l.CopyID AND l.LoanStatus='BORROWED'
              WHERE c.IsBorrowed<>IIF(l.LoanID IS NULL,0,1))
   THROW 51531,'Unexpected final inventory.',1;
'@ -Execute
    if ((Invoke-LibrarySql $db 'DBCC CHECKDB WITH NO_INFOMSGS,ALL_ERRORMSGS,TABLERESULTS;' -Table).Rows.Count) {
        throw 'DBCC CHECKDB detected an issue after HTTP tests.'
    }
    'PASS restart, admin historical query, 15 loans, 50 available, all copies reconciled and DBCC CHECKDB'
    $db.ChangeDatabase('LibrarySystem')
    Test-LibraryCourseDatabase $db
} finally {
    if ($server) { Stop-LibraryValidationServer $server }
    $client.Dispose()
    $db.Dispose()
    foreach ($account in $accounts.Values) { $account.Password.Dispose() }
}
