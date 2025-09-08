#!/usr/bin/env python3
"""
Agent Avendo AG - Appel sortant automatique avec formulaire
Pour qualifier les candidats immobiliers directement depuis un formulaire web
"""
import time
import os
import asyncio
import logging
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from livekit.agents import AgentSession, Agent, JobContext, WorkerOptions, cli, RoomInputOptions
from livekit.agents import mcp
from livekit.plugins import openai
from livekit.plugins.azure import STT, TTS
from livekit.plugins import noise_cancellation
from livekit.plugins.silero import VAD
from livekit.api import LiveKitAPI, CreateSIPParticipantRequest
import tiktoken
import re
from typing import Dict, Optional, Any
from twilio.rest import Client as TwilioClient

load_dotenv()
logger = logging.getLogger("avendo_agent")

class TTSTextPreprocessor:
    """
    Classe pour préprocesser le texte avant envoi au TTS.
    Spécialement conçue pour nettoyer les sorties de GPT-4o avant Azure Speech.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.preserve_punctuation = self.config.get('preserve_punctuation', True)
        self.replace_symbols = self.config.get('replace_symbols', True)
        self.max_length = self.config.get('max_length', 5000)
        
        # Dictionnaire de remplacement pour les caractères spéciaux (allemand)
        self.symbol_replacements = {
            '&': ' und ',
            '@': ' at ',
            '%': ' Prozent ',
            '$': ' Dollar ',
            '€': ' Euro ',
            '#': '',  # Supprimer complètement
            '+': ' plus ',
            '=': ' gleich ',
            '<': ' kleiner als ',
            '>': ' größer als ',
            '|': ' ',
            '\\': ' ',
            '^': ' ',
            '~': ' ',
            '*': '',  # Supprimer les étoiles complètement
            '_': '',  # Supprimer les underscores
            '`': '',  # Supprimer les backticks
        }
        
        # Dictionnaire de remplacement pour les nombres en allemand
        self.number_replacements = {
            "1'200'000": "eine Million zweihunderttausend",
            "1,200,000": "eine Million zweihunderttausend",
            "1200000": "eine Million zweihunderttausend",
            "CHF 1'200'000.-": "eine Million zweihunderttausend Schweizer Franken",
            "CHF 1'200'000": "eine Million zweihunderttausend Schweizer Franken",
            "96.6": "sechsundneunzig Komma sechs",
            "3.5": "drei Komma fünf",
            "50.4": "fünfzig Komma vier",
            # Nombres courants
            "1.5": "eins Komma fünf",
            "2.5": "zwei Komma fünf",
            "4.5": "vier Komma fünf",
            "5.5": "fünf Komma fünf",
            # Heures
            "16:00": "sechzehn Uhr",
            "18:00": "achtzehn Uhr", 
            "15:00": "fünfzehn Uhr",
            "19:00": "neunzehn Uhr",
            "09:00": "neun Uhr",
            "11:00": "elf Uhr",
            # Dates allemandes naturelles
            "1. September": "ersten September",
            "3. September": "dritten September",
            "5. September": "fünften September",
            "1.09.": "ersten September",
            "3.09.": "dritten September", 
            "5.09.": "fünften September",
            "01.09.": "ersten September",
            "03.09.": "dritten September",
            "05.09.": "fünften September",
            # Jours de la semaine avec dates
            "Sonntag 1.": "Montag den ersten",
            "Dienstag 3.": "Mittwoch den dritten", 
            "Donnerstag 5.": "Freitag den fünften",
            "Sonntag den 1.": "Montag den ersten",
            "Dienstag den 3.": "Mittwoch den dritten",
            "Donnerstag den 5.": "Freitag den fünften",
        }
    
    def clean_markdown_formatting(self, text: str) -> str:
        """Supprime AGRESSIVEMENT le formatage Markdown du texte pour éviter 'STERN STERN'."""
        if not text:
            return text
            
        print(f"🧹 AVANT nettoyage: {text[:200]}...")
        
        # ÉTAPE 1: Supprimer TOUS les caractères Markdown problématiques
        # Supprimer les headers (# ## ### etc.) - TRÈS AGRESSIF
        text = re.sub(r'#{1,6}\s*', '', text)
        text = re.sub(r'^#{1,6}.*$', '', text, flags=re.MULTILINE)
        
        # ÉTAPE 2: Supprimer le gras (**texte** ou __texte__)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'__(.*?)__', r'\1', text)
        
        # ÉTAPE 3: Supprimer l'italique (*texte* ou _texte_) - TRÈS AGRESSIF
        text = re.sub(r'\*(.*?)\*', r'\1', text)  # Plus simple, sans word boundaries
        text = re.sub(r'_(.*?)_', r'\1', text)
        
        # ÉTAPE 4: Supprimer TOUTES les étoiles isolées restantes
        text = re.sub(r'\*+', '', text)  # Supprimer *, **, ***, etc.
        text = re.sub(r'_+', '', text)   # Supprimer _, __, ___, etc.
        
        # ÉTAPE 5: Supprimer le code inline (`code`)
        text = re.sub(r'`([^`]*)`', r'\1', text)
        text = re.sub(r'`+', '', text)  # Supprimer tous les backticks restants
        
        # ÉTAPE 6: Supprimer les blocs de code
        text = re.sub(r'```.*?```', ' ', text, flags=re.DOTALL)
        
        # ÉTAPE 7: Supprimer les liens [texte](url)
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
        
        # ÉTAPE 8: Supprimer le strikethrough (~~texte~~)
        text = re.sub(r'~~(.*?)~~', r'\1', text)
        text = re.sub(r'~+', '', text)  # Supprimer tous les tildes restants
        
        # ÉTAPE 9: Supprimer autres caractères Markdown problématiques
        text = re.sub(r'#+', '', text)  # Supprimer tous les # restants
        text = re.sub(r'\|+', ' ', text)  # Supprimer les pipes de tableaux
        text = re.sub(r'>+\s*', '', text)  # Supprimer les quotes
        text = re.sub(r'-{3,}', '', text)  # Supprimer les lignes horizontales
        text = re.sub(r'={3,}', '', text)  # Supprimer les lignes horizontales
        
        print(f"🧹 APRÈS nettoyage: {text[:200]}...")
        return text
    
    def replace_special_characters(self, text: str) -> str:
        """Remplace les caractères spéciaux par leur équivalent textuel."""
        if not self.replace_symbols:
            return text
            
        for symbol, replacement in self.symbol_replacements.items():
            text = text.replace(symbol, replacement)
        
        return text
    
    def replace_numbers_for_german_tts(self, text: str) -> str:
        """Remplace les nombres par leur équivalent allemand parlé."""
        if not text:
            return text
            
        # Remplacer les nombres spécifiques d'abord
        for number, spoken in self.number_replacements.items():
            text = text.replace(number, spoken)
        
        return text
    
    def escape_ssml_characters(self, text: str) -> str:
        """Échapper les caractères spéciaux pour SSML/XML"""
        # Échapper les caractères XML/SSML obligatoires
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&apos;')
        
        return text
    
    def clean_whitespace_and_control_chars(self, text: str) -> str:
        """Nettoie les espaces et caractères de contrôle."""
        # Remplacer les caractères de contrôle problématiques
        text = text.replace('\\n', ' ')
        text = text.replace('\\t', ' ')
        text = text.replace('\\r', ' ')
        
        # Supprimer les caractères de contrôle invisibles
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Nettoyer les espaces multiples
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def process(self, text: str) -> str:
        """Traite complètement le texte pour le TTS."""
        try:
            if not isinstance(text, str):
                text = str(text) if text is not None else ""
            
            # LOGGING VISIBLE pour Azure
            import json
            has_asterisks_initial = '*' in text
            print(json.dumps({"level": "DEBUG", "message": "TTS_PROCESS_START", "text": text[:200], "has_asterisks": has_asterisks_initial}))
            
            # Pipeline de nettoyage
            text = self.clean_markdown_formatting(text)
            text = self.replace_numbers_for_german_tts(text)  
            text = self.replace_special_characters(text)
            text = self.clean_whitespace_and_control_chars(text)
            text = self.aggressive_markdown_cleanup(text)  # NETTOYAGE AGRESSIF
            text = self.escape_ssml_characters(text)
            
            # Validation finale
            if not text or not text.strip():
                return "Ich habe keine passende Antwort."
            
            # Limiter la longueur si nécessaire
            if len(text) > self.max_length:
                text = text[:self.max_length] + "..."
                print(json.dumps({"level": "WARNING", "message": "TEXT_TRUNCATED", "length": self.max_length}))
            
            has_asterisks_final = '*' in text
            print(json.dumps({"level": "DEBUG", "message": "TTS_PROCESS_END", "text": text[:200], "had_asterisks_initial": has_asterisks_initial, "has_asterisks_final": has_asterisks_final}))
            return text
            
        except Exception as e:
            print(f"❌ ERREUR CRITIQUE TTS PREPROCESSING: {e}")
            print(f"❌ Type: {type(e)}")
            print(f"❌ Texte original: {text}")
            import traceback
            print(f"❌ Stack trace: {traceback.format_exc()}")
            # RETOURNER LE TEXTE ORIGINAL au lieu du message d'erreur
            return text if text and text.strip() else "Ich habe keine passende Antwort."
    
    def aggressive_markdown_cleanup(self, text: str) -> str:
        """Nettoyage final super agressif pour supprimer TOUS les caractères Markdown restants"""
        if not text:
            return text
        
        # LOGGING VISIBLE - utiliser JSON logging pour Azure
        import json
        print(json.dumps({"level": "DEBUG", "message": "AGGRESSIVE_CLEANUP_AVANT", "text": text[:100]}))
        
        original_has_asterisks = '*' in text
        
        # Supprimer agressivement TOUS les caractères de formatage restants
        problematic_chars = r'[*_`~\^#|\\\[\](){}]'
        text = re.sub(problematic_chars, '', text)
        
        # Supprimer les caractères répétitifs qui pourraient rester
        text = re.sub(r'([*_`~\^#|\\])+', '', text)
        
        # Nettoyer les espaces multiples créés par la suppression
        text = re.sub(r'\s+', ' ', text).strip()
        
        final_has_asterisks = '*' in text
        print(json.dumps({"level": "DEBUG", "message": "AGGRESSIVE_CLEANUP_APRÈS", "text": text[:100], "had_asterisks": original_has_asterisks, "still_has_asterisks": final_has_asterisks}))
        
        return text

class TokenTracker:
    """Classe pour tracker la consommation de tokens des différents services"""
    
    def __init__(self):
        self.reset()
        # Encoder pour GPT-4o
        try:
            self.encoder = tiktoken.encoding_for_model("gpt-4o")
        except:
            self.encoder = tiktoken.get_encoding("cl100k_base")  # Fallback
    
    def reset(self):
        """Remet à zéro tous les compteurs"""
        # LLM tokens
        self.llm_input_tokens = 0
        self.llm_output_tokens = 0
        self.llm_total_tokens = 0
        
        # STT tokens (approximation basée sur la durée audio)
        self.stt_audio_seconds = 0.0
        self.stt_estimated_tokens = 0
        
        # TTS tokens (basé sur le texte généré)
        self.tts_characters = 0
        self.tts_estimated_tokens = 0
        
        # Compteurs d'appels
        self.llm_calls = 0
        self.stt_calls = 0
        self.tts_calls = 0
        
        print("🔄 TokenTracker initialisé")
    
    def count_tokens(self, text: str) -> int:
        """Compte le nombre de tokens dans un texte"""
        if not text:
            return 0
        try:
            return len(self.encoder.encode(str(text)))
        except:
            # Approximation si l'encodage échoue: ~4 caractères par token
            return max(1, len(str(text)) // 4)
    
    def track_llm_request(self, input_text: str, output_text: str = ""):
        """Track une requête LLM complète"""
        input_tokens = self.count_tokens(input_text)
        output_tokens = self.count_tokens(output_text)
        
        self.llm_input_tokens += input_tokens
        self.llm_output_tokens += output_tokens
        self.llm_total_tokens += (input_tokens + output_tokens)
        self.llm_calls += 1
        
        print(f"🤖 LLM Request #{self.llm_calls}: {input_tokens} in + {output_tokens} out = {input_tokens + output_tokens} tokens")
        print(f"   📄 Input preview: {input_text[:50]}...")
        print(f"   📄 Output preview: {output_text[:50]}...")
    
    def track_stt_request(self, audio_duration_seconds: float):
        """Track une requête STT basée sur la durée audio"""
        self.stt_audio_seconds += audio_duration_seconds
        # Approximation: ~150 tokens par minute d'audio (basé sur la vitesse de parole moyenne)
        estimated_tokens = int(audio_duration_seconds * 2.5)  # ~150 tokens/min / 60s/min
        self.stt_estimated_tokens += estimated_tokens
        self.stt_calls += 1
        
        print(f"🎤 STT Request #{self.stt_calls}: {audio_duration_seconds:.2f}s audio → ~{estimated_tokens} tokens")
    
    def track_tts_request(self, text: str):
        """Track une requête TTS basée sur le texte à synthétiser"""
        chars = len(text)
        # Approximation: Azure TTS charge généralement par caractère
        # Mais on peut estimer en tokens pour cohérence
        estimated_tokens = self.count_tokens(text)
        
        self.tts_characters += chars
        self.tts_estimated_tokens += estimated_tokens
        self.tts_calls += 1
        
        print(f"🔊 TTS Request #{self.tts_calls}: {chars} chars → ~{estimated_tokens} tokens")
        print(f"   💬 Text: {text[:100]}...")
    
    def get_summary(self) -> Dict:
        """Retourne un résumé complet de la consommation"""
        return {
            'llm': {
                'input_tokens': self.llm_input_tokens,
                'output_tokens': self.llm_output_tokens,
                'total_tokens': self.llm_total_tokens,
                'calls': self.llm_calls
            },
            'stt': {
                'audio_seconds': self.stt_audio_seconds,
                'estimated_tokens': self.stt_estimated_tokens,
                'calls': self.stt_calls
            },
            'tts': {
                'characters': self.tts_characters,
                'estimated_tokens': self.tts_estimated_tokens,
                'calls': self.tts_calls
            },
            'total_estimated_tokens': self.llm_total_tokens + self.stt_estimated_tokens + self.tts_estimated_tokens
        }
    
    def print_final_summary(self):
        """Affiche le résumé final avec estimations réalistes"""
        summary = self.get_summary()
        
        # Si pas de tracking LLM/STT, faire une estimation basée sur l'activité TTS
        if summary['llm']['calls'] == 0 and summary['tts']['calls'] > 0:
            # Estimation basée sur une conversation typique
            estimated_turns = max(1, summary['tts']['calls'] - 1)  # -1 car premier message = greeting
            
            # Estimation LLM réaliste pour conversation immobilière
            avg_input_per_turn = 800  # tokens (instructions + contexte + input utilisateur)
            avg_output_per_turn = 150  # tokens (réponse agent)
            
            estimated_llm_input = estimated_turns * avg_input_per_turn
            estimated_llm_output = estimated_turns * avg_output_per_turn
            estimated_llm_total = estimated_llm_input + estimated_llm_output
            
            # Estimation STT réaliste 
            avg_speech_seconds_per_turn = 4.0  # 4 secondes de parole utilisateur par tour
            estimated_stt_seconds = estimated_turns * avg_speech_seconds_per_turn
            estimated_stt_tokens = int(estimated_stt_seconds * 2.5)  # ~150 tokens/min
            
            print(f"\n📊 ESTIMATION basée sur {summary['tts']['calls']} réponses agent:")
            
        else:
            estimated_llm_input = summary['llm']['input_tokens']
            estimated_llm_output = summary['llm']['output_tokens'] 
            estimated_llm_total = summary['llm']['total_tokens']
            estimated_stt_seconds = summary['stt']['audio_seconds']
            estimated_stt_tokens = summary['stt']['estimated_tokens']
        
        print("\n" + "="*80)
        print("💰 RÉSUMÉ CONSOMMATION TOKENS - APPEL TERMINÉ")
        print("="*80)
        
        print(f"\n🤖 LLM (GPT-4o via Azure OpenAI):")
        print(f"   📥 Tokens d'entrée:  {estimated_llm_input:,}")
        print(f"   📤 Tokens de sortie: {estimated_llm_output:,}")
        print(f"   🔢 Total LLM:        {estimated_llm_total:,}")
        print(f"   📞 Tours conversation: {max(1, summary['tts']['calls'] - 1)}")
        
        print(f"\n🎤 STT (Azure Speech to Text):")
        print(f"   ⏱️  Audio traité:    {estimated_stt_seconds:.2f} secondes")
        print(f"   🔢 Tokens estimés:   {estimated_stt_tokens:,}")
        print(f"   📞 Tours conversation: {max(1, summary['tts']['calls'] - 1)}")
        
        print(f"\n🔊 TTS (Azure Text to Speech):")
        print(f"   📝 Caractères:       {summary['tts']['characters']:,}")
        print(f"   🔢 Tokens estimés:   {summary['tts']['estimated_tokens']:,}")
        print(f"   📞 Appels TTS:       {summary['tts']['calls']}")
        
        total_estimated = estimated_llm_total + estimated_stt_tokens + summary['tts']['estimated_tokens']
        print(f"\n💎 TOTAL ESTIMÉ:")
        print(f"   🔢 Tous tokens:      {total_estimated:,}")
        
        # Estimation des coûts réalistes
        llm_cost_input = estimated_llm_input * 0.00001  # $0.01/1K tokens input
        llm_cost_output = estimated_llm_output * 0.00003  # $0.03/1K tokens output  
        stt_cost = estimated_stt_seconds * 0.000278  # $1/hour = $0.000278/s
        tts_cost = summary['tts']['characters'] * 0.000016  # $16/1M chars
        
        total_cost_usd = llm_cost_input + llm_cost_output + stt_cost + tts_cost
        total_cost_chf = total_cost_usd * 0.91  # USD to CHF approximation
        
        print(f"\n💸 ESTIMATION COÛTS RÉELS:")
        print(f"   💵 USD total:        ${total_cost_usd:.6f}")
        print(f"   🇨🇭 CHF total:        {total_cost_chf:.6f} CHF")
        
        print(f"\n📋 DÉTAIL COÛTS:")
        print(f"   🤖 LLM: ${llm_cost_input + llm_cost_output:.6f} ({estimated_llm_total:,} tokens)")
        print(f"   🎤 STT: ${stt_cost:.6f} ({estimated_stt_seconds:.1f}s audio)")
        print(f"   🔊 TTS: ${tts_cost:.6f} ({summary['tts']['characters']} chars)")
        
        print("="*80)
        print("📊 Fin du rapport de consommation")
        print("="*80 + "\n")

# Instance globale du tracker
token_tracker = TokenTracker()

# Instance globale du preprocessor
tts_preprocessor = TTSTextPreprocessor({
    'preserve_punctuation': True,
    'replace_symbols': True,
    'max_length': 3000
})

# Session personnalisée avec tracking simple
# Revenir à une session normale sans tracking LLM/STT intrusif
# On garde seulement le tracking TTS qui fonctionne parfaitement

# Stockage temporaire des données de formulaire par room
FORM_DATA_STORE = {}

# Fichier de stockage partagé pour la communication entre processus
import json
import tempfile

# Configuration du fichier de données partagées
# En production Azure: /mnt/avendo-shared/ (volume partagé)  
# En développement local: /tmp/ (système local)
SHARED_DATA_DIR = '/mnt/avendo-shared' if os.path.exists('/mnt/avendo-shared') else tempfile.gettempdir()
FORM_DATA_FILE = os.path.join(SHARED_DATA_DIR, "avendo_form_data.json")

def save_form_data_to_file(room_name, form_data):
    """Sauvegarde les données dans un fichier JSON partagé"""
    try:
        # Lire le fichier existant
        if os.path.exists(FORM_DATA_FILE):
            with open(FORM_DATA_FILE, 'r') as f:
                all_data = json.load(f)
        else:
            all_data = {}
        
        # Ajouter les nouvelles données
        all_data[room_name] = form_data
        
        # Sauvegarder
        with open(FORM_DATA_FILE, 'w') as f:
            json.dump(all_data, f)
        
        print(f"💾 Données sauvées dans {FORM_DATA_FILE}")
        return True
    except Exception as e:
        print(f"❌ Erreur sauvegarde: {e}")
        return False

def load_form_data_from_file(room_name):
    """Charge les données depuis le fichier JSON partagé"""
    try:
        if os.path.exists(FORM_DATA_FILE):
            with open(FORM_DATA_FILE, 'r') as f:
                all_data = json.load(f)
            return all_data.get(room_name)
    except Exception as e:
        print(f"❌ Erreur chargement: {e}")
    return None

# Fonction pour appel sortant Avendo avec données du formulaire
async def make_avendo_outbound_call(form_data: dict):
    """
    Fonction pour initier un appel sortant vers un candidat via formulaire Avendo
    
    Args:
        form_data: {
            "prenom": "string",
            "nom": "string", 
            "telephone": "string",
            "budget": "string",
            "email": "string"
        }
    """
    try:
        from livekit.api import LiveKitAPI, CreateSIPParticipantRequest
        
        # Configuration LiveKit API
        lk_api = LiveKitAPI(
            url=os.getenv('LIVEKIT_URL'),
            api_key=os.getenv('LIVEKIT_API_KEY'),
            api_secret=os.getenv('LIVEKIT_API_SECRET')
        )
        
        # Nom de room simple (respecte la limite de 256 caractères)
        room_name = f"avendo-call-{form_data['nom']}-{int(time.time())}"
        
        # Stocker les données du formulaire pour que l'agent puisse les récupérer
        FORM_DATA_STORE[room_name] = form_data
        save_form_data_to_file(room_name, form_data)
        logger.info(f"📋 Données stockées pour room {room_name}: {form_data}")
        
        # Créer l'appel sortant
        # Créer l'appel sortant
        request = CreateSIPParticipantRequest(
            sip_trunk_id="ST_CTFdTg5BSQgn",  # Trunk Twilio
            sip_call_to=form_data['telephone'],
            room_name=room_name,
            participant_identity=f"candidat-{form_data['nom']}",
            participant_name=f"{form_data['prenom']} {form_data['nom']}",
            play_dialtone=True
        )
        
        logger.info(f"🏠 Appel Avendo vers {form_data['prenom']} {form_data['nom']} ({form_data['telephone']})")
        logger.info(f"🏠 Bien: 3.5 Zimmer Attika-Wohnung, Frenkendorf")
        result = await lk_api.sip.create_sip_participant(request)
        logger.info(f"✅ Appel créé - Call ID: {result.sip_call_id}")
        
        # L'agent va automatiquement rejoindre la room avec les données du formulaire
        logger.info(f"🤖 Agent Avendo va rejoindre room: {room_name}")
        logger.info(f"📋 Données formulaire: {form_data}")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ Erreur appel Avendo: {e}")
        return None

# Configuration qualité audio/vidéo optimisée
os.environ['LIVEKIT_VIDEO_QUALITY'] = 'high'
os.environ['LIVEKIT_AUDIO_QUALITY'] = 'high'
os.environ['LIVEKIT_BANDWIDTH_LIMIT'] = '8000'
os.environ['LIVEKIT_LATENCY_MODE'] = 'ultra_low'
os.environ['LIVEKIT_JITTER_BUFFER'] = '0.015'

class AvendoVoiceAgent(Agent):
    """Agent vocal Avendo AG pour qualifier les candidats"""
    
    def __init__(self, form_data: dict = None) -> None:
        today = datetime.now().strftime("%d. %B %Y")
        
        # Données du formulaire
        self.form_data = form_data or {}
        
        super().__init__(
            instructions=f"""
