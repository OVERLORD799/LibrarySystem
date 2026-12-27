#requires -Version 7.0
# Ordered black-box cases. No API return value is trusted to prove a database change on its own.
$health=Invoke-Call GET health ''
Assert-Case ($health.database -ceq 'up' -and $health.status -ceq 'ok') 'Service not ready'
$before=Read-Scalar "SELECT COUNT(*) FROM dbo.Readers"
Assert-Case ($before -ge 10) 'Restore seed missing'
Assert-Stock
[void](Invoke-Call GET books '' $null 401 UNAUTHENTICATED)
Get-Login librarian (New-RandomInput) REJECT
$admin=Get-Login librarian $seedUsers['librarian'].GetNetworkCredential().Password ADMIN
$student=Get-Login '20260001' $seedUsers['20260001'].GetNetworkCredential().Password
$full=Get-Login '20260002' $seedUsers['20260002'].GetNetworkCredential().Password
[void](Invoke-Call POST auth/logout $student)
[void](Invoke-Call GET books $student $null 401 UNAUTHENTICATED)
[void](Invoke-Call POST auth/logout $student $null 401 UNAUTHENTICATED)
$student=Get-Login '20260001' $seedUsers['20260001'].GetNetworkCredential().Password
Confirm-Case QA-B01 'ready, anonymous and bad password rejected; three accounts across two roles, fixed 2h expiry, logout and replay rejection'
$all=Invoke-Call GET 'admin/loans?pageSize=100' $admin
Assert-Case ($all.total -ge 13 -and @($all.items | Where-Object isOverdue -eq $true).Count -ge 1) 'Missing overdue or history'
$mine=Invoke-Call GET 'loans?status=BORROWED' $full
Assert-Case ($mine.total -eq 3 -and $mine.items[0].readerNumber -ceq '20260002') 'Unexpected full reader history'
$foreign=[int]$mine.items[0].loanId
[void](Invoke-Call GET readers $student $null 403 FORBIDDEN)
[void](Invoke-Call POST books $student @{} 403 FORBIDDEN)
[void](Invoke-Call GET admin/loans $student $null 403 FORBIDDEN)
[void](Invoke-Call GET "loans/$foreign" $student $null 404 NOT_FOUND)
[void](Invoke-Call DELETE "loans/$foreign" $student $null 404 NOT_FOUND)
[void](Invoke-Call POST "loans/$foreign/return" $student $null 404 NOT_FOUND)
[void](Invoke-Call GET 'loans?readerId=2' $student $null 400 INVALID_ARGUMENT)
[void](Invoke-Call POST loans $student @{bookId=1;copyId=1} 400 INVALID_ARGUMENT)
[void](Invoke-Call POST loans $admin @{bookId=1} 403 FORBIDDEN)
[void](Invoke-Call POST "loans/$foreign/return" $admin $null 403 FORBIDDEN)
[void](Invoke-Call DELETE "loans/$foreign" $admin $null 403 FORBIDDEN)
[void](Invoke-Call POST loans $full @{bookId=1} 409 BORROW_LIMIT_REACHED)
[void](Invoke-Call POST loans $student @{bookId=2} 409 NO_AVAILABLE_COPY)
Assert-Case ((Read-Scalar 'SELECT LoanStatus FROM dbo.Loans WHERE LoanID=?' @($foreign)) -ceq 'BORROWED') 'Foreign record changed'
Assert-Stock
Confirm-Case QA-B02 'foreign 404, wrong role 403, identity injection 400, quota/stock 409; original loan remains BORROWED'
$filters=Invoke-Call GET 'books?page=2&pageSize=3&availableOnly=true' $student
Assert-Case ($filters.page -eq 2 -and $filters.items.Count -eq 3 -and
    @($filters.items|Where-Object {$_.availableCopies -lt 1 -or !$_.categoryName}).Count -eq 0) 'Catalog page or stock filter'
Assert-Case ($filters.total -eq (Read-Scalar 'SELECT COUNT(*) FROM dbo.BookInventory WHERE AvailableCopies>0')) 'Available count'
$last=Invoke-Call GET 'books?page=2147483647&pageSize=100' $student
Assert-Case ($last.items.Count -eq 0 -and $last.total -eq (Read-Scalar 'SELECT COUNT(*) FROM dbo.Books')) 'Empty page total'
Confirm-Case QA-C01 'reader page 2, category names, SQL available-only totals and far page with preserved total'

