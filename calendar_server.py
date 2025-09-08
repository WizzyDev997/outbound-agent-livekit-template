#!/usr/bin/env python3
"""
Serveur MCP Local pour Avendo AG - Gestion de Calendrier Google pour visites immobilières
"""
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from pathlib import Path
import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import asyncio
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from twilio.rest import Client

# Configuration du logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("calendar_server")

# Charger les variables d'environnement
load_dotenv(dotenv_path=Path(__file__).parent.parent / '.env')

# Initialiser le serveur MCP
mcp = FastMCP("Avendo AG Real Estate Calendar")

# CRÉNEAUX FIXES POUR VISITES IMMOBILIÈRES 2025
FIXED_PROPERTY_VIEWING_SLOTS = [
    {
        "id": "slot_1",
        "date": "2025-09-08",  # LUNDI 8 septembre 2025
        "start_time": "16:00",
        "end_time": "19:00",
        "max_participants": 5,
        "property": "3.5 Zimmer Attika-Wohnung Frenkendorf"
    },
    {
        "id": "slot_2", 
        "date": "2025-09-11",  # JEUDI 11 septembre 2025
        "start_time": "15:00",
        "end_time": "18:00",
        "max_participants": 5,
        "property": "3.5 Zimmer Attika-Wohnung Frenkendorf"
    },
    {
        "id": "slot_3",
        "date": "2025-09-13",  # SAMEDI 13 septembre 2025  
        "start_time": "10:00",
        "end_time": "12:00",
        "max_participants": 5,
        "property": "3.5 Zimmer Attika-Wohnung Frenkendorf"
    }
]

# Configuration Google Calendar
SCOPES = ['https://www.googleapis.com/auth/calendar']
CALENDAR_ID = '514fdf405f3ce6987cc7655dec3f33280270bccbf7211b302869e97650e22116@group.calendar.google.com'

def get_google_calendar_service():
    """
    Obtenir le service Google Calendar authentifié avec Service Account + OAuth fallback
    """
    try:
        # Essayer d'abord le Service Account (plus fiable pour les serveurs)
        service_account_file = os.path.join(os.path.dirname(__file__), 'service-account.json')
        
        if os.path.exists(service_account_file):
            logger.info("🔑 Utilisation du Service Account Google...")
            creds = service_account.Credentials.from_service_account_file(
                service_account_file, scopes=SCOPES)
            logger.info("✅ Service Account authentifié avec succès")
            return build('calendar', 'v3', credentials=creds)
        
        # Fallback vers OAuth si pas de Service Account
        logger.info("⚠️  Service Account non trouvé, utilisation d'OAuth...")
        
        google_creds = {
            "type": "authorized_user",
            "client_id": os.getenv('GOOGLE_CLIENT_ID'),
            "client_secret": os.getenv('GOOGLE_CLIENT_SECRET'),
            "refresh_token": os.getenv('GOOGLE_REFRESH_TOKEN')
        }
        
        if not all(google_creds.values()):
            missing = [k for k, v in google_creds.items() if not v]
            logger.error(f"❌ Variables OAuth manquantes: {missing}")
            raise Exception(f"❌ Variables OAuth manquantes: {missing}")
        
        logger.info(f"📋 Variables OAuth OK: client_id={google_creds['client_id'][:20]}..., client_secret={google_creds['client_secret'][:20]}..., refresh_token={google_creds['refresh_token'][:20]}...")
        creds = Credentials.from_authorized_user_info(google_creds, SCOPES)
        
        # Rafraîchir le token si nécessaire
        if creds and creds.expired and creds.refresh_token:
            logger.info("🔄 Rafraîchissement du token OAuth...")
            try:
                creds.refresh(Request())
                logger.info("✅ Token OAuth rafraîchi avec succès")
            except Exception as e:
                logger.error(f"❌ Erreur lors du rafraîchissement du token OAuth: {e}")
                raise Exception(f"❌ Erreur lors du rafraîchissement du token OAuth: {e}")
        
        if not creds or not creds.valid:
            logger.error("❌ Credentials OAuth invalides")
            raise Exception("❌ Credentials Google Calendar invalides.")
            
        return build('calendar', 'v3', credentials=creds)
        
    except Exception as e:
        logger.error(f"❌ Erreur d'authentification Google: {e}")
        raise Exception(f"❌ Erreur d'authentification Google: {e}")

def parse_datetime_string(date_str: str) -> datetime:
    """
    Parser une chaîne de date en datetime avec timezone Suisse
    Supporte les formats: "2024-06-21 14:00", "2024-06-21T14:00:00", etc.
    """
    from zoneinfo import ZoneInfo
    
    formats = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M"
    ]
    
    for fmt in formats:
        try:
            # Parser la date comme locale et ajouter timezone Suisse
            dt = datetime.strptime(date_str, fmt)
            return dt.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        except ValueError:
            continue
    
    raise ValueError(f"Format de date non reconnu: {date_str}")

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

