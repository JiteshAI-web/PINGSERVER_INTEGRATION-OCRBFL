# Bariflo Accountant Management BOT

**Automated Financial Documentation & Voucher Management System**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)]()
[![Flask](https://img.shields.io/badge/Flask-Web%20Portal-green)]()
[![Telegram](https://img.shields.io/badge/Telegram-OCR%20Bot-blue)]()
[![Docker](https://img.shields.io/badge/Docker-Supported-blue)]()
[![License](https://img.shields.io/badge/License-Private-lightgrey)]()

> Reduce manual voucher preparation and improve the efficiency and accuracy of expense management with automated receipt capture, OCR extraction, and voucher processing.

**Repository:** [https://github.com/JiteshAI-web/PINGSERVER_INTEGRATION-OCRBFL.git](https://github.com/JiteshAI-web/PINGSERVER_INTEGRATION-OCRBFL.git)

---

## Project Overview

The **Bariflo Accountant Management BOT** is an automated financial documentation system that integrates two primary components:

| Component | Role |
|-----------|------|
| **Telegram OCR Bot** | Primary interface for collecting payment receipts via image upload |
| **Flask Voucher Management Portal** | Web dashboard for review, editing, approval, PDF generation, and email distribution |

Users submit receipt screenshots through Telegram. The OCR engine extracts key transaction details, which are validated, stored in the database, and made available in the portal for finance teams to review, edit, approve, generate PDFs, and distribute via email.

---

## System Architecture

```
User
 │
 ▼
Telegram Application
 │
 ▼
Telegram OCR Bot
 │
 Receipt Image Upload
 │
 ▼
OCR Processing Engine
 │
 ▼
Transaction Data Extraction
 │
 ▼
Database Server
 │
 ▼
Flask Voucher Management Portal
 │
 Review • Edit • Generate PDF
 │
 ▼
Finance & Accounts Team
```

---

## Application Modules

| Module | Description |
|--------|-------------|
| `main.py` | Application entry point. Starts Flask server and Telegram Bot. |
| `voucher.py` | Voucher creation, PDF generation, email delivery, and voucher processing. |
| `database.py` | Database connection, CRUD operations, authentication, and queries. |
| `connectivity.py` | Internet connectivity, Telegram API, and server health monitoring. |
| `templates/` | HTML templates for Login, Registration, Voucher, and Reports. |
| `static/` | CSS, JavaScript, Images, Icons, and client-side resources. |
| `requirements.txt` | Python package dependencies. |
| `Dockerfile` | Docker container configuration. |
| `.env.example` | Sample environment configuration. |
| `test_auth.py` | Database authentication smoke test. |

---

## Features

- Telegram-based receipt image upload
- OCR extraction of transaction details (amount, date, vendor, etc.)
- Receipt category selection (UPI, GST Bill, Voucher, Others)
- Data validation and database storage
- Flask web portal for review and editing
- Auto-populated voucher fields from OCR data
- GPS location and supporting document upload
- PDF voucher generation
- Email delivery of approved vouchers
- Connectivity and health monitoring
- Docker support for easy deployment

---

## System Requirements

| Component | Recommended Version |
|-----------|---------------------|
| Operating System | Ubuntu 22.04+ / Ubuntu 24.04 LTS / Windows 10+ |
| Python | 3.10 or above |
| pip | Latest version |
| Git | Latest version |
| Database | MySQL / PostgreSQL |
| Docker | Optional |
| Telegram | Active Bot Token |

---

## Local Installation

### Step 1 — Clone the Repository

```bash
git clone https://github.com/JiteshAI-web/PINGSERVER_INTEGRATION-OCRBFL.git
cd PINGSERVER_INTEGRATION-OCRBFL
```

### Step 2 — Create Virtual Environment

**Linux / macOS:**
```bash
python3 -m venv env
```

**Windows:**
```bash
python -m venv env
```

### Step 3 — Activate Virtual Environment

**Linux / macOS:**
```bash
source env/bin/activate
```

**Windows:**
```bash
env\Scripts\activate
```

### Step 4 — Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 5 — Create Environment File

```bash
cp .env.example .env
```

### Step 6 — Configure Environment Variables

Edit the `.env` file and set the following:

| Variable | Description |
|----------|-------------|
| `TELEGRAM_TOKEN` | Telegram Bot Authentication Token |
| `DB_HOST` | Database Server Host |
| `DB_PORT` | Database Port |
| `DB_NAME` | Database Name |
| `DB_USER` | Database Username |
| `DB_PASSWORD` | Database Password |
| `FLASK_SECRET_KEY` | Flask Session Secret |
| `SMTP_SERVER` | Email Server |
| `SMTP_PORT` | SMTP Port |
| `SMTP_USERNAME` | Email Username |
| `SMTP_PASSWORD` | Email Password |
| `OCR_API_KEY` | OCR Service Key (if applicable) |

> **Important:** Never commit `.env` files. Store secrets securely and restrict access to configuration files.

### Step 7 — Verify Database Connection

```bash
python test_auth.py
```

**Expected result:**
- Database Connected Successfully  
- Authentication Successful  

### Step 8 — Start the Application

```bash
python main.py
```

This starts:
- Flask Web Server  
- Telegram OCR Bot  
- Voucher Services  

### Step 9 — Verify Application

Open your browser:

| Access | URL |
|--------|-----|
| Local Host | http://127.0.0.1:5000 |
| Network Access | http://\<Local-IP\>:5000 |

The login page should appear.

---

## Application Workflow

1. User uploads a receipt image through Telegram  
2. Telegram Bot receives the image  
3. Connectivity check verifies internet and server availability  
4. User selects the receipt category (UPI, GST Bill, Voucher, Others)  
5. OCR engine extracts transaction details  
6. Extracted information is validated  
7. Data is stored in the database  
8. User logs into the Flask Voucher Portal  
9. Voucher fields are auto-populated with OCR data  
10. User updates expense details, selects GPS location, and uploads supporting documents if required  
11. Voucher is saved  
12. PDF is generated and can be downloaded or emailed  

---

## Project Directory Structure

```
OCR-Voucher-Bot/
│
├── main.py              # Entry point — Flask + Telegram Bot
├── voucher.py           # Voucher, PDF & email logic
├── database.py          # DB connection, CRUD, auth
├── connectivity.py      # Health & connectivity monitoring
├── templates/           # HTML (Login, Registration, Voucher, Reports)
├── static/              # CSS, JS, images, icons
├── requirements.txt     # Python dependencies
├── Dockerfile           # Container configuration
├── .env.example         # Sample environment variables
├── test_auth.py         # Database authentication test
└── README.md            # Project documentation
```

---

## Docker Deployment

### Build the Image

```bash
docker build -t ocr-voucher-bot .
```

### Run the Container

```bash
docker run --env-file .env -p 5000:5000 ocr-voucher-bot
```

Access the portal at: **http://localhost:5000**

---

## Error Handling

| Issue | Resolution |
|-------|------------|
| Telegram Bot not responding | Verify Telegram Bot Token and network connectivity |
| OCR extraction failed | Ensure the uploaded receipt image is clear and supported |
| Database connection failed | Validate database credentials and confirm the database service is running |
| Voucher generation failed | Check OCR output and required voucher fields |
| Email sending failed | Verify SMTP server configuration and credentials |

---

## Security Best Practices

- Never commit `.env` files or real secrets to the repository  
- Use strong, unique values for `FLASK_SECRET_KEY` and database passwords  
- Restrict portal access to authorized finance users  
- Validate and sanitize all OCR-extracted data before storage  
- Enable HTTPS for the Voucher Management Portal in production  
- Regularly back up the transaction and voucher database  
- Log approval actions for audit trails  

---

## License & Support

**Bariflo Accountant Management BOT** — Internal / project ownership as defined by the development team.

For access, issues, or contributions, contact the project maintainers or open an issue on the repository:

**https://github.com/JiteshAI-web/PINGSERVER_INTEGRATION-OCRBFL**

---

**Bariflo** — From receipt to approved voucher, automated.
