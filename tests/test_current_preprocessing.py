#!/usr/bin/env python3
"""
Test UNIQUEMENT le preprocessing existant dans avendo_outbound_caller.py
Copie exacte du code existant pour voir l'output TTS final
"""

import re
from typing import Dict

# COPIE EXACTE du TTSPreprocessor existant dans avendo_outbound_caller.py
class CurrentTTSPreprocessor:
    """Classe pour nettoyer le texte avant synthèse vocale (TTS) - VERSION ACTUELLE"""
    
    def __init__(self, max_length: int = 1000):
        self.max_length = max_length
        
        # COPIE EXACTE du dictionnaire actuel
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
        
        # COPIE EXACTE du dictionnaire nombres actuel
        self.number_replacements = {
            "1'200'000": "eine Million zweihunderttausend",
            "1,200,000": "eine Million zweihunderttausend",
            "1200000": "eine Million zweihunderttausend",
            "CHF 1'200'000.-": "eine Million zweihunderttausend Schweizer Franken",
            "CHF 1'200'000": "eine Million zweihunderttausend Schweizer Franken",
            "96.6": "sechsundneunzig Komma sechs",
            "50.4": "fünfzig Komma vier",
            "3.5": "drei Komma fünf",
        }

    def replace_special_characters(self, text: str) -> str:
        """COPIE EXACTE de replace_special_characters"""
        if not text:
            return text
            
        for symbol, replacement in self.symbol_replacements.items():
            text = text.replace(symbol, replacement)
        
        return text
    
    def replace_numbers_for_german_tts(self, text: str) -> str:
        """COPIE EXACTE de replace_numbers_for_german_tts"""
        if not text:
            return text
            
        # Remplacer les nombres spécifiques d'abord
        for number, spoken in self.number_replacements.items():
            text = text.replace(number, spoken)
        
        return text
    
    def clean_markdown_formatting(self, text: str) -> str:
        """COPIE EXACTE de clean_markdown_formatting"""
        if not text:
            return text
        
        # Supprimer le formatage Markdown
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **texte** -> texte
        text = re.sub(r'\*([^*]+)\*', r'\1', text)      # *texte* -> texte
        text = re.sub(r'__([^_]+)__', r'\1', text)      # __texte__ -> texte
        text = re.sub(r'_([^_]+)_', r'\1', text)        # _texte_ -> texte
        text = re.sub(r'`([^`]+)`', r'\1', text)        # `code` -> code
        text = re.sub(r'#{1,6}\s*([^\n]+)', r'\1', text) # # Header -> Header
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text) # [text](url) -> text
        
        return text

    def aggressive_markdown_cleanup(self, text: str) -> str:
        """COPIE EXACTE de aggressive_markdown_cleanup"""
        if not text:
            return text
        
        # Supprimer agressivement tous les caractères de formatage restants
        problematic_chars = r'[*_`~\^#|\\\[\](){}]'
        text = re.sub(problematic_chars, '', text)
        return text

    def escape_ssml_characters(self, text: str) -> str:
        """COPIE EXACTE de escape_ssml_characters"""
        if not text:
            return text
        
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&apos;')
        
        return text
    
    def clean_whitespace_and_control_chars(self, text: str) -> str:
        """COPIE EXACTE de clean_whitespace_and_control_chars"""
        if not text:
            return text
        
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
        """COPIE EXACTE du pipeline de process() actuel"""
        try:
            if not isinstance(text, str):
                text = str(text) if text is not None else ""
            
            print(f"🧹 TTS AVANT: {repr(text)}")
            
            # Pipeline EXACT comme dans le code actuel
            text = self.clean_markdown_formatting(text)
            text = self.replace_numbers_for_german_tts(text)  
            text = self.replace_special_characters(text)
            text = self.clean_whitespace_and_control_chars(text)
            text = self.aggressive_markdown_cleanup(text)  
            text = self.escape_ssml_characters(text)
            
            # Validation finale
            if not text or not text.strip():
                return "Ich habe keine passende Antwort."
            
            # Limiter la longueur si nécessaire
            if len(text) > self.max_length:
                text = text[:self.max_length] + "..."
                print(f"⚠️ Texte tronqué à {self.max_length} caractères")
            
            print(f"🧹 TTS FINAL: {repr(text)}")
            return text
            
        except Exception as e:
            print(f"❌ ERREUR CRITIQUE TTS PREPROCESSING: {e}")
            print(f"❌ Type: {type(e)}")
            print(f"❌ Texte original: {repr(text)}")
            import traceback
            print(f"❌ Stack trace: {traceback.format_exc()}")
            # RETOURNER LE TEXTE ORIGINAL au lieu du message d'erreur
            return text if text and text.strip() else "Ich habe keine passende Antwort."


def test_current_preprocessing_only():
    """Test UNIQUEMENT le preprocessing actuel pour voir l'output TTS final"""
    
    print("=" * 80)
    print("🧪 TEST DU PREPROCESSING ACTUEL - AGENT AVENDO")
    print("=" * 80)
    
    preprocessor = CurrentTTSPreprocessor()
    
    # Messages typiques que le LLM pourrait générer avec des caractères problématiques
    test_cases = [
        # Messages avec astérisques (cause "stern stern")
        "**Guten Tag!** Ich bin von Avendo AG.",
        "*Interesse?* Das ist **wunderbar**!",
        
        # Messages avec formatage markdown mixte
        "Die Wohnung hat `3.5` Zimmer & kostet CHF 1'200'000.-",
        
        # Message typique d'agent immobilier
        "**IMMOBILIE DETAILS:**\n- Preis: CHF 1'200'000.-\n- Fläche: 96.6 m²\n*Sind Sie interessiert?*",
        
        # Caractères spéciaux courants
        "Email: info@avendo.ch | Telefon: +41 79 123 45 67",
        
        # Markdown avec liens et code
        "[Details hier](http://link.com) und `Code: #123`",
        
        # Messages avec tous les caractères problématiques
        "**Bold** *italic* __underline__ `code` #header [link](url) & mehr!",
    ]
    
    for i, test_text in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"🧪 TEST {i}: {repr(test_text)}")
        print(f"{'='*60}")
        
        try:
            # Test avec le preprocessing ACTUEL
            result = preprocessor.process(test_text)
            
            # Vérifier les caractères problématiques restants
            problematic_chars = ['*', '_', '`', '[', ']', '#', '|', '\\', '^', '~']
            found_problems = [char for char in problematic_chars if char in result]
            
            print(f"✅ OUTPUT FINAL POUR TTS: {repr(result)}")
            
            if found_problems:
                print(f"⚠️  ATTENTION: Caractères problématiques restants: {found_problems}")
                print(f"⚠️  Ces caractères pourraient causer des problèmes TTS!")
            else:
                print(f"✅ CLEAN: Aucun caractère problématique pour le TTS")
                
            # Test spécifique pour "stern stern" 
            if '*' in result:
                print(f"🚨 PROBLÈME: Astérisques détectées -> Risque de 'stern stern' au TTS!")
            else:
                print(f"✅ ASTÉRISQUES: Supprimées correctement")
                
        except Exception as e:
            print(f"❌ ERREUR DANS LE TEST: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    test_current_preprocessing_only()