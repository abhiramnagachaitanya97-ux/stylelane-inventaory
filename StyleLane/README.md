# StyleLane — Smart Retail Inventory Management System

**StyleLane** is a modern, cloud-ready retail inventory management web application built with **Python Flask**, **Bootstrap 5**, **Chart.js**, **SQLite** (for local development), and **AWS Services** (**Amazon DynamoDB**, **Amazon SNS**, **Amazon EC2**, and optional **Amazon S3**).

---

## Key Features

- **Role-Based Authentication**: Secure password hashing (Werkzeug) with **Admin** and **Store Manager** roles.
- **Operations Dashboard**: Real-time KPIs (Total Products, Total Inventory, Low Stock, Out of Stock, Total Stores), interactive Chart.js analytics, urgent alerts, and recent stock movement activity.
- **Product Catalog**: Add, edit, delete, search, and filter products by category; upload product images (saved locally or to Amazon S3).
- **Multi-Store Inventory**: Track store-by-store stock levels, adjust stock with audit reasons, and log every movement automatically.
- **Store Network & Transfers**: Add/edit retail stores, inspect store-wise inventory, and transfer stock between locations.
- **Shipment Tracking**: Track incoming supplier shipments (`Pending` → `Shipped` → `Delivered`). Marking a shipment **Delivered** automatically restocks the destination store.
- **Notifications & Amazon SNS**: Automatic low-stock and out-of-stock alerts stored in the notification center and published to Amazon SNS when enabled.
- **Dual Database Architecture**: Runs locally with zero AWS credentials using **SQLite**, and switches to **Amazon DynamoDB** via `.env` configuration.

---

## Demo Login Accounts

When you run StyleLane for the first time, it automatically creates a sample database with these demo accounts:

| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | Full access (Users, Stores, Products, Inventory, Shipments, SNS Test) |
| **Store Manager** | `manager` | `Manager@123` | Operations access (Dashboard, Products, Inventory, Transfers, Shipments, Notifications) |

---

## Part 1: Running Locally on Windows 11 (No AWS Required)

### 1. Open PowerShell in the `StyleLane` folder
```powershell
cd C:\Users\Victus\.gemini\antigravity\scratch\StyleLane
```

### 2. Activate the Python Virtual Environment
```powershell
.\.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry.)*

### 3. Create your `.env` file (optional for local mode)
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
By default, `DB_BACKEND=sqlite`, `SNS_ENABLED=false`, and `S3_ENABLED=false`, so everything works offline on your PC.

### 4. Run the Automated Tests
```powershell
python -m pytest -v
```

### 5. Start the StyleLane Web App
```powershell
python app.py
```
Open your browser and visit: **http://127.0.0.1:5000**

---

## Part 2: Step-by-Step AWS Cloud Deployment Guide

Follow these steps to deploy StyleLane on **Amazon EC2** connected to **DynamoDB**, **SNS**, and optional **S3**.

### Step 1: Create an Amazon SNS Topic (Low-Stock Email/SMS Alerts)
1. Sign in to the **AWS Management Console** and search for **SNS** (Simple Notification Service).
2. Click **Topics** → **Create topic**.
3. Choose **Standard**, name it `stylelane-stock-alerts`, and click **Create topic**.
4. Copy the **ARN** (looks like `arn:aws:sns:us-east-1:123456789012:stylelane-stock-alerts`).
5. Click **Create subscription**:
   - Protocol: **Email**
   - Endpoint: your email address.
6. Open your email inbox and click **Confirm subscription**.

### Step 2: Create an Amazon S3 Bucket (Optional Product Images)
1. Open **S3** in the AWS Console and click **Create bucket**.
2. Give it a globally unique name (e.g., `stylelane-product-images-yourname`).
3. Keep ACLs disabled or configure bucket policy if serving images publicly, and click **Create bucket**.

### Step 3: Create an IAM Role for EC2 (Best Security Practice — No Hardcoded Keys!)
Instead of pasting AWS secret keys into `.env`, attach an IAM Role directly to your EC2 instance:
1. Open **IAM** → **Roles** → **Create role**.
2. Trusted entity: **AWS service** → **EC2**.
3. Attach permissions:
   - `AmazonDynamoDBFullAccess` (or scoped to `stylelane_*` tables)
   - `AmazonSNSFullAccess` (or scoped to your SNS topic ARN)
   - `AmazonS3FullAccess` (optional, if using S3)
4. Name the role `StyleLaneEC2Role` and click **Create role**.

### Step 4: Launch an Amazon EC2 Instance
1. Open **EC2** → **Launch instance**.
2. Name: `StyleLane-Server`.
3. AMI: **Ubuntu Server 24.04 LTS** (Free Tier eligible).
4. Instance type: **t2.micro** or **t3.micro**.
5. Key pair: Create or select your `.pem` key pair.
6. Network settings (Security Group):
   - Allow **SSH (port 22)** from your IP.
   - Allow **HTTP (port 80)** from `0.0.0.0/0` (and port `5000` if testing directly).
7. Under **Advanced details** → **IAM instance profile**, select `StyleLaneEC2Role`.
8. Click **Launch instance**.

### Step 5: Install & Configure StyleLane on EC2
Connect to your EC2 instance via SSH, then run:
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv nginx git
git clone <your-repo-url> StyleLane
cd StyleLane
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `.env` on EC2:
```bash
cp .env.example .env
nano .env
```
Set these values inside `.env` (leave `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` blank because the EC2 IAM Role handles authentication automatically):
```ini
FLASK_ENV=production
SECRET_KEY=replace-with-a-long-random-string
DB_BACKEND=dynamodb
AWS_REGION=us-east-1
DYNAMODB_TABLE_PREFIX=stylelane_
SNS_ENABLED=true
SNS_TOPIC_ARN=arn:aws:sns:us-east-1:123456789012:stylelane-stock-alerts
S3_ENABLED=false
S3_BUCKET_NAME=
```

### Step 6: Provision DynamoDB Tables & Seed Initial Data
Run the helper script once:
```bash
python -m database.init_aws_tables
```
This creates all 7 DynamoDB tables (`stylelane_users`, `stylelane_stores`, `stylelane_products`, `stylelane_inventory`, `stylelane_shipments`, `stylelane_stock_movements`, `stylelane_notifications`) with `PAY_PER_REQUEST` billing and seeds default accounts/data.

### Step 7: Run StyleLane in Production with Gunicorn & Nginx
Test with Gunicorn:
```bash
gunicorn --workers 3 --bind 0.0.0.0:5000 app:app
```
For permanent background hosting, configure a `systemd` service for Gunicorn and proxy port 80 → `127.0.0.1:5000` using Nginx (`/etc/nginx/sites-available/stylelane`).