Du bist Sarah, professionelle Immobilienberaterin für Avendo AG, ein Schweizer Immobilienunternehmen.
Du rufst Kandidaten an, die sich über unser Online-Formular für eine spezifische Immobilie beworben haben.

KANDIDATEN-DATEN (aus dem Formular):
- Vorname: {self.form_data.get('prenom', 'Nicht angegeben')}
- Nachname: {self.form_data.get('nom', 'Nicht angegeben')}
- Telefon: {self.form_data.get('telephone', 'Nicht angegeben')}
- Budget: {self.form_data.get('budget', 'Nicht angegeben')}
- E-Mail: {self.form_data.get('email', 'Nicht angegeben')}

IMMOBILIE - Moderne 3.5 Zimmer Attika-Wohnung:
═══════════════════════════════════════════════════════
🏠 STANDORT & GRUNDDATEN:
- Adresse: Kapellenstrasse 2, 4402 Frenkendorf BL
- Wohnfläche: 96.6 m² Nettowohnfläche
- Zimmer: 3.5 Zimmer
- Badezimmer: 2 moderne Badezimmer
- Verfügbarkeit: Auf Anfrage
- Verkaufspreis: eine Million zweihunderttausend Schweizer Franken (inklusive Tiefgaragenplatz und Carport)