$bookGroup="专题-$runId"
[void](Invoke-Call POST book-categories $admin @{categoryName='  '} 400 INVALID_ARGUMENT)
$bc=(Invoke-Call POST book-categories $admin @{categoryName="临时-$runId"} 201).bookCategoryId
$category=Invoke-Call PUT "book-categories/$bc" $admin @{categoryName=$bookGroup}
Assert-Case ($category.categoryName -ceq $bookGroup) 'Category update'
[void](Invoke-Call POST book-categories $admin @{categoryName=$bookGroup} 409 DUPLICATE)
Assert-Case ((Invoke-Call GET "book-categories/$bc" $student).categoryName -ceq $bookGroup) 'Category catalog visibility'
$categoryMatches=Invoke-Call GET "book-categories?keyword=$runId" $student
Assert-Case ($categoryMatches.total -eq 1 -and $categoryMatches.items[0].bookCategoryId -eq $bc) 'Category search'
$item=New-BookPayload "初稿-$runId" $bc
$item.isbn='   '
$book=(Invoke-Call POST books $admin $item 201).bookId
$item.title="修订-$runId"
$item.author="林冰"
$updated=Invoke-Call PUT "books/$book" $admin $item
Assert-Case ($null -eq $updated.isbn -and $updated.totalCopies -eq 0 -and $updated.categoryName -ceq $bookGroup) 'Book normalization'
$dup=$item.Clone()
$dup.isbn='9787020110247'
[void](Invoke-Call POST books $admin $dup 409 DUPLICATE)
[void](Invoke-Call DELETE "book-categories/$bc" $admin $null 409 IN_USE)
$found=Invoke-Call GET "books?bookCategoryId=$bc&keyword=$runId" $student
Assert-Case ($found.total -eq 1 -and $found.items[0].title -ceq $item.title -and
    $found.items[0].categoryName -ceq $bookGroup -and $found.items[0].author -ceq '林冰') 'Book list labels'
Assert-Case ((Read-Scalar 'SELECT COUNT(*) FROM dbo.Books WHERE BookCategoryID=? AND ISBN IS NULL' @($bc)) -eq 1) 'Partial book failure'
Confirm-Case QA-C02 "book category=$bc and book=$book created, updated, listed and protected, duplicate ISBN blocked"

$newCopy=Invoke-Call POST "books/$book/copies" $admin @{quantity=1;shelfLocation='东区 A'} 201
$copyId=$newCopy.copies[0].copyId
[void](Invoke-Call PUT "copies/$copyId" $admin @{shelfLocation='西区';isBorrowed=$true} 400 INVALID_ARGUMENT)
$moved=Invoke-Call PUT "copies/$copyId" $admin @{shelfLocation='西区 B'}
Assert-Case ($moved.shelfLocation -ceq '西区 B' -and !$moved.isBorrowed) 'Copy move'
Assert-Case ((Invoke-Call GET "copies/$copyId" $admin).shelfLocation -ceq '西区 B') 'Copy detail'
$copies=Invoke-Call GET "books/$book/copies?isBorrowed=false" $admin
Assert-Case ($copies.total -eq 1 -and $copies.items[0].copyId -eq $copyId) 'Copy listing'
[void](Invoke-Call DELETE "books/$book" $admin $null 409 IN_USE)
[void](Invoke-Call DELETE "copies/$copyId" $admin)
[void](Invoke-Call GET "copies/$copyId" $admin $null 404 NOT_FOUND)
[void](Invoke-Call DELETE "books/$book" $admin)
[void](Invoke-Call GET "books/$book" $student $null 404 NOT_FOUND)
[void](Invoke-Call DELETE "book-categories/$bc" $admin)
[void](Invoke-Call GET "book-categories/$bc" $student $null 404 NOT_FOUND)
Assert-Case ((Read-Scalar "SELECT (SELECT COUNT(*) FROM dbo.BookCopies WHERE CopyID=?)+(SELECT COUNT(*) FROM dbo.Books WHERE BookID=?)+(SELECT COUNT(*) FROM dbo.BookCategories WHERE BookCategoryID=?)" @($copyId,$book,$bc)) -eq 0) 'Deletion persistence'
Confirm-Case QA-C03 "copy=$copyId listed, moved and deleted; related book and category removed in order; SQL all absent"

