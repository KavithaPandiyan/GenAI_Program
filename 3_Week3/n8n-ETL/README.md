# B14-W3-D3 — n8n ETL Pipeline for Student Data

Manual Trigger → Google Drive (download) → Extract from File (CSV) → Loop Over Items + Code (clean each row)
→ Remove Duplicates (Email) → If (City = Chennai AND valid email)
→ true: students_clean → Google Drive | false: students_needs_review → Google Drive

**Cleaning:** trim spaces, Title Case names/cities, lowercase emails, ml → Machine Learning,
yes/no → Yes/No, dates dd-mm-yyyy → yyyy-mm-dd, empty city → Unknown, Email_Valid flag.

**Filter rule:** keep students from Chennai with a valid email (name@domain.ext).
Duplicates are matched on email. Other rows go to a needs-review file, not deleted.

| Stage | Rows |
|---|---|
| Input | 50 |
| Duplicates removed | 0 |
| students_clean (Chennai + valid email) | 11 |
| students_needs_review | 39 |

Files: `input/` raw CSV · `output/` results · `W3-D3-ETL-Students.json` n8n workflow · `screenshots/`