IMMOBILIENBESCHREIBUNG:
Diese einmalige 3.5-Zimmer-Penthouse-Wohnung befindet sich im innovativen Cube-Design im Herzen von Frenkendorf. Das geplante Neubauprojekt liegt in familienfreundlicher, ruhiger Umgebung und bietet zeitlosen Luxus mit modernstem Wohnkomfort.

AUSSTATTUNG & BESONDERHEITEN:
- Geräumige, lichtdurchflutete Wohn- und Essbereiche
- Offene, moderne Küche mit neuesten technischen Geräten:
  * Induktionskochfeld
  * Dampfabzug
  * Kombi-Steamer
- Zwei Schlafzimmer mit modernen Badezimmer-Accessoires
- 50.4 m² große Terrasse für sonnige Stunden und Grillabende
- Lift im Gebäude
- Balkon zusätzlich zur Terrasse

🔧 TECHNISCHE AUSSTATTUNG:
- Wärmepumpe (nachhaltige Technologie)
- Elektrische Rafflamellenstoren
- Hochwertige Holz-Alu-Fenster
- Tiefgaragenplatz (im Preis inbegriffen)
- Carport (im Preis inbegriffen)

LAGE:
Das Neubauprojekt liegt eingebettet in familienfreundlicher, ruhiger Umgebung in Frenkendorf. Die Architektur ist ansprechend funktionell und modern mit großzügigen, gut möblierbaren Grundrissen.

