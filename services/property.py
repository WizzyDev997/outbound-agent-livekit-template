"""
Service de gestion des propriétés immobilières pour Avendo AG
Configuration des créneaux de visite et logique métier
"""
from datetime import datetime, date
from typing import Dict, List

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

def get_property_info() -> Dict:
    """
    Informations détaillées sur la propriété Avendo
    
    Returns:
        Dict avec toutes les informations de la propriété
    """
    return {
        "title": "3.5 Zimmer Attika-Wohnung",
        "location": "Kapellenstrasse 2, 4402 Frenkendorf BL",
        "surface": "96.6 m² Nettowohnfläche",
        "rooms": "3.5 Zimmer",
        "bathrooms": 2,
        "terrace": "50.4 m² große Terrasse",
        "price": "CHF 1,200,000 (inklusive Tiefgaragenplatz und Carport)",
        "features": [
            "Moderne Küche mit Induktionskochfeld",
            "Dampfabzug und Kombi-Steamer",
            "Elektrische Rafflamellenstoren",
            "Wärmepumpe (nachhaltige Technologie)",
            "Hochwertige Holz-Alu-Fenster",
            "Lift im Gebäude"
        ]
    }

def get_available_slots(current_date: date = None) -> List[Dict]:
    """
    Obtenir les créneaux disponibles (futurs uniquement)
    
    Args:
        current_date: Date actuelle (pour tests, sinon date.today())
    
    Returns:
        List des créneaux disponibles
    """
    if current_date is None:
        current_date = date.today()
    
    available_slots = []
    
    for slot in FIXED_PROPERTY_VIEWING_SLOTS:
        slot_date = datetime.strptime(slot['date'], "%Y-%m-%d").date()
        
        # Ignorer les dates passées ou d'aujourd'hui
        if slot_date <= current_date:
            continue
            
        # Ajouter les informations formatées
        slot_info = {
            **slot,
            "date_formatted": slot_date.strftime("%d.%m.%Y"),
            "weekday_de": get_german_weekday(slot_date),
            "is_available": True  # TODO: Intégrer avec le système de comptage
        }
        
        available_slots.append(slot_info)
    
    return available_slots

def get_german_weekday(date_obj: date) -> str:
    """
    Obtenir le nom du jour de la semaine en allemand
    
    Args:
        date_obj: Date object
    
    Returns:
        Nom du jour en allemand
    """
    weekdays = {
        0: "Montag",
        1: "Dienstag", 
        2: "Mittwoch",
        3: "Donnerstag",
        4: "Freitag",
        5: "Samstag",
        6: "Sonntag"
    }
    
    return weekdays[date_obj.weekday()]

def find_slot_by_id(slot_id: str) -> Dict | None:
    """
    Trouver un créneau par son ID
    
    Args:
        slot_id: ID du créneau à chercher
    
    Returns:
        Créneau trouvé ou None
    """
    for slot in FIXED_PROPERTY_VIEWING_SLOTS:
        if slot['id'] == slot_id:
            return slot
    
    return None

def format_slot_for_agent(slot: Dict) -> str:
    """
    Formater un créneau pour l'agent vocal (prononciation naturelle)
    
    Args:
        slot: Dict du créneau
    
    Returns:
        String formaté pour l'agent
    """
    slot_date = datetime.strptime(slot['date'], "%Y-%m-%d").date()
    weekday = get_german_weekday(slot_date)
    
    # Ordinaux allemands pour les jours
    day = slot_date.day
    if day == 1:
        day_str = "erste"
    elif day == 2:
        day_str = "zweite"  
    elif day == 3:
        day_str = "dritte"
    elif day in [7, 17, 27]:
        day_str = f"{day}te"
    elif day in [8, 18, 28]:
        day_str = f"{day}te"
    else:
        day_str = f"{day}te"
    
    # Mois en allemand
    months_german = {
        1: "Januar", 2: "Februar", 3: "März", 4: "April", 5: "Mai", 6: "Juni",
        7: "Juli", 8: "August", 9: "September", 10: "Oktober", 11: "November", 12: "Dezember"
    }
    
    month_name = months_german[slot_date.month]
    
    # Format naturel pour l'agent
    return f"{weekday}, der {day_str} {month_name}, zwischen {format_time_natural(slot['start_time'])} bis {format_time_natural(slot['end_time'])} verfügbar"

def format_time_natural(time_str: str) -> str:
    """
    Formater une heure naturellement en allemand
    
    Args:
        time_str: Heure au format "HH:MM"
    
    Returns:
        Heure formatée naturellement
    """
    hour, minute = map(int, time_str.split(':'))
    
    if minute == 0:
        return f"{hour} Uhr"
    elif minute == 30:
        return f"{hour} Uhr dreißig"
    else:
        return f"{hour} Uhr {minute:02d}"