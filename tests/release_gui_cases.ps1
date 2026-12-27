using namespace System.Windows.Automation
#requires -Version 7.0
# The GUI is the only writer. The independent SQL connection performs SELECTs only.
function Set-UiNumber($Window,[string]$Id,[int]$Number) {
    $spin=Get-UiObject $Window $Id Spinner
    $range=$spin.GetCurrentPattern([RangeValuePattern]::Pattern)
    $range.SetValue($Number)
    if ($range.Current.Value -ne $Number) {throw "Unexpected spin box value $Id"}
}
function Search-UiTable($Work,[string]$Term,[string]$Button) {
    Set-UiInput $Work searchText $Term
    Invoke-UiAction $Work $Button
    [void](Get-UiObject $Work refreshList)
    [void](Wait-UiCell $Work $Term)
    Wait-UiLabel $Work rowCount '^共 1 条$'
}
function Test-UiStock([int]$Available,[int]$Active,[int]$Returned,[int]$Cancelled) {
    $query=@'
SELECT CONCAT(v.TotalCopies, '/', v.AvailableCopies, '/',
   (SELECT COUNT(*) FROM dbo.BookCopies c WHERE c.BookID=b.BookID AND IsBorrowed=1), '/',
   (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=r.ReaderID AND LoanStatus='BORROWED'), '/',
   (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=r.ReaderID AND LoanStatus='RETURNED'), '/',
   (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=r.ReaderID AND LoanStatus='CANCELLED'))
FROM dbo.Books b JOIN dbo.BookInventory v ON b.BookID=v.BookID
 CROSS JOIN dbo.Readers r WHERE b.Title=? AND r.ReaderNumber=?
'@
    $observed=Get-UiScalar $query @($title,$number)
    if ($observed -cne "2/$Available/$Active/$Active/$Returned/$Cancelled") {throw "Inventory/loans differ $observed"}
    $wrong=Get-UiScalar @'
SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.Readers r ON l.ReaderID=r.ReaderID
 JOIN dbo.BookCopies c ON c.CopyID=l.CopyID JOIN dbo.Books b ON c.BookID=b.BookID
 WHERE r.ReaderNumber=? AND (b.Title<>? OR l.ReaderCategorySnapshot<>? OR l.BorrowPeriodDaysSnapshot<>21
 OR l.DueAt<>DATEADD(day,21,l.BorrowedAt) OR (l.LoanStatus='BORROWED' AND c.IsBorrowed<>1)
 OR (l.LoanStatus='CANCELLED' AND DATEDIFF_BIG(millisecond,l.BorrowedAt,l.CancelledAt) NOT BETWEEN 0 AND 600000))
'@ @($number,$title,$group)
    if ($wrong -ne 0) {throw 'Unexpected copy, deadline or snapshot'}
    if ((Get-UiScalar "SELECT COUNT(*) FROM dbo.BookCopies c WHERE CONVERT(int,IsBorrowed)<>(SELECT COUNT(*) FROM dbo.Loans l WHERE c.CopyID=l.CopyID AND LoanStatus='BORROWED')") -ne 0) {throw 'Stock mismatch'}
    Write-Output "PASS SQL total/available/occupied/active/returned/cancelled=$observed, original copy, term=21 and category snapshot"
}
function Test-UiHistory($Work,[switch]$Admin) {
    $both=[AndCondition]::new(
        [PropertyCondition]::new([AutomationElement]::NameProperty,$title),
        [PropertyCondition]::new([AutomationElement]::ControlTypeProperty,[ControlType]::DataItem))
    [void](Wait-UiCell $Work $title)
    $entries=$Work.FindAll([TreeScope]::Descendants,$both)
    if ($entries.Count -ne 2) {throw 'Two history entries expected'}
    $grid=(Get-UiObject $Work records Table).GetCurrentPattern([GridPattern]::Pattern)
    $states=foreach ($entry in $entries) {
        $i=$entry.GetCurrentPattern([GridItemPattern]::Pattern).Current.Row
        if ($grid.GetItem($i,2).Current.Name -cne $category -or
            $grid.GetItem($i,3).Current.Name -cne $group -or
            $grid.GetItem($i,4).Current.Name -cne '21 天' -or
            ($Admin -and $grid.GetItem($i,1).Current.Name -cne '温书宁')) {throw 'Wrong history association'}
        $grid.GetItem($i,7).Current.Name
    }
    if ('已归还' -notin $states -or '已撤销' -notin $states) {throw 'Missing final state'}
    if ($Admin) {
        foreach ($action in 'cancelLoan','returnLoan','borrowBook') {
            if (Find-UiObject $Work $action Button) {throw 'Admin write action exists'}
        }
    }
    Write-Output "PASS UI history two terminal rows, reader, book category, loan snapshots, read-only admin=$([bool]$Admin)"
}
function Test-UiWorkflow {
    $code=if ($Prefix) { $Prefix } else { [string](Get-Random -Minimum 100000 -Maximum 999999) }
    if ($code -cnotmatch '^\d{6}$') {throw 'Six digits required'}
    $category="乡土文学$code"
    $title="边城·$code"
    $number="00$code"
    $group="研修班$code"
    $privateInput=[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    Write-Output "Scenario prefix $code"
    if ((Get-UiScalar 'SELECT COUNT(*) FROM dbo.Books WHERE Title=?' @($title)) -ne 0 -or
        (Get-UiScalar 'SELECT COUNT(*) FROM dbo.Accounts WHERE LoginName=?' @($number)) -ne 0) {throw 'Use a new scenario identifier'}
    $before=$client.Id
    Invoke-UiLauncher
    Invoke-UiLauncher -Stop -Expected 10
    if ((Get-UiProcess $executable).Id -ne $before -or (Get-UiProcess $serverExe).Id -ne $server.Id) {throw 'Duplicate launch or unsafe stop'}
    Write-Output 'PASS duplicate start preserved both processes, refused stop while GUI open'
    $work=Open-UiAccount librarian $accounts['librarian'].GetNetworkCredential().Password
    Open-UiPage $work 1 图书类别管理
    Invoke-UiAction $work addBookCategory
    $form=Wait-UiWindow 新增图书类别
    Invoke-UiAction $form saveBookForm
    Wait-UiLabel $form bookMessage '请填写类别名称'
    Save-UiCapture $form missing_category
    Set-UiInput $form categoryName $category
    Close-UiDialog $form saveBookForm
    Search-UiTable $work $category searchButton
    Open-UiPage $work 2 图书管理
    Invoke-UiAction $work addBook
    $form=Wait-UiWindow 新增图书
    Set-UiInput $form bookTitle $title
    Set-UiInput $form bookAuthor 沈从文
    [void](Get-UiObject $form saveBookForm)
    Select-UiOption $form bookCategory $category
    Set-UiNumber $form initialQuantity 0
    Save-UiCapture $form new_book
    Close-UiDialog $form saveBookForm
    Search-UiTable $work $title searchButton
    [void](Wait-UiCell $work $category)
    Select-UiCell $work $title
    Invoke-UiAction $work manageCopies
    $copies=Wait-UiWindow 馆藏副本管理
    Wait-UiLabel $copies rowCount '^共 0 条$'
    Invoke-UiAction $copies addCopies
    $form=Wait-UiWindow 新增馆藏副本
    Set-UiNumber $form quantity 2
    Set-UiInput $form shelfLocation '三楼 B 区 07 架'
    Invoke-UiAction $form previewBatch
    [void](Get-UiObject $form commitBatch)
    $stockSql="SELECT CONCAT(i.TotalCopies,'/',i.AvailableCopies) FROM dbo.BookInventory i JOIN dbo.Books b ON i.BookID=b.BookID WHERE b.Title=?"
    if ((Get-UiScalar $stockSql @($title)) -cne '0/0') {throw 'Preview changed stock'}
    Save-UiCapture $form preview_quantity
    Close-UiDialog $form commitBatch
    Wait-UiLabel $copies rowCount '^共 2 条$'
    if ((Get-UiScalar $stockSql @($title)) -cne '2/2') {throw 'Missing physical copies'}
    Close-UiDialog $copies
    Write-Output 'PASS GUI category, book dropdown, zero inventory, batch preview 0/0 then actual commit 2/2'
    Open-UiPage $work 3 读者类别管理
    Invoke-UiAction $work addReaderCategory
    $form=Wait-UiWindow '图书管理系统 · 读者类别'
    Set-UiInput $form categoryName $group
    Set-UiNumber $form maxBorrowCount 2
    Set-UiNumber $form borrowPeriodDays 21
    Close-UiDialog $form readerSave
    [void](Wait-UiCell $work $group)
    Open-UiPage $work 4 读者管理
    Invoke-UiAction $work addReader
    $form=Wait-UiWindow '图书管理系统 · 读者'
    Set-UiInput $form readerNumber $number
    Set-UiInput $form displayName 温书宁
    Select-UiOption $form readerCategory $group
    Save-UiCapture $form new_reader
    Set-UiInput $form initialPassword $privateInput -Private
    Close-UiDialog $form readerSave
    Search-UiTable $work $number readerSearch
    [void](Wait-UiCell $work $group)
    if ((Get-UiScalar @'
SELECT COUNT(*) FROM dbo.Accounts a JOIN dbo.Readers r ON a.ReaderID=r.ReaderID
 JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
 WHERE a.LoginName=r.ReaderNumber AND a.IsEnabled=1 AND r.IsActive=1 AND a.RoleCode='READER'
 AND a.LoginName=? AND c.CategoryName=? AND c.MaxBorrowCount=2 AND c.BorrowPeriodDays=21
 AND CHARINDEX('argon2id',a.PasswordHash)=2
'@ @($number,$group)) -ne 1) {throw 'Reader, rule or account incorrect'}
    Write-Output 'PASS GUI reader role, synchronized enrollment, leading zeroes, rule 2/21 and SQL binding'
    Disconnect-UiAccount $work
    $work=Open-UiAccount $number $privateInput
    $privateInput=$null
    Test-UiStock 2 0 0 0
    foreach ($cycle in 0,1) {
        Open-UiPage $work 1 图书查询与借阅
        Search-UiTable $work $title searchLoans
        [void](Wait-UiCell $work '2 / 2')
        [void](Wait-UiCell $work $category)
        Select-UiCell $work $title
        Invoke-UiAction $work borrowBook
        $form=Wait-UiWindow 确认借阅
        if (!$cycle) {Save-UiCapture $form borrow}
        Close-UiDialog $form loanConfirm
        Wait-UiLabel $work listNotice '借阅成功'
        [void](Wait-UiCell $work '1 / 2')
        Test-UiStock 1 1 $cycle 0
        Open-UiPage $work 2 当前借阅
        Wait-UiLabel $work rowCount '^共 1 条$'
        [void](Wait-UiCell $work '21 天')
        Select-UiCell $work $title
        if (!$cycle) {
            Invoke-UiAction $work returnLoan
            $form=Wait-UiWindow 确认归还
            Save-UiCapture $form return
            Close-UiDialog $form loanConfirm
            Wait-UiLabel $work listNotice '归还成功'
        } else {
            Invoke-UiAction $work cancelLoan
            $form=Wait-UiWindow 确认撤销误借
            Save-UiCapture $form cancel
            Close-UiDialog $form loanConfirm
            Wait-UiLabel $work listNotice '已撤销误借'
        }
        Wait-UiLabel $work rowCount '^共 0 条$'
        Test-UiStock 2 0 1 $cycle
    }
    Open-UiPage $work 3 历史借阅
    Test-UiHistory $work
    Save-UiCapture $work finished
    Disconnect-UiAccount $work
    $work=Open-UiAccount librarian $accounts['librarian'].GetNetworkCredential().Password
    Open-UiPage $work 5 '借阅记录查询（只读）'
    Test-UiHistory $work -Admin
    Save-UiCapture $work admin_confirm
    Disconnect-UiAccount $work
    $previous=$server.StartTime.ToUniversalTime().Ticks
    Stop-UiPackage
    Start-UiPackage
    if ($server.StartTime.ToUniversalTime().Ticks -le $previous) {throw 'Expected fresh server'}
    $work=Open-UiAccount librarian $accounts['librarian'].GetNetworkCredential().Password
    Open-UiPage $work 5 '借阅记录查询（只读）'
    Test-UiHistory $work -Admin
    Test-UiStock 2 0 1 1
    Disconnect-UiAccount $work
    Write-Output 'PASS complete 17-step GUI scenario with post-restart UI and SQL verification'
}