$rules=@{categoryName="认证-$runId";maxBorrowCount=1;borrowPeriodDays=10}
foreach ($bad in 0,-1,1.5,32768) {
    $badRule=$rules.Clone()
    $badRule.maxBorrowCount=$bad
    [void](Invoke-Call POST reader-categories $admin $badRule 400 INVALID_ARGUMENT)
}
$rc=(Invoke-Call POST reader-categories $admin $rules 201).readerCategoryId
$rules.borrowPeriodDays=32767
$rules.categoryName="新规-$runId"
[void](Invoke-Call PUT "reader-categories/$rc" $admin $rules)
[void](Invoke-Call POST reader-categories $admin $rules 409 DUPLICATE)
Assert-Case ((Invoke-Call GET "reader-categories/$rc" $admin).borrowPeriodDays -eq 32767) 'Reader category boundary'
$rGroup=Invoke-Call GET "reader-categories?keyword=$runId" $admin
Assert-Case ($rGroup.total -eq 1 -and $rGroup.items[0].categoryName -ceq $rules.categoryName) 'Reader category list'
$first="00$runId"
$second="01$runId"
$field=New-ReaderPayload $first $rc '谢安'
$privateInput=New-RandomInput
$enroll=New-Enrollment $field $privateInput
$forged=$enroll.Clone()
$forged.role='ADMIN'
[void](Invoke-Call POST readers $admin $forged 400 INVALID_ARGUMENT)
Assert-Case ((Get-BindingCount $first) -eq 0) 'Forged account created'
$new=Invoke-Call POST readers $admin $enroll 201
$rid=$new.readerId
Assert-Case ($new.readerNumber -ceq $first -and $new.loginName -ceq $first -and $new.currentReaderCategoryName -ceq $rules.categoryName) 'Enrollment identity'
[void](Invoke-Call POST readers $admin $enroll 409 DUPLICATE)
$userA=Get-Login $first $privateInput
$userB=Get-Login $first $privateInput
$conflict=New-ReaderPayload librarian $rc '冲突'
[void](Invoke-Call PUT "readers/$rid" $admin $conflict 409 DUPLICATE_LOGIN_NAME)
Assert-Case ((Invoke-Call GET "readers/$rid" $admin).readerNumber -ceq $first) 'Conflict changed profile'
[void](Invoke-Call GET loans $userA)
$field.readerNumber=$second
$field.displayName='谢明安'
$renamed=Invoke-Call PUT "readers/$rid" $admin $field
Assert-Case ($renamed.loginName -ceq $second -and $renamed.readerId -eq $rid) 'Reader identity changed'
[void](Invoke-Call GET loans $userA $null 401 UNAUTHENTICATED)
[void](Invoke-Call GET loans $userB $null 401 UNAUTHENTICATED)
Get-Login $first $privateInput REJECT
$userC=Get-Login $second $privateInput
$search=Invoke-Call GET "readers?readerCategoryId=$rc&keyword=$runId&isActive=true" $admin
Assert-Case ($search.total -eq 1 -and $search.items[0].displayName -ceq '谢明安' -and
    $search.items[0].currentReaderCategoryName -ceq $rules.categoryName) 'Reader search or category'
[void](Invoke-Call DELETE "reader-categories/$rc" $admin $null 409 IN_USE)
[void](Invoke-Call DELETE "readers/$rid" $admin)
[void](Invoke-Call GET "readers/$rid" $admin $null 404 NOT_FOUND)
[void](Invoke-Call GET loans $userC $null 401 UNAUTHENTICATED)
[void](Invoke-Call DELETE "reader-categories/$rc" $admin)
[void](Invoke-Call GET "reader-categories/$rc" $admin $null 404 NOT_FOUND)
Assert-Case ((Get-BindingCount $first) -eq 0 -and (Get-BindingCount $second) -eq 0 -and
    (Read-Scalar 'SELECT COUNT(*) FROM dbo.ReaderCategories WHERE ReaderCategoryID=?' @($rc)) -eq 0) 'Orphaned account'
Confirm-Case QA-C04 "reader group=$rc CRUD 1/32767, invalid limits, reader=$rid CRUD, role injection, failed rename, revocation of both sessions and atomic deletion"

. (Join-Path $PSScriptRoot 'loans.ps1')
