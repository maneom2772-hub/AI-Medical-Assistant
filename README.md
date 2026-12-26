# 🏥 MediSense AI

### 🧠 AI-Powered Medical Assistance & Healthcare Intelligence Platform

**MediSense AI** is an intelligent healthcare platform designed to make medical information more accessible through Artificial Intelligence, interactive health tools, medical report analysis, and personalized health insights.

Explore AI-powered medical assistance, understand medical reports, monitor health metrics, and experience next-generation healthcare technology in one platform.

---

## 📑 Table of Contents

- [🌟 About the Project](#-about-the-project)
- [✨ Key Features](#-key-features)
- [📸 Project Screenshots](#-project-screenshots)
- [🛠️ Technologies Used](#️-technologies-used)
- [📂 Project Structure](#-project-structure)
- [⚙️ Installation & Setup](#️-installation--setup)
- [🔐 Environment Configuration](#-environment-configuration)
- [🚀 Run the Application](#-run-the-application)
- [🔒 Security](#-security)
- [⚠️ Medical Disclaimer](#️-medical-disclaimer)
- [🔮 Future Enhancements](#-future-enhancements)
- [👨‍💻 Project Information](#-project-information)
- [📄 License](#-license)

---

## 🌟 About the Project

MediSense AI combines AI-powered assistance and interactive healthcare features to create a unified digital healthcare experience.

The platform focuses on:

- 🤖 AI-powered medical question assistance.
- 📄 Medical report understanding and analysis.
- 🧬 Interactive Digital Patient Twin.
- 🧠 Multi-Agent AI Council.
- 🔬 What-If Health Simulation.
- 📊 Health monitoring and visualization.
- 🩺 Symptom checking and BMI calculation.
- 📅 Patient journey tracking.

The goal is to make healthcare technology more accessible, informative, and interactive.

---

## ✨ Key Features

### 🤖 1. AI Medical Assistant

- Ask health-related questions using an AI-powered assistant.
- Receive AI-generated explanations and health information.
- Interactive chat-based experience.
- Get easy-to-understand responses.

### 📄 2. Medical Report Analyzer

- Analyze medical reports using AI.
- Understand medical terminology.
- Generate simplified explanations of report information.
- Make complex medical information easier to understand.

### 🧠 3. AI Healthcare Workspace

An advanced workspace containing five signature healthcare intelligence modules.

**🧬 Digital Patient Twin**
- Interactive 3D patient visualization.
- Patient health profile and health metrics.
- Visual healthcare experience.

**🤝 Multi-Agent AI Council**
- Multiple specialized AI agents.
- Collaborative AI-generated insights.
- Structured analysis of healthcare-related questions.

**🔬 What-If Health Simulator**
- Explore hypothetical health scenarios.
- Adjust sleep, exercise, hydration, and nutrition inputs.
- View simulated health insights.

**📅 Patient Journey Timeline**
- Track patient activities and interactions.
- View healthcare journey stages.
- Maintain a structured journey overview.

**🩺 AI Clinical Case Simulator**
- Interactive educational clinical cases.
- Explore medical scenarios.
- Learn through AI-assisted case discussions.

### 📊 4. Health Dashboard

- Centralized health overview.
- Health metrics visualization.
- Quick access to healthcare tools.

### 📚 5. Medical Report History

- Access previously saved medical reports.
- Review report history.
- Keep medical analysis organized.

### 🩺 6. Symptom Checker

- Enter symptoms for AI-assisted information.
- Explore possible health-related explanations.
- Receive general health guidance.

### ⚖️ 7. BMI Calculator

- Calculate Body Mass Index.
- View BMI categories.
- Understand basic body-weight measurements.

### 👤 8. User Authentication & Admin Panel

- User registration and login.
- Protected application features.
- Admin dashboard and management functionality.

---

## 📸 Project Screenshots

Explore the MediSense AI interface and its healthcare modules.

### 🏠 Homepage
![MediSense AI Homepage](screenshots/homepage.png)

### 🤖 AI Medical Assistant
![AI Medical Assistant](screenshots/ai-assistant.png)

### 📄 Medical Report Analyzer
![Medical Report Analyzer](screenshots/report-analyzer.png)

### 🧠 AI Healthcare Workspace
![AI Healthcare Workspace](screenshots/ai-workspace.png)

### 🧬 Digital Patient Twin
![Digital Patient Twin](screenshots/digital-patient-twin.png)

### 🤝 Multi-Agent AI Council
![Multi-Agent AI Council](screenshots/ai-council.png)

### 🔬 What-If Health Simulator
![AI Health Simulation](screenshots/ai-simulation.png)

### 🩺 AI Clinical Case Simulator
![Clinical Case Simulator](screenshots/clinical-case.png)

### 📊 Health Dashboard
![Health Dashboard](screenshots/dashboard.png)

### 📚 Medical Report History
![Medical Report History](screenshots/report-history.png)

### 📅 Patient Journey Timeline
![Patient Journey](screenshots/journey.png)

### 🩺 Symptom Checker
![Symptom Checker](screenshots/symptom.png)

### ⚖️ BMI Calculator
![BMI Calculator](screenshots/bmi.png)

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| 🐍 Python | Backend development |
| 🌶️ Flask | Web application framework |
| 🧠 Google Gemini API | AI-powered healthcare assistance |
| 🌐 HTML5 | Web page structure |
| 🎨 CSS3 | Styling and responsive interface |
| ⚡ JavaScript | Interactive frontend functionality |
| 🗄️ SQLite | Database management |
| 🧊 Three.js | 3D patient visualization |
| 🔧 Git | Version control |
| 🐙 GitHub | Source code hosting |

---

## 📂 Project Structure

```text
MediSense-AI/
│
├── app.py
├── requirements.txt
├── README.md
├── LICENSE
├── .gitignore
│
├── templates/
│   ├── admin.html
│   ├── ai_workspace.html
│   ├── bmi_calculator.html
│   ├── dashboard.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── report_history.html
│   └── symptom_checker.html
│
├── static/
│   ├── style.css
│   ├── workspace.css
│   └── workspace.js
│
└── screenshots/
    ├── homepage.png
    ├── ai-assistant.png
    ├── report-analyzer.png
    ├── ai-workspace.png
    ├── digital-patient-twin.png
    ├── ai-council.png
    ├── ai-simulation.png
    ├── clinical-case.png
    ├── dashboard.png
    ├── report-history.png
    ├── journey.png
    ├── symptom.png
    └── bmi.png
```

---

## ⚙️ Installation & Setup

Follow these steps to run MediSense AI locally.

### 1️⃣ Clone the Repository

```bash
git clone https://github.com/maneom2772-hub/MediSense-AI.git
```

### 2️⃣ Navigate to the Project Folder

```bash
cd MediSense-AI
```

### 3️⃣ Create a Virtual Environment

```bash
py -m venv venv
```

### 4️⃣ Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

### 5️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

---

## 🔐 Environment Configuration

Create a `.env` file in the project root directory.

Add your own configuration values:

```env
GOOGLE_API_KEY=your_google_gemini_api_key
SECRET_KEY=your_secret_key
ADMIN_EMAIL=your_admin_email
ADMIN_PASSWORD=your_admin_password
```

Replace the placeholder values with your actual credentials.

Keep your `.env` file private. Never upload API keys, passwords, or other secrets to GitHub.

---

## 🚀 Run the Application

Start the Flask application:

```bash
py app.py
```

Open your browser and visit:

**http://127.0.0.1:5000/**

🎉 MediSense AI is now running locally!

---

## 🔒 Security

- 🔑 Store API keys and credentials in environment variables.
- 🚫 Never commit `.env` files to GitHub.
- 🗄️ Keep database files and local user data private.
- 🔐 Use secure authentication practices.
- 🛡️ Keep dependencies updated.

---

## ⚠️ Medical Disclaimer

MediSense AI is an educational and informational healthcare technology project.

- AI-generated responses may contain inaccuracies.
- The platform does not replace professional medical advice, diagnosis, or treatment.
- Always consult a qualified healthcare professional for medical decisions.
- Do not use AI-generated information as a substitute for emergency medical care.

---

## 🔮 Future Enhancements

- 📱 Mobile-friendly healthcare experience.
- 📈 Advanced health analytics and visualizations.
- 🧠 More intelligent AI healthcare workflows.
- 🔗 Additional healthcare data integrations.
- 🏥 Enhanced patient monitoring capabilities.

---

## 👨‍💻 Project Information

**Project Name:** MediSense AI

**Category:** AI & Healthcare Technology

**Repository:** [MediSense AI on GitHub](https://github.com/maneom2772-hub/MediSense-AI)

**Developer:** [maneom2772-hub](https://github.com/maneom2772-hub)

---

## 📄 License

This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)**.

See the [LICENSE](LICENSE) file for details.

---

### 🏥 MediSense AI

**Smarter Healthcare. Better Understanding. AI-Powered Insights.** 💙