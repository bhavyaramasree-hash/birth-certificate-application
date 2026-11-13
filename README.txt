BIRTH CERTIFICATE APPLICATION SYSTEM - QUICK START
==================================================

WHAT THIS PROJECT INCLUDES
- Applicant registration and login
- Birth application form with child and parent details
- Supporting document upload (PDF/JPG/PNG, maximum 5 MB)
- Applicant dashboard and application tracking
- Officer dashboard and status updates
- Approve / reject with remarks
- PDF sample certificate after approval
- Admin dashboard, user list and officer account creation
- SQLite database created automatically

REQUIREMENTS
- Windows laptop
- Python 3.10 or newer
- VS Code (recommended)

STEP 1: EXTRACT
Extract BirthCertificateSystem.zip to a folder such as:
C:\Projects\BirthCertificateSystem

STEP 2: OPEN IN VS CODE
Open VS Code -> File -> Open Folder -> select BirthCertificateSystem.

STEP 3: OPEN TERMINAL
VS Code -> Terminal -> New Terminal

STEP 4: CREATE VIRTUAL ENVIRONMENT
Windows PowerShell:
    py -m venv venv
    .\venv\Scripts\Activate.ps1

If PowerShell blocks activation, use Command Prompt terminal:
    venv\Scripts\activate.bat

STEP 5: INSTALL PACKAGES
    py -m pip install -r requirements.txt

STEP 6: RUN
    py app.py

STEP 7: OPEN IN BROWSER
    http://127.0.0.1:5000

DEMO STAFF ACCOUNTS
Officer:
    Email: officer@birthdemo.com
    Password: Officer@123

Administrator:
    Email: admin@birthdemo.com
    Password: Admin@123

APPLICANT TEST
1. Open Register and create an applicant account with your own test email.
2. Log in as the applicant.
3. Choose New Application.
4. Fill all fields and upload a sample PDF/JPG/PNG document.
5. Submit and note the application ID.
6. Log out and log in using the officer account.
7. Open Officer Dashboard and review the application.
8. Set status to Under Verification, then Approved.
9. Log out and log in as the applicant.
10. Open the application and download the sample certificate PDF.

ADMIN TEST
1. Log in using the admin account.
2. View application counts and registered users.
3. Use Create Registration Officer to add another officer.
4. Admin can also open Review Applications.

IMPORTANT NOTES
- This is an academic demonstration prototype, not an official government service.
- The certificate PDF is clearly marked as an academic demonstration copy.
- Uploaded documents and the SQLite database are stored in the instance folder.
- Do not upload real sensitive identity documents to this demo.
- Change the demo passwords and SECRET_KEY before any deployment.
- For a real production system, add CSRF protection, stronger audit logging,
  encrypted backups, HTTPS, malware scanning, and a formal security review.
- Keep the terminal running while testing the website. Press Ctrl+C to stop it.
