# Arise Placement Portal

## Overview
Arise is a campus placement management system built with Flask, SQLite, and Bootstrap. It features role-based access controls and customized dashboards for the Institute Admin, Companies, and Students to streamline the campus recruitment process.

## Prerequisites
- Python 3.8 or higher installed on your system.

## How to Run the Project

**Step 1: Open the Project**
Extract this ZIP file and open the `arise_portal` folder in your terminal or IDE (like VS Code).

**Step 2: Set up a Virtual Environment (Recommended)**
It is best to run this in a virtual environment to keep dependencies clean. Run this in your terminal:
- Mac/Linux: `python3 -m venv venv` and then `source venv/bin/activate`
- Windows: `python -m venv venv` and then `venv\Scripts\activate`

**Step 3: Install Dependencies**
Install all the required Flask libraries by running:
`pip install -r requirements.txt`

**Step 4: Run the Application**
Start the Flask server by running:
`python app.py`

**Step 5: Access the Portal**
Open your web browser and navigate to:
`http://127.0.0.1:5000`

## Default Admin Credentials
The SQLite database (`arise.db`) is generated programmatically the first time you run the app. A default admin account is automatically created for you so you can test the approval features immediately:

- **Username:** admin
- **Password:** admin123