"""
Configuration centralisée pour Avendo AG
"""
import os
from typing import Dict, Optional

def get_required_env_vars() -> Dict[str, str]:
    """
    Variables d'environnement requises pour Avendo AG
    
    Returns:
        Dict avec toutes les variables d'environnement nécessaires
    """
    required_vars = {
        # LiveKit
        'LIVEKIT_URL': os.getenv('LIVEKIT_URL'),
        'LIVEKIT_API_KEY': os.getenv('LIVEKIT_API_KEY'),
        'LIVEKIT_API_SECRET': os.getenv('LIVEKIT_API_SECRET'),
        
        # Azure Speech Services
        'AZURE_SPEECH_KEY': os.getenv('AZURE_SPEECH_KEY'),
        'AZURE_SPEECH_REGION': os.getenv('AZURE_SPEECH_REGION'),
        'AZURE_SPEECH_VOICE_REAL_ESTATE': os.getenv('AZURE_SPEECH_VOICE_REAL_ESTATE', 'de-CH-LeniNeural'),
        
        # Azure OpenAI
        'AZURE_OPENAI_ENDPOINT': os.getenv('AZURE_OPENAI_ENDPOINT'),
        'AZURE_OPENAI_API_KEY': os.getenv('AZURE_OPENAI_API_KEY'),
        'AZURE_OPENAI_DEPLOYMENT_CHAT': os.getenv('AZURE_OPENAI_DEPLOYMENT_CHAT'),
        
        # Google Calendar
        'GOOGLE_CLIENT_ID': os.getenv('GOOGLE_CLIENT_ID'),
        'GOOGLE_CLIENT_SECRET': os.getenv('GOOGLE_CLIENT_SECRET'),
        'GOOGLE_REFRESH_TOKEN': os.getenv('GOOGLE_REFRESH_TOKEN'),
        
        # Twilio SMS
        'TWILIO_ACCOUNT_SID': os.getenv('TWILIO_ACCOUNT_SID'),
        'TWILIO_AUTH_TOKEN': os.getenv('TWILIO_AUTH_TOKEN'),
        'TWILIO_PHONE_NUMBER': os.getenv('TWILIO_PHONE_NUMBER')
    }
    
    return required_vars

def validate_config() -> tuple[bool, list[str]]:
    """
    Valide que toutes les variables requises sont présentes
    
    Returns:
        Tuple (is_valid, missing_vars)
    """
    required_vars = get_required_env_vars()
    missing_vars = [var for var, value in required_vars.items() if not value]
    
    return len(missing_vars) == 0, missing_vars

def get_shared_data_config() -> Dict[str, str]:
    """
    Configuration pour le partage de données entre containers
    
    Returns:
        Dict avec la configuration de stockage partagé
    """
    import tempfile
    
    # En production Azure: /mnt/avendo-shared (volume partagé)  
    # En développement local: /tmp/ (système local)
    shared_data_dir = '/mnt/avendo-shared' if os.path.exists('/mnt/avendo-shared') else tempfile.gettempdir()
    
    return {
        'SHARED_DATA_DIR': shared_data_dir,
        'FORM_DATA_FILE': os.path.join(shared_data_dir, "avendo_form_data.json")
    }