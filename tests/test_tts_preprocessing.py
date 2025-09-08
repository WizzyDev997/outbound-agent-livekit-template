#!/usr/bin/env python3
"""
Script de test pour le preprocessing TTS - Avendo AG
Test tous les caractères spéciaux et symboles problématiques
"""

import re
from typing import Dict

class TTSPreprocessor:
    """Classe pour nettoyer le texte avant synthèse vocale (TTS)"""
    
    def __init__(self, max_length: int = 1000):
        self.max_length = max_length
        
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
            '!': '',  # Supprimer les points d'exclamation
            '?': '',  # Supprimer les points d'interrogation
            '{': '',  # Supprimer les accolades
            '}': '',
            '[': '',  # Supprimer les crochets
            ']': '',
            '(': '',  # Supprimer les parenthèses
            ')': '',
            '"': '',  # Supprimer les guillemets
            "'": '',  # Supprimer les apostrophes
            '¿': '',  # Caractères spéciaux internationaux
            '¡': '',
            '§': '',
            '°': ' degrés ',
            '±': ' plus minus ',
            '×': ' mal ',
            '÷': ' geteilt durch ',
        }
        
        # Dictionnaire de remplacement pour les nombres en allemand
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

    def replace_numbers_for_german_tts(self, text: str) -> str:
        """Remplace les nombres par leur équivalent allemand parlé."""
        for original, replacement in self.number_replacements.items():
            text = text.replace(original, replacement)
        return text

    def clean_markdown_formatting(self, text: str) -> str:
        """Supprime le formatage Markdown."""
        # Bold/Italic
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **texte** -> texte
        text = re.sub(r'\*([^*]+)\*', r'\1', text)      # *texte* -> texte
        text = re.sub(r'__([^_]+)__', r'\1', text)      # __texte__ -> texte
        text = re.sub(r'_([^_]+)_', r'\1', text)        # _texte_ -> texte
        
        # Code
        text = re.sub(r'`([^`]+)`', r'\1', text)        # `code` -> code
        
        # Headers
        text = re.sub(r'#{1,6}\s*([^\n]+)', r'\1', text) # # Header -> Header
        
        # Links
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text) # [text](url) -> text
        
        return text

    def aggressive_markdown_cleanup(self, text: str) -> str:
        """Supprime agressivement tous les caractères de formatage restants."""
        # Supprimer tous les caractères Markdown/formatage restants
        problematic_chars = r'[*_`~\^#|\\\[\](){}]'
        text = re.sub(problematic_chars, '', text)
        return text

    def replace_special_characters(self, text: str) -> str:
        """Remplace les caractères spéciaux par leur équivalent allemand."""
        for char, replacement in self.symbol_replacements.items():
            text = text.replace(char, replacement)
        return text

    def escape_ssml_characters(self, text: str) -> str:
        """Échappe les caractères SSML pour éviter les problèmes XML."""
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
            
            print(f"🧹 TTS AVANT: {repr(text)}")
            
            # Pipeline de nettoyage COMPLET
            text = self.clean_markdown_formatting(text)
            print(f"   Après markdown: {repr(text)}")
            
            text = self.replace_numbers_for_german_tts(text)
            print(f"   Après numbers: {repr(text)}")
            
            text = self.replace_special_characters(text)
            print(f"   Après special chars: {repr(text)}")
            
            text = self.clean_whitespace_and_control_chars(text)
            print(f"   Après whitespace: {repr(text)}")
            
            text = self.aggressive_markdown_cleanup(text)
            print(f"   Après aggressive cleanup: {repr(text)}")
            
            text = self.escape_ssml_characters(text)
            print(f"   Après SSML escape: {repr(text)}")
            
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


def test_tts_preprocessing():
    """Test complet du preprocessing TTS avec tous les caractères problématiques."""
    
    print("=" * 80)
    print("🧪 TEST COMPLET TTS PREPROCESSING - AVENDO AG")
    print("=" * 80)
    
    preprocessor = TTSPreprocessor()
    
    # Tests avec différents types de contenu problématique
    test_cases = [
        # Test basique
        "Hallo! Ich bin von Avendo AG.",
        
        # Test avec markdown
        "**Guten Tag!** Ich bin *sehr* interessiert an der __Immobilie__.",
        
        # Test avec symboles
        "Der Preis beträgt CHF 1'200'000.- & die Wohnung hat 96.6 m² + 50.4 m² Terrasse!",
        
        # Test avec caractères spéciaux
        "Email: max@email.com | Telefon: +41 79 123 45 67 | Adresse: Straße #5",
        
        # Test avec formatage complexe
        "`Code` und [Link](http://example.com) sowie **bold** text",
        
        # Test avec caractères internationaux
        "Téléphone: +33 1 23 45 67 89 § Article °C ± 2°",
        
        # Test avec caractères de contrôle
        "Ligne 1\\nLigne 2\\tTabulation\\rRetour chariot",
        
        # Test avec tous les caractères problématiques ensemble
        "**IMMOBILIE**: CHF 1'200'000.- | 3.5 Zimmer @ Frenkendorf | 96.6m² + 50.4m² | *Interesse?* `Code: #ABC123` [Details](link) & mehr!",
        
        # Test avec None et chaîne vide
        None,
        "",
        "   ",  # Espaces seulement
        
        # Test avec caractères exotiques
        "Sonderzeichen: ~^{}[]()<>|\\¿¡§°±×÷",
    ]
    
    for i, test_text in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"🧪 TEST {i}: {repr(test_text)}")
        print(f"{'='*60}")
        
        try:
            result = preprocessor.process(test_text)
            print(f"✅ RÉSULTAT FINAL: {repr(result)}")
            
            # Vérifier qu'il ne reste pas de caractères problématiques
            problematic = ['*', '_', '`', '[', ']', '(', ')', '{', '}', '|', '\\', '^', '~', '#']
            found_problems = [char for char in problematic if char in result]
            
            if found_problems:
                print(f"⚠️ ATTENTION: Caractères problématiques restants: {found_problems}")
            else:
                print(f"✅ Aucun caractère problématique détecté")
                
        except Exception as e:
            print(f"❌ ERREUR DANS LE TEST: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    test_tts_preprocessing()