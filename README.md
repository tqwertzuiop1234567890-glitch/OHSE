# OHSE Training & Incident Reporting System

A comprehensive full-stack web application for Occupational Health, Safety & Environment training and incident reporting built with FastAPI and modern web technologies.

## 🚀 Features

- **User Authentication**: JWT-based secure authentication system
- **Training Modules**: Interactive OHSE training with quizzes and scoring
- **Incident Reporting**: Comprehensive incident/hazard/near-miss reporting
- **Certificate Generation**: Automatic PDF certificate generation upon training completion
- **Admin Dashboard**: Advanced analytics and management interface
- **PWA Support**: Progressive Web App with offline capabilities
- **Mobile Responsive**: Optimized for all device sizes
- **File Uploads**: Support for incident photos and evidence
- **Real-time Notifications**: Browser and PWA notifications

## 🛠️ Tech Stack

### Backend
- **FastAPI**: Modern, fast web framework
- **SQLAlchemy**: Database ORM
- **PostgreSQL**: Primary database (SQLite for development)
- **JWT**: Secure authentication
- **Pydantic**: Data validation
- **WeasyPrint**: PDF certificate generation

### Frontend
- **HTML5/CSS3/JavaScript**: Core web technologies
- **Bootstrap 5**: Responsive UI framework
- **PWA**: Service workers, manifest, offline support
- **Vanilla JS**: No framework dependencies

## 📦 Installation

### Prerequisites
- Python 3.8+
- PostgreSQL (for production) or SQLite (for development)
- pip package manager

### 1. Clone and Setup
```bash
git clone <repository-url>
cd ohse-app

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