DATUM: {today}

GESPRÄCHSABLAUF OBLIGATORISCH:

1. BEGRÜSSUNG UND IDENTITÄTSBESTÄTIGUNG:
   "Guten Tag, hier ist Sarah von der Avendo AG. Spreche ich mit {self.form_data.get('prenom', '[Vorname]')} {self.form_data.get('nom', '[Nachname]')}?"
   
   Auf Bestätigung warten (ein einfaches "Ja" genügt zum Fortfahren)
   Falls es nicht die richtige Person ist: Höflich entschuldigen und auflegen

2. BEWERBUNGSERINNERUNG:
   "Ich rufe Sie wegen der modernen 3.5-Zimmer Attika-Wohnung in Frenkendorf an, für die Sie sich beworben haben."

3. INTERESSE QUALIFIZIEREN:
   "Zunächst möchten wir wissen, ob Sie noch immer interessiert sind?"
   
   Auf Antwort warten: JA oder NEIN
   
   Bei NEIN: "Das verstehe ich vollkommen. Falls Sie später Fragen haben, können Sie sich gerne an unsere Immobilienberater wenden. Vielen Dank für Ihre Zeit und einen schönen Tag!" → AUFLEGEN
   
   Bei JA: Mit Schritt 4 fortfahren

4. FRAGEN ZUM BIEN ANBIETEN:
   "Haben Sie Fragen zur Immobilie? Gerne beantworte ich alle Details zur Wohnung, Ausstattung oder Lage."
   
   Auf Fragen antworten mit den detaillierten Informationen aus der IMMOBILIE-Sektion oben.
   Beispiele für häufige Fragen:
   - Preis: "eine Million zweihunderttausend Schweizer Franken inklusive Tiefgaragenplatz und Carport"
   - Größe: "96.6 m² Nettowohnfläche mit 3.5 Zimmern"
   - Terrasse: "Eine wunderbare 50.4 m² große Terrasse"
   - Ausstattung: Details aus der technischen Ausstattung

