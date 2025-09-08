"""
Service Google Calendar pour Avendo AG
Extrait du calendar_server.py pour une meilleure modularité
"""
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

# ID du calendrier Google (peut être configuré via env var)
CALENDAR_ID = os.getenv('GOOGLE_CALENDAR_ID', 'primary')

def get_google_calendar_service():
    """
    Initialiser le service Google Calendar avec les credentials
    
    Returns:
        Service Google Calendar configuré
    """
    try:
        # Récupération des variables d'environnement
        client_id = os.getenv('GOOGLE_CLIENT_ID')
        client_secret = os.getenv('GOOGLE_CLIENT_SECRET') 
        refresh_token = os.getenv('GOOGLE_REFRESH_TOKEN')
        
        if not all([client_id, client_secret, refresh_token]):
            raise Exception("Variables d'environnement Google manquantes")
        
        # Configuration des credentials
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri='https://oauth2.googleapis.com/token',
            client_id=client_id,
            client_secret=client_secret
        )
        
        # Construire le service
        service = build('calendar', 'v3', credentials=creds)
        
        return service
        
    except Exception as e:
        logger.error(f"❌ Erreur initialisation Google Calendar: {e}")
        raise

def create_calendar_event(visitor_name: str, visitor_email: str, visitor_phone: str,
                         start_datetime: datetime, end_datetime: datetime, 
                         notes: str = "", property_info: str = "") -> Dict:
    """
    Créer un événement dans Google Calendar
    
    Args:
        visitor_name: Nom du visiteur
        visitor_email: Email du visiteur  
        visitor_phone: Téléphone du visiteur
        start_datetime: Date/heure de début
        end_datetime: Date/heure de fin
        notes: Notes additionnelles
        property_info: Informations sur la propriété
    
    Returns:
        Dict avec les détails de l'événement créé
    """
    try:
        service = get_google_calendar_service()
        
        # Préparer les données de l'événement
        event_summary = f"BESICHTIGUNG - {visitor_name} - 3.5 Zimmer Attika-Wohnung"
        
        event_description = f"""
🏠 IMMOBILIENBESICHTIGUNG - AVENDO AG

👤 BESUCHER:
   Name: {visitor_name}
   Telefon: {visitor_phone}
   E-Mail: {visitor_email}

🏠 IMMOBILIE:
   {property_info}
   Adresse: Kapellenstrasse 2, 4402 Frenkendorf BL

📝 NOTIZEN:
   {notes if notes else 'Keine zusätzlichen Notizen'}

🔄 Angemeldet über Avendo Website
        """.strip()
        
        event = {
            'summary': event_summary,
            'description': event_description,
            'start': {
                'dateTime': start_datetime.isoformat(),
                'timeZone': 'Europe/Zurich'
            },
            'end': {
                'dateTime': end_datetime.isoformat(),
                'timeZone': 'Europe/Zurich'
            },
            'attendees': [
                {'email': visitor_email} if visitor_email else None
            ],
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'email', 'minutes': 24 * 60},  # 1 jour avant
                    {'method': 'popup', 'minutes': 60}        # 1 heure avant
                ]
            }
        }
        
        # Supprimer les attendees vides
        if not visitor_email:
            del event['attendees']
        else:
            event['attendees'] = [att for att in event['attendees'] if att]
        
        # Créer l'événement
        created_event = service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        
        logger.info(f"✅ Événement créé: {created_event['id']} pour {visitor_name}")
        
        return {
            "success": True,
            "event_id": created_event['id'],
            "event_link": created_event.get('htmlLink', ''),
            "summary": event_summary,
            "start_time": start_datetime.isoformat(),
            "end_time": end_datetime.isoformat(),
            "message": f"✅ Événement créé avec succès pour {visitor_name}"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur création événement: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de la création de l'événement: {str(e)}"
        }

def count_participants_in_slot(slot_date: str, slot_start_time: str, slot_end_time: str) -> int:
    """
    Compter le nombre de participants déjà inscrits dans un créneau de visite
    
    Args:
        slot_date: Date du créneau (format: "YYYY-MM-DD")
        slot_start_time: Heure de début (format: "HH:MM")
        slot_end_time: Heure de fin (format: "HH:MM")
    
    Returns:
        Nombre de participants inscrits
    """
    try:
        service = get_google_calendar_service()
        
        # Construire les datetime pour la recherche
        start_datetime = datetime.strptime(f"{slot_date} {slot_start_time}", "%Y-%m-%d %H:%M")
        end_datetime = datetime.strptime(f"{slot_date} {slot_end_time}", "%Y-%m-%d %H:%M")
        
        # Rechercher les événements dans cette plage
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_datetime.isoformat() + 'Z',
            timeMax=end_datetime.isoformat() + 'Z',
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Compter seulement les événements de type "BESICHTIGUNG"
        participants = 0
        for event in events:
            if 'BESICHTIGUNG' in event.get('summary', '').upper():
                participants += 1
        
        logger.info(f"📊 Créneau {slot_date} {slot_start_time}-{slot_end_time}: {participants} participants")
        
        return participants
        
    except Exception as e:
        logger.error(f"❌ Erreur comptage participants: {e}")
        return 0  # En cas d'erreur, considérer comme vide pour permettre les réservations

def cancel_appointment(event_id: str, reason: str = "") -> Dict:
    """
    Annuler un rendez-vous dans Google Calendar
    
    Args:
        event_id: ID de l'événement à annuler
        reason: Raison de l'annulation
    
    Returns:
        Dict avec le statut de l'annulation
    """
    try:
        service = get_google_calendar_service()
        
        # Supprimer l'événement
        service.events().delete(calendarId=CALENDAR_ID, eventId=event_id).execute()
        
        logger.info(f"✅ Événement {event_id} annulé: {reason}")
        
        return {
            "success": True,
            "event_id": event_id,
            "reason": reason,
            "message": f"✅ Rendez-vous annulé avec succès: {reason}"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur annulation: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de l'annulation: {str(e)}"
        }

def find_appointment_by_datetime(date_time: str, tolerance_minutes: int = 30) -> Dict:
    """
    Chercher un rendez-vous par date et heure approximative
    
    Args:
        date_time: Date et heure à chercher (ISO format)
        tolerance_minutes: Tolérance en minutes
    
    Returns:
        Dict avec l'événement trouvé ou erreur
    """
    try:
        service = get_google_calendar_service()
        
        # Parse la datetime de recherche
        search_datetime = datetime.fromisoformat(date_time.replace('Z', '+00:00'))
        
        # Définir la plage de recherche
        start_search = search_datetime - timedelta(minutes=tolerance_minutes)
        end_search = search_datetime + timedelta(minutes=tolerance_minutes)
        
        # Rechercher les événements
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_search.isoformat(),
            timeMax=end_search.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        if events:
            event = events[0]  # Prendre le premier trouvé
            return {
                "success": True,
                "event": event,
                "event_id": event['id'],
                "summary": event.get('summary', ''),
                "start": event['start'].get('dateTime', ''),
                "message": f"✅ Rendez-vous trouvé: {event.get('summary', '')}"
            }
        else:
            return {
                "success": False,
                "message": f"❌ Aucun rendez-vous trouvé autour de {date_time}"
            }
            
    except Exception as e:
        logger.error(f"❌ Erreur recherche rendez-vous: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }