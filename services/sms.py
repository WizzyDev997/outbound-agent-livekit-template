"""
Service SMS Twilio pour Avendo AG
Extrait du calendar_server.py pour une meilleure modularité
"""
import os
import logging
from typing import Dict
from twilio.rest import Client

logger = logging.getLogger(__name__)

def send_sms_notification(phone_number: str, message: str) -> Dict:
    """
    Envoyer une notification SMS via Twilio
    
    Args:
        phone_number: Numéro de téléphone du visiteur
        message: Message à envoyer
    
    Returns:
        Dict avec le statut de l'envoi SMS
    """
    try:
        # Configuration Twilio depuis les variables d'environnement
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        from_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        if not all([account_sid, auth_token, from_phone]):
            logger.warning("⚠️ Configuration Twilio incomplète - SMS non envoyé")
            return {
                "success": False,
                "error": "Configuration Twilio manquante",
                "message": "SMS non envoyé - configuration Twilio incomplète"
            }
        
        # Initialiser le client Twilio
        client = Client(account_sid, auth_token)
        
        # Nettoyer le numéro de téléphone (garder seulement si valide)
        if not phone_number or not phone_number.startswith('+') or phone_number.startswith("+33000"):
            logger.info(f"📱 Numéro générique détecté ({phone_number}) - SMS non envoyé")
            return {
                "success": False,
                "error": "Numéro de téléphone générique",
                "message": "SMS non envoyé - numéro de téléphone non valide"
            }
        
        # Envoyer le SMS
        sms = client.messages.create(
            body=message,
            from_=from_phone,
            to=phone_number
        )
        
        logger.info(f"✅ SMS envoyé avec succès: {sms.sid} vers {phone_number}")
        return {
            "success": True,
            "sms_sid": sms.sid,
            "phone_number": phone_number,
            "message": f"✅ SMS envoyé avec succès vers {phone_number}"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur envoi SMS: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de l'envoi SMS: {str(e)}"
        }

def send_sms_to_agency(message: str, visitor_name: str = "", agency_phone: str = "+41764528399") -> Dict:
    """
    Envoyer une notification SMS à l'agence immobilière
    
    Args:
        message: Message à envoyer à l'agence
        visitor_name: Nom du visiteur (pour les logs)
        agency_phone: Numéro de l'agence immobilière
    
    Returns:
        Dict avec le statut de l'envoi SMS
    """
    try:
        # Configuration Twilio depuis les variables d'environnement
        account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        from_phone = os.getenv('TWILIO_PHONE_NUMBER')
        
        if not all([account_sid, auth_token, from_phone]):
            logger.warning("⚠️ Configuration Twilio incomplète - SMS agence non envoyé")
            return {
                "success": False,
                "error": "Configuration Twilio manquante",
                "message": "SMS agence non envoyé - configuration Twilio incomplète"
            }
        
        # Initialiser le client Twilio
        client = Client(account_sid, auth_token)
        
        # Envoyer le SMS à l'agence
        sms = client.messages.create(
            body=message,
            from_=from_phone,
            to=agency_phone
        )
        
        logger.info(f"✅ SMS agence envoyé avec succès: {sms.sid} vers {agency_phone}")
        return {
            "success": True,
            "sms_sid": sms.sid,
            "phone_number": agency_phone,
            "message": f"✅ SMS agence envoyé avec succès vers {agency_phone}"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur envoi SMS agence: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de l'envoi SMS agence: {str(e)}"
        }

def send_dual_sms(visitor_phone: str, visitor_message: str, agency_message: str, visitor_name: str = "") -> Dict:
    """
    Envoyer des SMS en parallèle au visiteur et à l'agence immobilière
    
    Args:
        visitor_phone: Numéro de téléphone du visiteur
        visitor_message: Message pour le visiteur
        agency_message: Message pour l'agence
        visitor_name: Nom du visiteur (pour les logs)
    
    Returns:
        Dict avec les statuts des deux envois SMS
    """
    logger.info(f"📱📱 Envoi SMS dual pour {visitor_name}: Visiteur + Agence")
    
    # Envoyer SMS visiteur
    visitor_result = send_sms_notification(visitor_phone, visitor_message)
    
    # Envoyer SMS agence
    agency_result = send_sms_to_agency(agency_message, visitor_name)
    
    return {
        "visitor_sms": visitor_result,
        "agency_sms": agency_result,
        "success": visitor_result.get("success", False) or agency_result.get("success", False),
        "message": f"Visiteur: {visitor_result.get('message', 'Erreur')} | Agence: {agency_result.get('message', 'Erreur')}"
    }