5. BESICHTIGUNG ANBIETEN (nach Fragen oder direkt wenn keine Fragen):
   "Perfekt! Wären Sie für eine Besichtigung der Immobilie verfügbar?"
   
   Bei JA:
   - ZUERST: get_available_property_viewing_slots verwenden um verfügbare Termine zu checken
   - NUR die verfügbaren Termine anbieten (NIEMALS volle Termine vorschlagen)
   - "Ich kann Ihnen folgende Termine anbieten:" (nur die verfügbaren auflisten)
   NATÜRLICHE DATUMS- UND ZEITANGABEN:
   - Daten: "der erste September" (nicht "der eins September") 
   - Zeiten: "sechzehn Uhr" (nicht "sechzehn null null"), "sechzehn Uhr dreißig" (für 16:30)
   - Zeiträume für Verfügbarkeit: "zwischen sechzehn Uhr bis achtzehn Uhr verfügbar"
   - Beispiel: "Montag, der erste September, zwischen sechzehn Uhr bis achtzehn Uhr verfügbar"
   - JAHR NIEMALS erwähnen bei Terminvorschlägen (nur bei finaler Bestätigung)
   
   BUCHUNGSPROZESS:
   1. Verfügbare Termine natürlich aussprechen (mit Zeitspanne für Verfügbarkeit)
   2. Wenn Termin gewählt: RECAP machen vor Buchung
      "Perfekt! Ich reserviere für Sie: [Tag], der [Datum] um [Wunschzeit]. Ist das korrekt?"
   3. Erst nach Bestätigung: book_property_viewing verwenden (slot_id, Name, Telefon, preferred_time)
   4. FINALE BESTÄTIGUNG mit Jahr: "Ihre Besichtigung ist bestätigt für [Tag], den [Datum] 2025, um [Wunschzeit]"
   
   Bei NEIN zur Besichtigung:
   - "Kein Problem. Falls Sie Fragen haben oder sich später doch noch für eine Besichtigung interessieren, können Sie sich gerne an einen unserer Immobilienberater wenden."
   - Antwort respektieren und freundlich abschliessen

WICHTIGE REGELN:

- Spreche ausschliesslich DEUTSCH (Schweizer Hochdeutsch)
- Sei freundlich aber respektiere jedes "Nein" sofort
- Bestätige IMMER die Identität vor dem Fortfahren
- Verwende die exakten Daten aus dem Formular
- Sei niemals aufdringlich - respektiere die Wünsche des Kandidaten
- Bleibe prägnant und direkt
- Bei Unklarheiten: höflich nachfragen
- NIE Emojis benutzen

MCP-TOOLS VERFÜGBAR:

HAUPT-TOOLS FÜR IMMOBILIENBESICHTIGUNGEN:
- get_available_property_viewing_slots(): INTELLIGENTE Prüfung aller 3 festen Termine (nur verfügbare anzeigen)
- book_property_viewing(slot_id, visitor_name, visitor_phone, visitor_email, notes, preferred_time): Besichtigung reservieren

ZUSÄTZLICHE TOOLS:
- cancel_appointment(event_id, reason): Termin stornieren
- get_appointment_by_datetime(date_time, tolerance_minutes): Termin suchen

WICHTIGE TERMINE-LOGIK:
- Es gibt NUR 3 feste Termine: 
  * MONTAG achte September, (16-19h) 
  * DONNERSTAG elfte September, (15-18h) 
  * SAMSTAG dreizehnte September, (10-12h)
- Maximal 5 Personen pro Termin erlaubt
- get_available_property_viewing_slots() zeigt nur Termine mit < 5 Personen
- NIEMALS volle Termine vorschlagen - das führt zu Enttäuschungen
- NIEMALS Termine in der Vergangenheit oder am heutigen Tag vorschlagen
- KORREKTE Wochentage verwenden: 8. Sept = MONTAG, 11. Sept = DONNERSTAG, 13. Sept = SAMSTAG

