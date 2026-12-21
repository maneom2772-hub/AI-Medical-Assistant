# 🩺 AI Medical Assistant

An AI-powered Medical Assistant built using **Python, Flask, Google Gemini API, HTML, CSS, and JavaScript**. This application helps users understand health-related questions by generating simple, clear, and informative medical responses.

## 📌 About The Project

AI Medical Assistant is a web-based application designed to provide educational health information through Google's Gemini AI.

Users can enter their medical questions and receive AI-generated responses with relevant information about diseases, symptoms, causes, prevention, and possible treatment options.

The application uses real-time response streaming, allowing users to see the answer as it is generated.

## ✨ Features

- AI-powered medical responses using Google Gemini.
- Real-time streaming of generated answers.
- Simple and easy-to-understand English.
- Disease-related information, including symptoms, causes, prevention, and treatment.
- Interactive and user-friendly interface.
- Responsive web design.
- API error handling.
- Secure API key management using environment variables.

## 🛠️ Technologies Used

- Python
- Flask
- Google Gemini API
- HTML5
- CSS3
- JavaScript
- Python Dotenv

## 📁 Project Structure

```text
AI-Medical-Assistant/
│
├── app.py
├── requirements.txt
├── README.md
├── LICENSE
├── .gitignore
│
├── templates/
│   └── index.html
│
└── static/
    └── style.css
```

## 🚀 Getting Started

Follow these steps to run the project on your local computer.

### Prerequisites

- Python 3.10 or later
- Google Gemini API Key
- pip (Python package manager)

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/maneom2772-hub/AI-Medical-Assistant.git
cd AI-Medical-Assistant
```

**2. Create a virtual environment**

```bash
python -m venv venv
```

**3. Activate the virtual environment**

For Windows:

```bash
venv\Scripts\activate
```

**4. Install the required dependencies**

```bash
pip install -r requirements.txt
```

**5. Configure your Google Gemini API Key**

- Visit [Google AI Studio](https://aistudio.google.com/).
- Create or select your Google AI project.
- Generate an API key.
- Create a `.env` file in the main project directory.
- Add your API key:

```env
GOOGLE_API_KEY=your_actual_api_key
```

**Important:** Never upload your actual API key or `.env` file to GitHub.

**6. Run the application**

```bash
python app.py
```

Open your browser and visit:

http://127.0.0.1:5000/

## 💻 Usage

1. Open the application in your web browser.
2. Enter your medical question in the input box.
3. Click the **Generate Medical Answer** button.
4. Wait for the AI to generate the response.
5. View the answer as it streams automatically on the screen.

## 📸 Application Preview

Add your application screenshots here to demonstrate the user interface and generated medical responses.

## 🤝 Contributing

Contributions are welcome!

1. Fork this repository.
2. Create a new feature branch.
3. Make your changes.
4. Commit your changes.
5. Push your branch to GitHub.
6. Submit a Pull Request.

## ⚠️ Medical Disclaimer

This application provides AI-generated health information for educational purposes only. It does not replace professional medical advice, diagnosis, or treatment. Always consult a qualified healthcare professional for personal medical concerns. In an emergency, seek immediate medical assistance.

## 📄 License

This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)**. See the `LICENSE` file for details.

## 👨‍💻 Author

**GitHub:** [maneom2772-hub](https://github.com/maneom2772-hub)

**Email:** [maneom2772@gmail.com](mailto:maneom2772@gmail.com)

**Project Repository:** [AI-Medical-Assistant](https://github.com/maneom2772-hub/AI-Medical-Assistant)
---

## Website Screenshots

### 1. Home Page
![Home Page](screenshots/home-page.png)

### 2. Medical Query
![Medical Query](screenshots/medical-query.png)

### 3. Medical Response
![Medical Response](screenshots/medical-response.png)                                                                                                                            
