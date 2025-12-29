from weasyprint import HTML
import os
from datetime import datetime
from app import models

def generate_certificate(user: models.User, training: models.Training, score: float):
    # Create certificates directory if it doesn't exist
    cert_dir = "app/static/certificates"
    os.makedirs(cert_dir, exist_ok=True)
    
    # Generate unique filename
    filename = f"certificate_{user.id}_{training.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    file_path = os.path.join(cert_dir, filename)
    
    # HTML template for certificate
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Certificate of Completion</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 0;
                padding: 0;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                background-color: #f5f5f5;
            }}
            .certificate {{
                width: 800px;
                height: 600px;
                background: white;
                border: 20px solid #0d6efd;
                padding: 40px;
                text-align: center;
                box-shadow: 0 0 20px rgba(0,0,0,0.1);
            }}
            h1 {{
                color: #0d6efd;
                font-size: 36px;
                margin-bottom: 20px;
            }}
            h2 {{
                color: #333;
                font-size: 24px;
                margin-bottom: 30px;
            }}
            p {{
                font-size: 18px;
                margin: 10px 0;
            }}
            .signature {{
                margin-top: 60px;
                display: flex;
                justify-content: space-between;
            }}
            .date {{
                margin-top: 40px;
                font-style: italic;
            }}
        </style>
    </head>
    <body>
        <div class="certificate">
            <h1>CERTIFICATE OF COMPLETION</h1>
            <h2>{training.title}</h2>
            <p>This certifies that</p>
            <p><strong>{user.full_name}</strong></p>
            <p>has successfully completed the training with a score of {score:.1f}%</p>
            <p>on {datetime.now().strftime('%B %d, %Y')}</p>
            <div class="signature">
                <div>
                    <p>_________________________</p>
                    <p>Trainer Signature</p>
                </div>
                <div>
                    <p>_________________________</p>
                    <p>OHSE Manager Signature</p>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Generate PDF
    HTML(string=html_content).write_pdf(file_path)
    
    return f"/static/certificates/{filename}"