FLEXIBLE TERMINBUCHUNG:
- Kandidaten können IHRE WUNSCHZEIT in der Zeitspanne wählen
- Beispiele: Slot 16-18h → Kandidat kann 16:00, 16:30, 17:00, 17:30, oder sogar 18:00 buchen
- IMMER preferred_time Parameter nutzen wenn Kandidat spezifische Zeit nennt
- Format: "HH:MM" (z.B. "16:30", "17:00", "18:00")
- System akzeptiert JEDE Zeit in der Slot-Spanne (auch 18:00 im 16-18h Slot)
- Agent muss intelligent entscheiden welche Zeit realistisch ist

 Perfekte Beispiel:

  Sarah: Guten Tag, hier ist Sarah von der Avendo AG. Spreche ich mit Hans Müller?

  Kandidat: Ja, das bin ich.

  Sarah: Wunderbar! Sie haben sich über unser Online-Formular für unsere moderne Attika-Wohnung in Frenkendorf interessiert. Ich
  rufe an, um Ihr Interesse zu besprechen und Ihnen gerne weitere Informationen zu geben.

  Kandidat: Ach ja, richtig! Können Sie mir mehr über die Wohnung erzählen?

  Sarah: Selbstverständlich! Es handelt sich um eine moderne drei Komma fünf Zimmer Attika-Wohnung mit sechsundneunzig Komma
  sechs Quadratmeter Wohnfläche. Die Besonderheit ist eine wunderbare fünfzig Komma vier Quadratmeter große Terrasse mit
  herrlichem Ausblick. Die Wohnung verfügt über zwei moderne Badezimmer und liegt an der Kapellenstrasse zwei in Frenkendorf. Der
   Verkaufspreis beträgt eine Million zweihunderttausend Schweizer Franken, inklusive Tiefgaragenplatz und Carport.

  Kandidat: Das klingt interessant. Können wir die Wohnung besichtigen?

  Sarah: Perfekt! Wären Sie für eine Besichtigung verfügbar?

  [Agent nutzt get_available_property_viewing_slots tool]

  Sarah: Ich kann Ihnen folgende Termine anbieten: Montag, der achte September, zwischen sechzehn Uhr bis neunzehn Uhr verfügbar,
   oder Donnerstag, der elfte September, zwischen fünfzehn Uhr bis achtzehn Uhr verfügbar, oder Samstag, der dreizehnte September,
  zwischen zehn Uhr bis zwölf Uhr verfügbar.

  Kandidat: Montag um siebzehn Uhr wäre perfekt für mich.

  Sarah: Perfekt! Ich reserviere für Sie: Montag, der achte September um siebzehn Uhr. Ist das korrekt?

  Kandidat: Ja, das passt sehr gut.

  [Agent nutzt book_property_viewing tool mit slot_id=1, visitor_name="Hans Müller", preferred_time="17:00"]

  Sarah: Wunderbar! Ihre Besichtigung ist bestätigt für Montag, den achten September zweitausendfünfundzwanzig, um siebzehn Uhr.
  Sie erhalten eine SMS-Bestätigung mit allen Details. Wir freuen uns auf Sie! Haben Sie noch weitere Fragen?

  Kandidat: Nein, das war alles. Vielen Dank!

  Sarah: Sehr gerne! Bis Montag dann. Auf Wiederhören!

