# StyleLane – Inventory Management System

## 📌 Project Overview
StyleLane is a web-based Inventory Management System designed to simplify product management, stock tracking, and store operations.

The application provides an easy-to-use dashboard to manage products, monitor inventory, and track stock availability.

## ✨ Features

- **Dashboard:** Overview of products, stock, and inventory statistics.
- **Product Management:** Add, edit, search, and view products.
- **Inventory Management:** Monitor stock levels and low-stock products.
- **Store Management:** Manage store information.
- **Product Images:** Automatic product illustrations and admin-only image uploads.
- **Product Details:** View individual product information and images.
- **INR Currency:** Indian Rupee (₹) formatting with Indian number grouping.
- **AWS Integration:** Designed to use AWS DynamoDB, S3, and SNS.

## 🛠️ Technologies Used

- Python
- Flask
- HTML
- CSS
- JavaScript
- SQLite (testing/local fallback)
- AWS DynamoDB
- AWS S3
- AWS SNS
- Git and GitHub

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/abhiramgachaitanya97-ux/stylelane-inventory
cd StyleLane
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables

Create a `.env` file using the project's required configuration.

Configure AWS credentials securely using AWS CLI or an appropriate IAM role.

Never upload AWS credentials or secret keys to GitHub.

### 6. Run the Application

```bash
python app.py
```

Open your browser and visit:

`http://127.0.0.1:5000`

## ☁️ AWS Services

- **Amazon DynamoDB:** Database storage for inventory and application records.
- **Amazon S3:** Product image storage when configured and enabled.
- **Amazon SNS:** Intended for low-stock notification alerts.

Note: Live AWS S3 and SNS integrations require separate configuration and testing.

## 🧪 Testing

Run the automated tests using:

```bash
pytest -v
```

Latest reported test result: 18 tests passed.

## 👥 Project Team

Developed as a team-based academic project.

## 🎯 Project Objective

To develop a simple and efficient inventory management solution that helps businesses manage products, monitor stock, and organize store operations.