def send_sms_to_clinic(message: str, visitor_name: str = "", clinic_phone: str = "+41764528399") -> Dict:
    """
    Envoyer une notification SMS à l'agence immobilière
    
    Args:
        message: Message à envoyer à l'agence
        visitor_name: Nom du visiteur (pour les logs)
        clinic_phone: Numéro de l'agence immobilière
    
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
            to=clinic_phone
        )
        
        logger.info(f"✅ SMS agence envoyé avec succès: {sms.sid} vers {clinic_phone}")
        return {
            "success": True,
            "sms_sid": sms.sid,
            "phone_number": clinic_phone,
            "message": f"✅ SMS agence envoyé avec succès vers {clinic_phone}"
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
    agency_result = send_sms_to_clinic(agency_message, visitor_name)
    
    return {
        "visitor_sms": visitor_result,
        "agency_sms": agency_result,
        "success": visitor_result.get("success", False) or agency_result.get("success", False),
        "message": f"Visiteur: {visitor_result.get('message', 'Erreur')} | Agence: {agency_result.get('message', 'Erreur')}"
    }

def count_participants_in_slot(slot_date: str, slot_start_time: str, slot_end_time: str) -> int:
    """
    Compter le nombre de participants déjà inscrits dans un créneau de visite
    
    Args:
        slot_date: Date du créneau (format: "YYYY-MM-DD")
        slot_start_time: Heure de début (format: "HH:MM")  
        slot_end_time: Heure de fin (format: "HH:MM")
    
    Returns:
        int: Nombre de participants déjà inscrits
    """
    try:
        service = get_google_calendar_service()
        
        # Construire les datetime pour la recherche
        from zoneinfo import ZoneInfo
        start_dt = datetime.strptime(f"{slot_date} {slot_start_time}", "%Y-%m-%d %H:%M")
        start_dt = start_dt.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        end_dt = datetime.strptime(f"{slot_date} {slot_end_time}", "%Y-%m-%d %H:%M")
        end_dt = end_dt.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        
        # Chercher les événements dans ce créneau
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_dt.isoformat(),
            timeMax=end_dt.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Compter seulement les événements de visite immobilière
        property_visits = 0
        for event in events:
            summary = event.get('summary', '')
            description = event.get('description', '')
            
            # DEBUG: Afficher tous les événements trouvés
            logger.info(f"🔍 Événement trouvé: '{summary}' - Description: '{description[:100]}...'")
            
            # Vérifier si c'est une visite immobilière (critères plus larges)
            if ('visite' in summary.lower() or 'besichtigung' in summary.lower() or 
                'immobilie' in summary.lower() or 'frenkendorf' in summary.lower() or
                'attika-wohnung' in description.lower() or 'avendo' in description.lower()):
                property_visits += 1
                logger.info(f"✅ Événement compté comme visite immobilière")
            else:
                logger.info(f"❌ Événement ignoré (pas une visite immobilière)")
        
        logger.info(f"📊 Créneau {slot_date} {slot_start_time}-{slot_end_time}: {property_visits} participants inscrits")
        return property_visits
        
    except Exception as e:
        logger.error(f"❌ Erreur comptage participants: {e}")
        return 0  # En cas d'erreur, considérer comme vide pour permettre les réservations (mode dégradé)

@mcp.tool()
def get_available_property_viewing_slots() -> Dict:
    """
    Obtenir les créneaux de visite immobilière disponibles (moins de 5 participants)
    
    Returns:
        Dict avec les créneaux disponibles pour proposition au candidat
    """
    logger.info("🏠 Vérification des créneaux de visite disponibles...")
    
    available_slots = []
    full_slots = []
    past_slots = []
    
    # Date actuelle pour validation
    from datetime import datetime, date
    today = date.today()
    
    for slot in FIXED_PROPERTY_VIEWING_SLOTS:
        # Vérifier que la date n'est pas dans le passé ou aujourd'hui
        slot_date = datetime.strptime(slot['date'], "%Y-%m-%d").date()
        
        if slot_date <= today:
            past_slots.append({
                **slot,
                "reason": "Date dans le passé ou aujourd'hui - non proposable"
            })
            logger.info(f"🚫 Créneau {slot['id']} ignoré: {slot['date']} (passé/aujourd'hui)")
            continue
        # Compter les participants actuels
        current_participants = count_participants_in_slot(
            slot['date'], 
            slot['start_time'], 
            slot['end_time']
        )
        
        slot_info = {
            "id": slot['id'],
            "date": slot['date'],
            "date_formatted": datetime.strptime(slot['date'], "%Y-%m-%d").strftime("%d.%m.%Y"),
            "weekday_de": datetime.strptime(slot['date'], "%Y-%m-%d").strftime("%A").replace(
                'Monday', 'Montag').replace('Tuesday', 'Dienstag').replace('Wednesday', 'Mittwoch').replace(
                'Thursday', 'Donnerstag').replace('Friday', 'Freitag').replace('Saturday', 'Samstag').replace('Sunday', 'Sonntag'),
            "start_time": slot['start_time'],
            "end_time": slot['end_time'],
            "duration_hours": (datetime.strptime(slot['end_time'], "%H:%M") - datetime.strptime(slot['start_time'], "%H:%M")).seconds // 3600,
            "current_participants": current_participants,
            "max_participants": slot['max_participants'],
            "spots_remaining": slot['max_participants'] - current_participants,
            "property": slot['property']
        }
        
        if current_participants < slot['max_participants']:
            available_slots.append(slot_info)
            logger.info(f"✅ {slot_info['weekday_de']} {slot_info['date_formatted']} {slot_info['start_time']}-{slot_info['end_time']}: {slot_info['spots_remaining']} places libres")
        else:
            full_slots.append(slot_info)
            logger.info(f"❌ {slot_info['weekday_de']} {slot_info['date_formatted']} {slot_info['start_time']}-{slot_info['end_time']}: COMPLET (5/5)")
    
    return {
        "available_slots": available_slots,
        "available_count": len(available_slots),
        "full_slots": full_slots,
        "full_count": len(full_slots),
        "past_slots": past_slots,
        "past_count": len(past_slots),
        "total_slots": len(FIXED_PROPERTY_VIEWING_SLOTS),
        "message": f"📅 {len(available_slots)} créneaux disponibles sur {len(FIXED_PROPERTY_VIEWING_SLOTS)} au total ({len(past_slots)} ignorés - dates passées)",
        "recommendation": "Proposer seulement les créneaux disponibles au candidat pour éviter toute déception"
    }

@mcp.tool()
def book_property_viewing(slot_id: str, visitor_name: str, visitor_phone: str, 
                         visitor_email: str = "", notes: str = "", preferred_time: str = "") -> Dict:
    """
    Réserver une visite immobilière dans l'un des créneaux fixes
    ACCEPTE LA RÉSERVATION MÊME SI LE CRÉNEAU SEMBLE OCCUPÉ (jusqu'à 5 participants)
    
    Args:
        slot_id: ID du créneau choisi ("slot_1", "slot_2" ou "slot_3")
        visitor_name: Nom complet du visiteur 
        visitor_phone: Téléphone du visiteur
        visitor_email: Email du visiteur (optionnel)
        notes: Notes supplémentaires
        preferred_time: Heure souhaitée par le candidat dans la plage du slot (format "HH:MM")
    
    Returns:
        Dict avec les détails de la réservation
    """
    logger.info(f"🏠 Tentative réservation visite: {visitor_name} - Créneau {slot_id}")
    
    # Trouver le créneau demandé
    selected_slot = None
    for slot in FIXED_PROPERTY_VIEWING_SLOTS:
        if slot['id'] == slot_id:
            selected_slot = slot
            break
    
    if not selected_slot:
        return {
            "success": False,
            "error": "Créneau non trouvé",
            "message": f"❌ Le créneau {slot_id} n'existe pas. Créneaux disponibles: slot_1, slot_2, slot_3"
        }
    
    try:
        # Vérifier le nombre de participants actuels
        current_participants = count_participants_in_slot(
            selected_slot['date'],
            selected_slot['start_time'], 
            selected_slot['end_time']
        )
        
        if current_participants >= selected_slot['max_participants']:
            return {
                "success": False,
                "error": "Créneau complet",
                "message": f"❌ Le créneau est complet ({current_participants}/5 participants). Proposer un autre créneau.",
                "current_participants": current_participants,
                "max_participants": selected_slot['max_participants']
            }
        
        service = get_google_calendar_service()
        
        # Construire les datetime - utiliser preferred_time si fourni et valide
        from zoneinfo import ZoneInfo
        
        # Valider et utiliser preferred_time si fourni
        final_start_time = selected_slot['start_time']  # par défaut
        if preferred_time:
            # Validation permissive : accepter toute heure dans la plage du slot
            try:
                slot_start = datetime.strptime(selected_slot['start_time'], "%H:%M").time()
                slot_end = datetime.strptime(selected_slot['end_time'], "%H:%M").time()
                preferred = datetime.strptime(preferred_time, "%H:%M").time()
                
                # Accepter toute heure dans la plage (même si visite dépasse légèrement)
                if slot_start <= preferred <= slot_end:
                    final_start_time = preferred_time
                    logger.info(f"✅ Utilisation heure préférée: {preferred_time} (dans plage {selected_slot['start_time']}-{selected_slot['end_time']})")
                else:
                    logger.warning(f"⚠️ Heure préférée {preferred_time} hors plage {selected_slot['start_time']}-{selected_slot['end_time']}, utilisation début du slot")
            except ValueError:
                logger.warning(f"⚠️ Format heure préférée invalide: {preferred_time}, utilisation début du slot")
        
        start_time = datetime.strptime(f"{selected_slot['date']} {final_start_time}", "%Y-%m-%d %H:%M")
        start_time = start_time.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        # Durée standard de 30 minutes pour chaque visite individuelle
        end_time = start_time + timedelta(minutes=30)
        
        # Créer l'événement
        event = {
            'summary': f'Besichtigung Attika-Wohnung - {visitor_name}',
            'description': f"""
Immobilienbesichtigung - Avendo AG

Besucher: {visitor_name}
Telefon: {visitor_phone}
E-Mail: {visitor_email}
Immobilie: {selected_slot['property']}
Adresse: Kapellenstrasse 2, 4402 Frenkendorf BL

Slod_ID: {selected_slot['id']} 
Participant: {current_participants + 1}/{selected_slot['max_participants']}

Notes: {notes}
            """.strip(),
            'start': {
                'dateTime': start_time.isoformat(),
                'timeZone': 'Europe/Zurich',
            },
            'end': {
                'dateTime': end_time.isoformat(),
                'timeZone': 'Europe/Zurich',
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 60},       # 1h avant
                ],
            },
        }
        
        # Insérer l'événement (FORCER LA CRÉATION MÊME S'IL Y A CONFLIT)
        created_event = service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        
        logger.info(f"✅ Visite réservée: {created_event['id']}")
        logger.info(f"   Visiteur: {visitor_name}")
        logger.info(f"   Date: {start_time.strftime('%d/%m/%Y à %H:%M')}")
        logger.info(f"   Créneau: {slot_id} - Participant {current_participants + 1}/{selected_slot['max_participants']}")
        
        # Envoyer SMS de confirmation en dual (visiteur + agence)
        visitor_sms_message = f"Hallo {visitor_name},\n\nIhre Besichtigung ist bestätigt:\n📅 {start_time.strftime('%d.%m.%Y um %H:%M')}\n🏠 {selected_slot['property']}\n📍 Kapellenstrasse 2, 4402 Frenkendorf BL\n\nWir freuen uns auf Sie!\nAvendo AG"
        
        agency_sms_message = f"🏠 NEUE BESICHTIGUNG\n\n👤 Besucher: {visitor_name}\n📞 Telefon: {visitor_phone}\n📧 E-Mail: {visitor_email}\n📅 Datum: {start_time.strftime('%d.%m.%Y um %H:%M')}\n🏠 Objekt: {selected_slot['property']}\n📍 Kapellenstrasse 2, 4402 Frenkendorf BL\n\nSlot: {slot_id} - Teilnehmer {current_participants + 1}/{selected_slot['max_participants']}\n\nAngemeldet über Avendo Website"
        
        sms_result = send_dual_sms(visitor_phone, visitor_sms_message, agency_sms_message, visitor_name)
        
        return {
            "success": True,
            "event_id": created_event['id'],
            "visitor_name": visitor_name,
            "slot_id": slot_id,
            "date": selected_slot['date'],
            "date_formatted": datetime.strptime(selected_slot['date'], "%Y-%m-%d").strftime("%d.%m.%Y"),
            "time": start_time.strftime("%H:%M"),
            "property": selected_slot['property'],
            "participant_number": current_participants + 1,
            "max_participants": selected_slot['max_participants'],
            "sms_sent": sms_result.get("success", False),
            "sms_details": sms_result.get("message", ""),
            "visitor_sms": sms_result.get("visitor_sms", {}),
            "agency_sms": sms_result.get("agency_sms", {}),
            "message": f"✅ Besichtigung bestätigt für {visitor_name} am {datetime.strptime(selected_slot['date'], '%Y-%m-%d').strftime('%d.%m.%Y')} um {start_time.strftime('%H:%M')} (Teilnehmer {current_participants + 1}/{selected_slot['max_participants']})" + (f" - SMS gesendet (Besucher+Agentur)" if sms_result.get("success") else f" - SMS Fehler: {sms_result.get('message', 'Unbekannter Fehler')}")
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur réservation visite: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur lors de la réservation: {str(e)}",
            "visitor_name": visitor_name,
            "slot_id": slot_id
        }

@mcp.tool()
def check_availability(date_time: str, duration_minutes: int = 30) -> Dict:
    """
    Vérifier la disponibilité pour un créneau donné
    
    Args:
        date_time: Date et heure souhaitées (format: "YYYY-MM-DD HH:MM")
        duration_minutes: Durée du rendez-vous en minutes (défaut: 30)
    
    Returns:
        Dict avec les informations de disponibilité
    """
    logger.info(f"🔍 Vérification disponibilité: {date_time} ({duration_minutes} min)")
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        start_time = parse_datetime_string(date_time)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Vérifier les conflits (avec timezone correcte)
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        available = len(events) == 0
        logger.info(f"📅 Disponibilité: {'✅ Libre' if available else f'❌ Occupé ({len(events)} conflits)'}")
        
        for event in events:
            logger.info(f"  - Conflit: {event.get('summary', 'Sans titre')}")
        
        return {
            "available": available,
            "requested_time": start_time.strftime("%Y-%m-%d %H:%M"),
            "requested_duration": duration_minutes,
            "conflicts": len(events),
            "conflict_details": [
                {
                    "summary": event.get('summary', 'Sans titre'),
                    "start": event['start'].get('dateTime', event['start'].get('date')),
                    "end": event['end'].get('dateTime', event['end'].get('date'))
                } for event in events
            ] if events else []
        }
        
    except Exception as e:
        return {
            "available": False,
            "error": str(e),
            "requested_time": date_time
        }

@mcp.tool()
def get_free_slots(date: str, start_hour: int = 9, end_hour: int = 17, duration_minutes: int = 30) -> Dict:
    """
    Obtenir les créneaux libres pour une journée donnée
    
    Args:
        date: Date au format "YYYY-MM-DD"
        start_hour: Heure de début (défaut: 9h)
        end_hour: Heure de fin (défaut: 17h)
        duration_minutes: Durée du rendez-vous en minutes (défaut: 30)
    
    Returns:
        Dict avec les créneaux libres
    """
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        target_date = datetime.strptime(date, "%Y-%m-%d").date()
        
        # Définir les heures de début et fin avec timezone Suisse
        from zoneinfo import ZoneInfo
        day_start = datetime.combine(target_date, datetime.min.time().replace(hour=start_hour))
        day_start = day_start.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        day_end = datetime.combine(target_date, datetime.min.time().replace(hour=end_hour))
        day_end = day_end.replace(tzinfo=ZoneInfo("Europe/Zurich"))
        
        # Récupérer tous les événements de la journée
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Calculer les créneaux libres
        free_slots = []
        current_time = day_start
        
        for event in events:
            event_start_str = event['start'].get('dateTime', event['start'].get('date'))
            event_start = datetime.fromisoformat(event_start_str.replace('Z', '+00:00'))
            # Convertir en timezone locale si nécessaire
            if event_start.tzinfo is None:
                event_start = event_start.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                event_start = event_start.astimezone(ZoneInfo("Europe/Zurich"))
            
            # Vérifier s'il y a de la place avant cet événement
            if current_time + timedelta(minutes=duration_minutes) <= event_start:
                while current_time + timedelta(minutes=duration_minutes) <= event_start:
                    free_slots.append(current_time.strftime("%H:%M"))
                    current_time += timedelta(minutes=30)  # Créneaux de 30 min
            
            # Mettre à jour l'heure courante après l'événement
            event_end_str = event['end'].get('dateTime', event['end'].get('date'))
            event_end = datetime.fromisoformat(event_end_str.replace('Z', '+00:00'))
            # Convertir en timezone locale si nécessaire
            if event_end.tzinfo is None:
                event_end = event_end.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                event_end = event_end.astimezone(ZoneInfo("Europe/Zurich"))
            current_time = max(current_time, event_end)
        
        # Ajouter les créneaux libres après le dernier événement
        while current_time + timedelta(minutes=duration_minutes) <= day_end:
            free_slots.append(current_time.strftime("%H:%M"))
            current_time += timedelta(minutes=30)
        
        return {
            "date": date,
            "free_slots": free_slots,
            "duration_minutes": duration_minutes,
            "total_slots": len(free_slots)
        }
        
    except Exception as e:
        return {
            "date": date,
            "free_slots": [],
            "error": str(e)
        }

@mcp.tool()
def book_appointment(date_time: str, patient_name: str, patient_phone: str = "+41000000000", 
                    treatment_type: str = "Besichtigung", duration_minutes: int = 30, 
                    notes: str = "", client_id: Optional[str] = None) -> Dict:
    """
    Réserver un rendez-vous de visite immobilière (VERSION LEGACY - Utiliser book_property_viewing de préférence)
    
    Args:
        date_time: Date et heure du rendez-vous (format: "YYYY-MM-DD HH:MM")
        patient_name: Nom complet du visiteur (nom et prénom)
        patient_phone: Téléphone du visiteur (optionnel, valeur par défaut si non fourni)
        treatment_type: Type de visite (défaut: "Besichtigung")
        duration_minutes: Durée en minutes (défaut: 30)
        notes: Notes supplémentaires
        client_id: ID client généré automatiquement
    
    Returns:
        Dict avec les détails de la réservation
    """
    logger.info(f"📝 Tentative de réservation: {patient_name} - {date_time} - {treatment_type}")
    try:
        service = get_google_calendar_service()
        
        # Parser la date
        start_time = parse_datetime_string(date_time)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Vérifier d'abord la disponibilité
        availability = check_availability(date_time, duration_minutes)
        if not availability.get('available', False):
            return {
                "success": False,
                "error": "Créneau non disponible",
                "conflicts": availability.get('conflicts', 0),
                "conflict_details": availability.get('conflict_details', []),
                "message": f"❌ Ce créneau est déjà occupé. {availability.get('conflicts', 0)} rendez-vous en conflit."
            }
        
        # Créer l'événement
        event = {
            'summary': f'{treatment_type} - {patient_name}',
            'description': f"""
Cabinet Médical - Rendez-vous

Patient: {patient_name}
Téléphone: {patient_phone}
Raison de consultation: {treatment_type}
Durée: {duration_minutes} minutes
ID Client: {client_id or 'Non spécifié'}

Notes: {notes}
            """.strip(),
            'start': {
                'dateTime': start_time.isoformat(),
                'timeZone': 'Europe/Paris',
            },
            'end': {
                'dateTime': end_time.isoformat(),
                'timeZone': 'Europe/Paris',
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 60},       # 1h avant
                ],
            },
        }
        
        # Ajouter les attendees seulement si on utilise OAuth (pas Service Account)
        service_account_file = os.path.join(os.path.dirname(__file__), 'service-account.json')
        if not os.path.exists(service_account_file):
            # Utilisation d'OAuth - on peut ajouter des attendees
            event['attendees'] = [
                {'email': 'abdonline09@gmail.com', 'displayName': patient_name}
            ]
            event['reminders']['overrides'].append({'method': 'email', 'minutes': 24 * 60})  # 24h avant
        
        # Insérer l'événement
        created_event = service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        
        logger.info(f"✅ Rendez-vous créé avec succès: {created_event['id']}")
        logger.info(f"   Patient: {patient_name}")
        logger.info(f"   Date/Heure: {start_time.strftime('%d/%m/%Y à %H:%M')}")
        logger.info(f"   Consultation: {treatment_type}")
        
        return {
            "success": True,
            "event_id": created_event['id'],
            "patient_name": patient_name,
            "date_time": start_time.strftime("%Y-%m-%d %H:%M"),
            "treatment_type": treatment_type,
            "duration_minutes": duration_minutes,
            "message": f"✅ Rendez-vous confirmé pour {patient_name} le {start_time.strftime('%d/%m/%Y à %H:%M')}"
        }
        
    except HttpError as e:
        if e.resp.status == 409:
            return {
                "success": False,
                "error": "Conflit de calendrier",
                "message": f"❌ Un conflit s'est produit lors de la réservation. Le créneau pourrait déjà être pris.",
                "patient_name": patient_name,
                "requested_time": date_time
            }
        else:
            return {
                "success": False,
                "error": f"Erreur Google Calendar: {e.resp.status}",
                "message": f"❌ Erreur lors de la réservation: {str(e)}",
                "patient_name": patient_name,
                "requested_time": date_time
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"❌ Erreur inattendue: {str(e)}",
            "patient_name": patient_name,
            "requested_time": date_time
        }

@mcp.tool()
def get_appointments_by_client_id(client_id: str, days_ahead: int = 21) -> Dict:
    """
    Récupérer les rendez-vous d'un client par son ID unique
    
    Args:
        client_id: ID unique du client (format: "client_001")
        days_ahead: Nombre de jours à rechercher (défaut: 21 = 3 semaines)
    
    Returns:
        Dict avec les rendez-vous trouvés pour ce client
    """
    logger.info(f"🔍 Recherche rendez-vous pour client ID: {client_id}")
    try:
        service = get_google_calendar_service()
        
        # Définir la période de recherche
        from zoneinfo import ZoneInfo
        start_time = datetime.now(ZoneInfo("Europe/Zurich"))
        end_time = start_time + timedelta(days=days_ahead)
        
        # Récupérer tous les événements de la période
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        client_appointments = []
        
        # Filtrer les événements qui contiennent l'ID client
        for event in events:
            description = event.get('description', '')
            
            # Rechercher l'ID client dans la description
            if f"ID Client: {client_id}" in description:
                start_str = event['start'].get('dateTime', event['start'].get('date'))
                start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                
                # Extraire les informations du patient depuis la description
                patient_info = ""
                patient_name = "Patient inconnu"
                if description:
                    lines = description.split('\n')
                    for line in lines:
                        if line.strip().startswith('Patient:'):
                            patient_name = line.strip().replace('Patient:', '').strip()
                            patient_info += line.strip() + " | "
                        elif line.strip().startswith('Téléphone:'):
                            patient_info += line.strip() + " | "
                
                appointment_info = {
                    "event_id": event['id'],
                    "summary": event.get('summary', ''),
                    "patient_name": patient_name,
                    "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                    "start_date": start_dt.strftime("%d/%m/%Y"),
                    "start_time": start_dt.strftime("%H:%M"),
                    "patient_info": patient_info.rstrip(" | "),
                    "client_id": client_id,
                    "description": description[:200] + "..." if len(description) > 200 else description
                }
                
                client_appointments.append(appointment_info)
        
        logger.info(f"📅 {len(client_appointments)} rendez-vous trouvés pour client {client_id}")
        for apt in client_appointments[:3]:  # Log les 3 premiers
            logger.info(f"   - {apt['start_date']} à {apt['start_time']}: {apt['summary']}")
        
        return {
            "client_id": client_id,
            "search_period": f"{days_ahead} jours",
            "appointments_found": len(client_appointments),
            "appointments": client_appointments,
            "message": f"📅 {len(client_appointments)} rendez-vous trouvés pour le client {client_id} dans les {days_ahead} prochains jours"
        }
        
    except Exception as e:
        return {
            "client_id": client_id,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

@mcp.tool()
def get_patient_appointments(last_name: str, birth_date: str = None, days_ahead: int = 21) -> Dict:
    """
    Récupérer les rendez-vous d'un patient dans les prochaines semaines
    
    Args:
        last_name: Nom de famille du patient
        birth_date: Date de naissance (format: "YYYY-MM-DD", optionnel)
        days_ahead: Nombre de jours à rechercher (défaut: 21 = 3 semaines)
    
    Returns:
        Dict avec les rendez-vous trouvés pour ce patient
    """
    logger.info(f"🔍 Recherche rendez-vous pour: {last_name} (naissance: {birth_date or 'non spécifiée'})")
    try:
        service = get_google_calendar_service()
        
        # Définir la période de recherche
        from zoneinfo import ZoneInfo
        start_time = datetime.now(ZoneInfo("Europe/Zurich"))
        end_time = start_time + timedelta(days=days_ahead)
        
        # Récupérer tous les événements de la période
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_time.isoformat(),
            timeMax=end_time.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        patient_appointments = []
        
        # Filtrer les événements qui contiennent le nom du patient
        for event in events:
            summary = event.get('summary', '')
            description = event.get('description', '')
            
            # Rechercher le nom de famille dans le titre ou la description
            if last_name.lower() in summary.lower() or last_name.lower() in description.lower():
                start_str = event['start'].get('dateTime', event['start'].get('date'))
                start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                
                # Extraire les informations du patient depuis la description
                patient_info = ""
                client_id_found = None
                if description:
                    lines = description.split('\n')
                    for line in lines:
                        if line.strip().startswith('Patient:') or line.strip().startswith('Téléphone:'):
                            patient_info += line.strip() + " | "
                        elif line.strip().startswith('ID Client:'):
                            client_id_found = line.strip().replace('ID Client:', '').strip()
                            if client_id_found != 'Non spécifié':
                                patient_info += f"ID: {client_id_found} | "
                
                appointment_info = {
                    "event_id": event['id'],
                    "summary": summary,
                    "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                    "start_date": start_dt.strftime("%d/%m/%Y"),
                    "start_time": start_dt.strftime("%H:%M"),
                    "patient_info": patient_info.rstrip(" | "),
                    "client_id": client_id_found,
                    "description": description[:200] + "..." if len(description) > 200 else description
                }
                
                # Si date de naissance fournie, vérifier dans la description
                if birth_date:
                    if birth_date in description or birth_date.replace('-', '/') in description:
                        appointment_info["birth_date_match"] = True
                        patient_appointments.insert(0, appointment_info)  # Prioriser les correspondances exactes
                    else:
                        appointment_info["birth_date_match"] = False
                        patient_appointments.append(appointment_info)
                else:
                    patient_appointments.append(appointment_info)
        
        logger.info(f"📅 {len(patient_appointments)} rendez-vous trouvés pour {last_name}")
        for apt in patient_appointments[:3]:  # Log les 3 premiers
            logger.info(f"   - {apt['start_date']} à {apt['start_time']}: {apt['summary']}")
        
        return {
            "patient_name": last_name,
            "birth_date": birth_date,
            "search_period": f"{days_ahead} jours",
            "appointments_found": len(patient_appointments),
            "appointments": patient_appointments,
            "message": f"📅 {len(patient_appointments)} rendez-vous trouvés pour {last_name} dans les {days_ahead} prochains jours"
        }
        
    except Exception as e:
        return {
            "patient_name": last_name,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

@mcp.tool()
def cancel_appointment(event_id: str, reason: str = "") -> Dict:
    """
    Annuler un rendez-vous
    
    Args:
        event_id: ID de l'événement Google Calendar
        reason: Raison de l'annulation
    
    Returns:
        Dict avec le statut de l'annulation
    """
    logger.info(f"🗑️ Tentative d'annulation: {event_id} (raison: {reason})")
    try:
        service = get_google_calendar_service()
        
        # Récupérer d'abord les détails de l'événement pour confirmation
        try:
            event = service.events().get(calendarId=CALENDAR_ID, eventId=event_id).execute()
            
            patient_name = "Patient inconnu"
            appointment_date = "Date inconnue"
            
            if event:
                summary = event.get('summary', '')
                if '- ' in summary:
                    patient_name = summary.split('- ')[-1]
                
                start = event['start'].get('dateTime', event['start'].get('date'))
                if start:
                    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                    appointment_date = start_dt.strftime("%d/%m/%Y à %H:%M")
            
        except Exception as e:
            logger.warning(f"⚠️ Impossible de récupérer les détails: {e}")
        
        # Supprimer l'événement
        service.events().delete(calendarId=CALENDAR_ID, eventId=event_id).execute()
        
        logger.info(f"✅ Rendez-vous annulé: {patient_name} - {appointment_date}")
        
        return {
            "success": True,
            "event_id": event_id,
            "patient_name": patient_name,
            "appointment_date": appointment_date,
            "reason": reason,
            "message": f"✅ Rendez-vous de {patient_name} le {appointment_date} annulé avec succès"
        }
        
    except Exception as e:
        logger.error(f"❌ Erreur annulation: {e}")
        return {
            "success": False,
            "error": str(e),
            "event_id": event_id,
            "message": f"❌ Erreur lors de l'annulation: {str(e)}"
        }

@mcp.tool()
def get_appointment_by_datetime(date_time: str, tolerance_minutes: int = 15) -> Dict:
    """
    Rechercher un rendez-vous par date et heure exactes (pour annulation rapide)
    
    Args:
        date_time: Date et heure du rendez-vous (format: "YYYY-MM-DD HH:MM" ou "DD/MM/YYYY HH:MM")
        tolerance_minutes: Tolérance en minutes pour la recherche (défaut: 15 min)
    
    Returns:
        Dict avec le(s) rendez-vous trouvé(s) à cette date/heure
    """
    logger.info(f"🔍 Recherche RDV par date/heure: {date_time} (±{tolerance_minutes}min)")
    try:
        service = get_google_calendar_service()
        
        # Parser la date - supporter plusieurs formats
        from zoneinfo import ZoneInfo
        try:
            # Essayer format DD/MM/YYYY HH:MM
            if '/' in date_time:
                base_time = datetime.strptime(date_time, "%d/%m/%Y %H:%M")
                base_time = base_time.replace(tzinfo=ZoneInfo("Europe/Zurich"))
            else:
                # Format YYYY-MM-DD HH:MM
                base_time = parse_datetime_string(date_time)
        except Exception as e:
            logger.error(f"Erreur parsing date {date_time}: {e}")
            # Fallback sur parse_datetime_string
            base_time = parse_datetime_string(date_time)
        
        # Définir la fenêtre de recherche avec tolérance
        start_search = base_time - timedelta(minutes=tolerance_minutes)
        end_search = base_time + timedelta(minutes=tolerance_minutes)
        
        # Récupérer les événements dans cette fenêtre
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=start_search.isoformat(),
            timeMax=end_search.isoformat(),
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        matching_appointments = []
        
        for event in events:
            start_str = event['start'].get('dateTime', event['start'].get('date'))
            start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
            
            # Extraire informations patient
            summary = event.get('summary', '')
            description = event.get('description', '')
            patient_name = "Patient inconnu"
            
            if '- ' in summary:
                patient_name = summary.split('- ')[-1]
            elif description:
                lines = description.split('\n')
                for line in lines:
                    if line.strip().startswith('Patient:'):
                        patient_name = line.strip().replace('Patient:', '').strip()
                        break
            
            appointment_info = {
                "event_id": event['id'],
                "summary": summary,
                "patient_name": patient_name,
                "start_datetime": start_dt.strftime("%Y-%m-%d %H:%M"),
                "start_date": start_dt.strftime("%d/%m/%Y"),
                "start_time": start_dt.strftime("%H:%M"),
                "description": description[:200] + "..." if len(description) > 200 else description,
                "exact_match": abs((start_dt - base_time).total_seconds()) < 60  # Correspondance exacte < 1min
            }
            
            matching_appointments.append(appointment_info)
        
        # Trier par correspondance exacte en premier
        matching_appointments.sort(key=lambda x: (not x['exact_match'], abs((datetime.fromisoformat(x['start_datetime'] + ':00+01:00') - base_time).total_seconds())))
        
        logger.info(f"📅 {len(matching_appointments)} RDV trouvés pour {date_time}")
        for apt in matching_appointments:
            match_type = "EXACT" if apt['exact_match'] else "PROCHE"
            logger.info(f"   - [{match_type}] {apt['start_date']} à {apt['start_time']}: {apt['patient_name']}")
        
        return {
            "search_datetime": date_time,
            "tolerance_minutes": tolerance_minutes,
            "appointments_found": len(matching_appointments),
            "appointments": matching_appointments,
            "message": f"📅 {len(matching_appointments)} rendez-vous trouvés pour {date_time} (±{tolerance_minutes}min)"
        }
        
    except Exception as e:
        return {
            "search_datetime": date_time,
            "appointments_found": 0,
            "appointments": [],
            "error": str(e),
            "message": f"❌ Erreur lors de la recherche: {str(e)}"
        }

if __name__ == "__main__":
    print("🏠 Serveur MCP Avendo AG démarré")
    print("📅 Fonctions disponibles:")
    print("  🏠 VISITES IMMOBILIÈRES (NOUVELLES FONCTIONS):")
    print("     - get_available_property_viewing_slots: Vérifier les créneaux disponibles intelligemment")  
    print("     - book_property_viewing: Réserver une visite (slot_id, nom, téléphone)")
    print("  📋 FONCTIONS GÉNÉRALES:")
    print("     - check_availability: Vérifier la disponibilité")
    print("     - get_free_slots: Obtenir les créneaux libres")  
    print("     - book_appointment: Réserver un rendez-vous (LEGACY)")
    print("     - cancel_appointment: Annuler un rendez-vous")
    print("     - get_appointment_by_datetime: Rechercher un RDV par date et heure exactes")
    print(f"📋 Calendrier configuré: {CALENDAR_ID}")
    print("🎯 CRÉNEAUX FIXES 2025:")
    for slot in FIXED_PROPERTY_VIEWING_SLOTS:
        date_formatted = datetime.strptime(slot['date'], "%Y-%m-%d").strftime("%d.%m.%Y")
        weekday = datetime.strptime(slot['date'], "%Y-%m-%d").strftime("%A")
        print(f"     - {slot['id']}: {weekday} {date_formatted} {slot['start_time']}-{slot['end_time']} (max {slot['max_participants']} personnes)")
    mcp.run() 