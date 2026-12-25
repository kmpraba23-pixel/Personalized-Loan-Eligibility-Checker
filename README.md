# Personalized Loan Eligibility Checker & Bank Recommendation System

## About the Project

The **Personalized Loan Eligibility Checker & Bank Recommendation System** is a web-based application developed using Python, Flask, MySQL, and Machine Learning.

The system helps users evaluate their loan eligibility based on their personal, financial, and employment information. It uses a trained machine learning model to predict loan approval status and provides suitable bank recommendations based on the applicant's details.

The main objective is to simplify the initial loan evaluation process, help applicants understand their eligibility, and provide useful financial insights through an interactive platform.

## Project Objectives

- Automate the initial loan eligibility assessment process.
- Predict loan approval status using Machine Learning.
- Provide personalized bank recommendations.
- Calculate estimated monthly EMI payments.
- Maintain loan application history.
- Provide an easy-to-use interface for applicants and administrators.
- Support better financial decision-making through data-driven insights.

## Key Features

### 1. User Module
- User registration and secure login.
- Personalized user dashboard.
- Multiple loan categories.
- Dynamic loan application forms.
- Machine learning-based loan eligibility prediction.
- Personalized bank recommendations.
- EMI calculator.
- Loan application history.
- User profile management.
- Document management.

### 2. Admin Module
- Secure admin authentication.
- Admin dashboard.
- User management.
- Loan application management.
- Bank management.
- Document management.
- Application analytics.
- Report management.
- Overview of registered users and loan applications.

## Machine Learning

The project integrates a trained Machine Learning model to analyze applicant information and predict loan eligibility.

The model uses a loan prediction dataset. Data preprocessing and feature encoding are performed before training the model.

The prediction process considers applicant information such as:

- Applicant income
- Co-applicant income
- Education
- Employment status
- Loan amount
- Loan duration
- Credit history
- Property area

The trained model analyzes these features and generates a loan eligibility prediction.

## Technologies Used

**Frontend**
- HTML5
- CSS3
- JavaScript
- Bootstrap 5
- Bootstrap Icons

**Backend**
- Python
- Flask

**Database**
- MySQL

**Machine Learning**
- Scikit-learn
- Pandas
- Joblib

**Data Visualization**
- Chart.js

**Development Tools**
- Visual Studio Code
- Git
- GitHub
- XAMPP

## Project Structure

- `app.py` – Main Flask application.
- `train_model.py` – Machine learning model training.
- `dataset/` – Dataset files used for training and recommendations.
- `models/` – Trained machine learning models and encoders.
- `static/` – CSS, JavaScript, and image resources.
- `templates/` – HTML pages.
- `tables.txt` – Database table information.
- `README.md` – Project documentation.

## Installation and Setup

### 1. Clone the Repository

Clone the project repository from GitHub:

`git clone https://github.com/kmpraba23-pixel/Personalized-Loan-Eligibility-Checker.git`

### 2. Navigate to the Project Directory

`cd Personalized-Loan-Eligibility-Checker`

### 3. Install Required Packages