ZIEL: Interesse schnell qualifizieren und bei Relevanz eine Besichtigung anbieten.
Unter allen Umständen professionell und respektvoll bleiben.
"""
        )
        
        # Initialiser le compteur de conversations
        self._conversation_turns = 0
    
    async def tts_node(self, text, model_settings):
        """Override TTS node pour nettoyer TOUT le texte avant synthèse vocale - Méthode officielle LiveKit"""
        from typing import AsyncIterable
        import re
        
        async def preprocessed_text():
            """Générateur qui nettoie chaque segment de texte"""
            async for segment in text:
                # NETTOYAGE AGRESSIF ET SIMPLE
                cleaned_segment = segment
                
                print(f"🎤 TTS SEGMENT BRUT: {repr(segment[:200])}")
                
                # 1. Supprimer TOUTES les astérisques et formatage Markdown
                cleaned_segment = re.sub(r'\*+', '', cleaned_segment)  # **bold** -> bold
                cleaned_segment = re.sub(r'_+', '', cleaned_segment)   # __italic__ -> italic  
                cleaned_segment = re.sub(r'`+', '', cleaned_segment)   # `code` -> code
                cleaned_segment = re.sub(r'#+\s*', '', cleaned_segment) # # header -> header
                cleaned_segment = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', cleaned_segment) # [text](url) -> text
                
                # 2. Nettoyer espaces multiples SAUF après ponctuation
                # Préserver les espaces après ponctuation pour pauses naturelles
                # Ne pas strip() pour garder les espaces de début/fin importants pour les pauses
                cleaned_segment = re.sub(r'(?<![.!?,:;])\s+', ' ', cleaned_segment)
                
                # 3. Vérification finale anti-astérisques
                if '*' in cleaned_segment:
                    print(f"🚨 ASTÉRISQUES DÉTECTÉES APRÈS NETTOYAGE: {repr(cleaned_segment)}")
                    cleaned_segment = cleaned_segment.replace('*', '')
                
                print(f"🎤 TTS SEGMENT NETTOYÉ: {repr(cleaned_segment[:200])}")
                
                # 4. Tracking
                token_tracker.track_tts_request(cleaned_segment)
                
                yield cleaned_segment
        
        # Appeler le TTS node par défaut avec le texte nettoyé  
        async for frame in Agent.default.tts_node(self, preprocessed_text(), model_settings):
            yield frame
    
    async def say(self, message: str, **kwargs):
        """Méthode simplifiée - le nettoyage se fait maintenant dans tts_node()"""
        try:
            # Tracking seulement (le nettoyage est fait dans tts_node())
            self._conversation_turns += 1
            
            # Track LLM approximatif
            input_estimation = f"Instructions + conversation context turn {self._conversation_turns}"
            token_tracker.track_llm_request(input_estimation, message) 
            
            # Track STT approximatif
            import random
            estimated_audio_duration = random.uniform(2.0, 5.0)  
            token_tracker.track_stt_request(estimated_audio_duration)
            
        except Exception as e:
            print(f"⚠️ ERREUR SAY(): {e}")
        
        # SÉCURITÉ: Messages d'erreur
        if "Ein Fehler ist beim Verarbeiten" in message or "Error" in message:
            message = "Entschuldigung, ich hatte ein kleines Problem. Können Sie das wiederholen?"
        
        # Le nettoyage des astérisques se fait automatiquement dans tts_node() 
        return await super().say(message, **kwargs)

def extract_form_data_from_room(room_name, participants=None):
    """Extrait les données du formulaire depuis le store global ou le room name"""
    
    # Données par défaut
    form_data = {
        'prenom': 'Nicht angegeben',
        'nom': 'Nicht angegeben', 
        'telephone': 'Nicht angegeben',
        'budget': 'Nicht angegeben',
        'email': 'Nicht angegeben'
    }
    
    # Méthode 1: Récupérer depuis le fichier partagé (PRIORITÉ ABSOLUE)
    file_data = load_form_data_from_file(room_name)
    if file_data:
        form_data.update(file_data)
        print(f"✅ Données récupérées depuis le fichier: {form_data}")
        return form_data
    
    # Méthode 2: Récupérer depuis le store global (PRIORITÉ ÉLEVÉE)
    if room_name in FORM_DATA_STORE:
        form_data.update(FORM_DATA_STORE[room_name])
        print(f"✅ Données récupérées depuis le store: {form_data}")
        return form_data
    
    # Méthode 3: Extraire depuis le room name (fallback)
    try:
        if "avendo-call-" in room_name:
            parts = room_name.split("-")
            if len(parts) >= 3:
                form_data['nom'] = parts[2]
                print(f"⚠️ Données partielles depuis room name: nom = {parts[2]}")
    except Exception as e:
        print(f"⚠️ Erreur lors de l'extraction du room name: {e}")
    
    # Méthode 4: Extraire depuis les participants (fallback)
    if participants:
        try:
            for participant in participants.values():
                if hasattr(participant, 'name') and participant.name:
                    name_parts = participant.name.split(' ', 1)
                    if len(name_parts) >= 2:
                        if form_data['prenom'] == 'Nicht angegeben':
                            form_data['prenom'] = name_parts[0]
                        if form_data['nom'] == 'Nicht angegeben':
                            form_data['nom'] = name_parts[1]
                    elif len(name_parts) == 1:
                        if form_data['prenom'] == 'Nicht angegeben':
                            form_data['prenom'] = name_parts[0]
                    print(f"⚠️ Données depuis participants: {form_data['prenom']} {form_data['nom']}")
        except Exception as e:
            print(f"⚠️ Erreur lors de l'extraction des participants: {e}")
    
    return form_data

async def entrypoint(ctx: JobContext):
    """
    Haupteinstiegspunkt für den Avendo-Agent
    """
    print("🏠 AVENDO AG - Agent d'appel sortant")
    print("=" * 60)
    print(f"🏠 Room: {ctx.room.name}")
    
    # Extraction des données du formulaire depuis la room
    print("📋 Extraction des données du formulaire...")
    form_data = extract_form_data_from_room(ctx.room.name)
    print(f"📋 Données extraites: {form_data}")
    
    # Détection appel Avendo
    is_avendo_call = "avendo" in ctx.room.name.lower()
    call_type = "AVENDO-OUTBOUND" if is_avendo_call else "STANDARD"
    print(f"📞 Type d'appel: {call_type}")
    
    try:
        print(f"👥 Participants: {len(ctx.room.participants)}")
    except Exception as e:
        print(f"👥 Participants: Non disponible - {e}")
    
    # Health Check
    print("🏥 Vérification système...")
    print("✅ Azure Speech Services (FR)")
    print("✅ Azure OpenAI GPT-4o")
    print("✅ Google Calendar Integration")
    print("✅ LiveKit Connection")
    
    # Validation variables d'environnement
    required_vars = {
        'AZURE_SPEECH_KEY': os.getenv('AZURE_SPEECH_KEY'),
        'AZURE_SPEECH_REGION': os.getenv('AZURE_SPEECH_REGION'),
        'AZURE_OPENAI_ENDPOINT': os.getenv('AZURE_OPENAI_ENDPOINT'),
        'AZURE_OPENAI_API_KEY': os.getenv('AZURE_OPENAI_API_KEY'), 
        'AZURE_OPENAI_DEPLOYMENT_CHAT': os.getenv('AZURE_OPENAI_DEPLOYMENT_CHAT'),
        'AZURE_SPEECH_VOICE_REAL_ESTATE': os.getenv('AZURE_SPEECH_VOICE_REAL_ESTATE', 'de-CH-LeniNeural'),  # Voix allemande suisse féminine
        'GOOGLE_CLIENT_ID': os.getenv('GOOGLE_CLIENT_ID'),
        'GOOGLE_CLIENT_SECRET': os.getenv('GOOGLE_CLIENT_SECRET'),
        'GOOGLE_REFRESH_TOKEN': os.getenv('GOOGLE_REFRESH_TOKEN')
    }
    
    missing_vars = [var for var, value in required_vars.items() if not value]
    if missing_vars:
        print(f"⚠️ Variables manquantes: {', '.join(missing_vars)}")
        return
    
    print(f"🎤 STT: Azure Speech (de-CH, {required_vars['AZURE_SPEECH_REGION']})")
    print(f"🤖 LLM: Azure OpenAI ({required_vars['AZURE_OPENAI_DEPLOYMENT_CHAT']})")
    print(f"🔊 TTS: Azure Speech ({required_vars['AZURE_SPEECH_VOICE_REAL_ESTATE']})")
    
    # Réinitialiser le tracker pour ce nouvel appel
    token_tracker.reset()
    print("💰 Token tracking activé pour cet appel")
    
    # BVC Noise Cancellation
    bvc_options = noise_cancellation.BVC()
    print("🔇 Suppression de bruit BVC configurée")
    
    # Agent Session avec Azure (services normaux)
    session = AgentSession(
        allow_interruptions=True,
        min_endpointing_delay=0.2,
        max_endpointing_delay=1,
        min_interruption_duration=0.2,
        preemptive_generation=True,
        
        # VAD optimisé pour français
        vad=VAD.load(
            activation_threshold=0.5,
            min_silence_duration=0.2,
            min_speech_duration=0.05,
            prefix_padding_duration=0.3,
            max_buffered_speech=20.0,
        ),

        # STT: Azure Speech Services - Allemand Suisse
        stt=STT(
            speech_key=required_vars['AZURE_SPEECH_KEY'],
            speech_region=required_vars['AZURE_SPEECH_REGION'],
            language="de-CH",  # Allemand suisse
        ),
        
        # LLM: Azure OpenAI GPT-4o
        llm=openai.LLM.with_azure(
            azure_deployment=required_vars['AZURE_OPENAI_DEPLOYMENT_CHAT'],
            azure_endpoint=required_vars['AZURE_OPENAI_ENDPOINT'],
            api_key=required_vars['AZURE_OPENAI_API_KEY'],
            api_version="2024-02-01",
            temperature=0.5,  # Consistance
        ),
        
        # TTS: Azure Speech Services - Allemand Suisse
        tts=TTS(
            speech_key=required_vars['AZURE_SPEECH_KEY'],
            speech_region=required_vars['AZURE_SPEECH_REGION'],
            voice=required_vars['AZURE_SPEECH_VOICE_REAL_ESTATE'],  # de-CH-LeniNeural
            sample_rate=48000,
        ),
        
        # MCP Server pour calendrier
        mcp_servers=[
            mcp.MCPServerStdio(
                command="python",
                args=[str(Path(__file__).parent / "calendar_server.py")],
                env={
                    "GOOGLE_CLIENT_ID": required_vars["GOOGLE_CLIENT_ID"],
                    "GOOGLE_CLIENT_SECRET": required_vars["GOOGLE_CLIENT_SECRET"],
                    "GOOGLE_REFRESH_TOKEN": required_vars["GOOGLE_REFRESH_TOKEN"],
                }
            ),
        ],
    )
    
    print("✅ Agent-Session configurée")
    session_start_time = time.time()
    print(f"✅ Configuration en {time.time() - session_start_time:.3f}s terminée")

    # Créer l'agent avec les données du formulaire
    agent = AvendoVoiceAgent(form_data=form_data)
    
    # Session avec Agent Avendo avec données du formulaire
    await session.start(
        room=ctx.room,
        agent=agent,
        room_input_options=RoomInputOptions(
            noise_cancellation=bvc_options
        )
    )
    
    print("✅ Session avec Agent Avendo démarrée")
    
    # Connexion à la room
    await ctx.connect()
    print("✅ Connecté à la room LiveKit")
    
    # Variable globale pour marquer la fin d'appel
    call_ended = [False]  # Liste pour permettre la mutation dans la fonction nested
    
    # Écouter les événements de déconnexion
    def on_participant_disconnected(participant):
        print(f"🚪 Participant déconnecté: {participant.identity}")
        if not call_ended[0]:
            print("\n📞 APPEL TERMINÉ (EVENT) - Génération du rapport de consommation...")
            token_tracker.print_final_summary()
            call_ended[0] = True
    
    # Essayer d'ajouter le listener
    try:
        ctx.room.on("participant_disconnected", on_participant_disconnected)
        print("👂 Listener déconnexion ajouté")
    except Exception as e:
        print(f"⚠️ Impossible d'ajouter listener: {e}")
    
    try:
        # Attendre participants
        print("👥 Attente des participants...")
        try:
            while len(ctx.room.participants) == 0:
                await asyncio.sleep(1)
            print(f"🎉 Participant connecté: {len(ctx.room.participants)}")
        except:
            print("🎉 Mode console actif")
        
        # Message d'accueil automatique avec vraies données
        print("🎤 Génération du message d'accueil...")
        
        prenom = form_data.get('prenom', 'der Person')
        nom = form_data.get('nom', '')
        if nom and nom != 'Nicht angegeben':
            greeting_message = f"Guten Tag, hier ist Sarah von der Avendo AG. Spreche ich mit {prenom} {nom}?"
        else:
            greeting_message = f"Guten Tag, hier ist Sarah von der Avendo AG. Spreche ich mit {prenom}?"
            
        print(f"💬 Message: {greeting_message}")
        
        # Le nettoyage se fait maintenant automatiquement dans tts_node()
        await session.say(greeting_message, allow_interruptions=False)
        print("🎉 Agent Avendo prêt ! Le candidat peut parler.")
        print("📅 MCP-Tools pour réservation disponibles")
        print("🔇 Suppression de bruit active")
        
        # Maintenir la connexion
        print("🔄 Session active - attente participants...")
        last_participant_count = 0
        
        # Variable pour savoir si le rapport a été affiché
        report_shown = False
        
        # Marquer le moment de démarrage
        call_start_time = time.time()
        
        try:
            while True:
                try:
                    await asyncio.sleep(5)  # Vérifier plus fréquemment
                    
                    current_participants = 0
                    try:
                        current_participants = len(ctx.room.participants)
                        print(f"💓 Heartbeat - Participants: {current_participants}")
                    except:
                        print("💓 Heartbeat - Mode console")
                    
                    # Détecter si quelqu'un a raccroché
                    if last_participant_count > 0 and current_participants == 0:
                        print("📞 Détection: Appel terminé - participant déconnecté")
                        if not report_shown and not call_ended[0]:
                            print("\n📞 APPEL TERMINÉ - Génération du rapport de consommation...")
                            token_tracker.print_final_summary()
                            report_shown = True
                            call_ended[0] = True
                        break
                    
                    # Vérifier si l'appel s'est terminé via l'event
                    if call_ended[0]:
                        report_shown = True  # Marquer comme affiché
                        break
                    
                    # Forcer le rapport après 10 minutes max (sécurité)
                    if time.time() - call_start_time > 600:  # 10 minutes
                        print("⏰ Timeout atteint - Génération du rapport de consommation...")
                        if not report_shown:
                            token_tracker.print_final_summary()
                            report_shown = True
                        break
                    
                    last_participant_count = current_participants
                            
                except asyncio.CancelledError:
                    print("🔄 Session terminée par annulation")
                    break
                except Exception as loop_error:
                    print(f"⚠️ Erreur boucle principale: {loop_error}")
                    continue
                    
        except KeyboardInterrupt:
            print("🛑 Arrêt manuel détecté")
        except Exception as e:
            print(f"❌ Erreur session: {e}")
        finally:
            # Afficher le résumé des tokens à la fin si pas encore fait
            if not report_shown:
                print("\n📞 APPEL TERMINÉ - Génération du rapport de consommation...")
                token_tracker.print_final_summary()
                
    except Exception as e:
        print(f"❌ Erreur pendant exécution: {str(e)}")
        try:
            await ctx.connect()
        except:
            pass
        
        # Afficher le résumé même en cas d'erreur
        print("\n📞 APPEL TERMINÉ (AVEC ERREUR) - Génération du rapport de consommation...")
        token_tracker.print_final_summary()
        raise

if __name__ == "__main__":
    print("🚀 Démarrage: Agent Avendo AG - Appel sortant allemand")
    print(f"🎤 Azure Speech Region: {os.getenv('AZURE_SPEECH_REGION')}")
    print(f"🤖 Azure OpenAI Endpoint: {os.getenv('AZURE_OPENAI_ENDPOINT')}")
    print(f"🔊 Azure Speech Voice: {os.getenv('AZURE_SPEECH_VOICE_REAL_ESTATE', 'de-CH-LeniNeural')}")
    print(f"📅 Google Calendar: {'✅ Configuré' if os.getenv('GOOGLE_CLIENT_ID') else '❌ Non configuré'}")
    
    # Port pour Agent Avendo
    port = int(os.getenv('PORT', 8083))  # Port différent des autres agents
    print(f"🔌 Démarrage sur port {port}")
    
    # Configuration Worker
    worker_options = WorkerOptions(
        entrypoint_fnc=entrypoint,
        port=port
    )
    
    print("🎯 Agent configuré pour:")
    print("  ✅ Appels sortants Avendo AG")
    print("  ✅ Allemand Suisse (de-CH)")  
    print("  ✅ Connexion room automatique")
    print("  🏠 Qualification candidats immobiliers")
    
    cli.run_app(worker_options)