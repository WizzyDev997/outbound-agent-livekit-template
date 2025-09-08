#!/usr/bin/env python3
"""
Interface Web Avendo AG - Formulaire de candidature immobilière
Serveur Flask avec formulaire HTML + API pour appels automatiques
"""
from flask import Flask, request, render_template_string, jsonify, redirect, url_for, send_from_directory
import asyncio
import sys
import os
from dotenv import load_dotenv

# Ajout du path pour importer l'agent
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import de la fonction depuis notre agent Avendo
from avendo_outbound_caller import make_avendo_outbound_call

load_dotenv()

app = Flask(__name__)

# Template HTML pour le formulaire
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Moderne 3.5 Zimmer Attika-Wohnung - Avendo AG</title>
    <link rel="icon" type="image/x-icon" href="/public/favicon.ico">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <script src="https://unpkg.com/lucide@latest/dist/umd/lucide.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Inter', 'Inter Placeholder', 'Segoe UI', sans-serif;
            line-height: 1.6;
            color: rgb(15, 15, 15);
            background-color: rgb(250, 250, 250);
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            background: linear-gradient(135deg, rgb(0, 32, 52), rgb(0, 64, 104));
            color: rgb(250, 250, 250);
            text-align: center;
            padding: 40px 0;
            margin-bottom: 40px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0, 32, 52, 0.3);
        }
        
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 10px;
            font-weight: 700;
        }
        
        .header .price {
            font-size: 3rem;
            font-weight: 800;
            color: rgb(0, 194, 42);
            margin: 20px 0;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }
        
        .header .location {
            font-size: 1.2rem;
            margin-top: 10px;
            opacity: 0.9;
        }
        
        .photo-carousel {
            position: relative;
            margin-bottom: 40px;
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 15px 35px rgba(0,0,0,0.2);
        }
        
        .carousel-container {
            position: relative;
            width: 100%;
            height: 500px;
            overflow: hidden;
        }
        
        .carousel-slide {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            opacity: 0;
            transition: opacity 0.5s ease-in-out;
        }
        
        .carousel-slide.active {
            opacity: 1;
        }
        
        .carousel-slide img {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        
        .carousel-nav {
            position: absolute;
            bottom: 20px;
            left: 50%;
            transform: translateX(-50%);
            display: flex;
            gap: 10px;
        }
        
        .nav-dot {
            width: 15px;
            height: 15px;
            border-radius: 50%;
            background-color: rgba(255,255,255,0.5);
            cursor: pointer;
            transition: all 0.3s ease;
        }
        
        .nav-dot.active {
            background-color: #3498db;
            transform: scale(1.2);
        }
        
        .carousel-arrows {
            position: absolute;
            top: 50%;
            transform: translateY(-50%);
            background-color: rgba(0,0,0,0.7);
            color: white;
            border: none;
            padding: 15px 20px;
            font-size: 1.5rem;
            cursor: pointer;
            border-radius: 5px;
            transition: all 0.3s ease;
        }
        
        .carousel-arrows:hover {
            background-color: rgba(0,0,0,0.9);
        }
        
        .carousel-arrows.prev {
            left: 20px;
        }
        
        .carousel-arrows.next {
            right: 20px;
        }
        
        .property-overview {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }
        
        .feature-item {
            background: white;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            border-left: 4px solid #3498db;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        
        .feature-icon {
            font-size: 2rem;
            margin-bottom: 10px;
        }
        
        .feature-value {
            font-size: 1.5rem;
            font-weight: 700;
            color: #2c3e50;
            margin-bottom: 5px;
        }
        
        .feature-label {
            color: #666;
            font-size: 0.9rem;
        }
        
        .form-section {
            background: white;
            padding: 40px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            margin-top: 40px;
        }
        
        .form-header {
            text-align: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 2px solid #3498db;
        }
        
        .form-header h2 {
            color: #2c3e50;
            font-size: 2rem;
            margin-bottom: 10px;
        }
        
        .form-group {
            margin-bottom: 25px;
        }
        
        label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #2c3e50;
            font-size: 1.1rem;
        }
        
        input, select, textarea {
            width: 100%;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            font-size: 16px;
            box-sizing: border-box;
            transition: all 0.3s ease;
        }
        
        input:focus, select:focus {
            border-color: #3498db;
            outline: none;
            box-shadow: 0 0 0 3px rgba(52, 152, 219, 0.1);
        }
        
        .submit-btn {
            background: linear-gradient(135deg, rgb(0, 194, 42), rgb(0, 220, 50));
            color: rgb(250, 250, 250);
            padding: 18px 40px;
            border: none;
            border-radius: 50px;
            font-size: 1.2rem;
            font-weight: 600;
            cursor: pointer;
            width: 100%;
            margin-top: 30px;
            transition: all 0.3s ease;
            box-shadow: 0 5px 15px rgba(0, 194, 42, 0.3);
        }
        
        .submit-btn:hover {
            background: linear-gradient(135deg, rgb(0, 174, 37), rgb(0, 194, 42));
            transform: translateY(-3px);
            box-shadow: 0 8px 25px rgba(0, 194, 42, 0.4);
        }
        
        .warning-box {
            background-color: rgba(240, 104, 55, 0.1);
            border: 1px solid rgb(240, 104, 55);
            color: rgb(15, 15, 15);
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 30px;
        }
        
        .property-details {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }
        
        .property-details h3 {
            color: #2c3e50;
            margin-bottom: 20px;
            font-size: 1.5rem;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }
        
        .amenities-grid {
            display: flex;
            flex-direction: column;
            gap: 0;
            margin-bottom: 20px;
        }
        
        .amenity-item {
            display: flex;
            align-items: center;
            padding: 15px 0;
            border-bottom: 1px solid #f0f0f0;
        }
        
        .amenity-item:last-child {
            border-bottom: none;
        }
        
        .amenity-icon {
            width: 20px;
            height: 20px;
            margin-right: 15px;
            color: #3498db;
            flex-shrink: 0;
        }
        
        .amenity-content {
            flex: 1;
            font-size: 0.95rem;
            color: #2c3e50;
        }
        
        @media (max-width: 768px) {
            .container {
                padding: 10px;
            }
            
            .header h1 {
                font-size: 1.8rem;
            }
            
            .header .price {
                font-size: 2rem;
            }
            
            .carousel-container {
                height: 300px;
            }
            
            .property-overview {
                grid-template-columns: 1fr 1fr;
            }
            
            .form-section {
                padding: 20px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <h1>Moderne 3.5 Zimmer Attika-Wohnung</h1>
            <div class="price" style="color: white;">CHF 1'200'000.-</div>
            <div class="location">Kapellenstrasse 2, 4402 Frenkendorf BL</div>
            <p>Cube Frenkendorf - Zeitloser Luxus & innovatives Design</p>
        </header>
        
        <div class="photo-carousel">
            <div class="carousel-container">
                <div class="carousel-slide active">
                    <img src="public/127ba9b6-b2c6-45a2-b50f-b2901113f36f.webp" alt="Außenansicht der modernen Wohnung">
                </div>
                <div class="carousel-slide">
                    <img src="public/18db75ae-bb8c-4aae-ac41-990f808ea2f4.webp" alt="Wohnbereich">
                </div>
                <div class="carousel-slide">
                    <img src="public/37065752-4d69-4eef-85ed-d9082b7eb0d9.webp" alt="Moderne Küche">
                </div>
                <div class="carousel-slide">
                    <img src="public/6da71774-e965-42ab-a01e-f82b7fddacfa.webp" alt="Schlafzimmer">
                </div>
                <div class="carousel-slide">
                    <img src="public/978472ba-9dfe-43d0-8c9d-e063637ae973.webp" alt="Badezimmer">
                </div>
                <div class="carousel-slide">
                    <img src="public/a5223178-2c4d-4bda-b5ed-53b54dbdffbb.webp" alt="Terrasse">
                </div>
                <div class="carousel-slide">
                    <img src="public/a7bde4c8-ce8e-475d-a12a-6e489189b49a.webp" alt="Balkon">
                </div>
                <div class="carousel-slide">
                    <img src="public/b96f90b6-1b5e-4184-9680-cd76ec043905.webp" alt="Innenansicht">
                </div>
                <div class="carousel-slide">
                    <img src="public/c0880dce-0f69-4f22-aeef-f98eb606d930.webp" alt="Gebäudeansicht">
                </div>
                
                <button class="carousel-arrows prev" onclick="changeSlide(-1)">‹</button>
                <button class="carousel-arrows next" onclick="changeSlide(1)">›</button>
                
                <div class="carousel-nav">
                    <div class="nav-dot active" onclick="currentSlide(1)"></div>
                    <div class="nav-dot" onclick="currentSlide(2)"></div>
                    <div class="nav-dot" onclick="currentSlide(3)"></div>
                    <div class="nav-dot" onclick="currentSlide(4)"></div>
                    <div class="nav-dot" onclick="currentSlide(5)"></div>
                    <div class="nav-dot" onclick="currentSlide(6)"></div>
                    <div class="nav-dot" onclick="currentSlide(7)"></div>
                    <div class="nav-dot" onclick="currentSlide(8)"></div>
                    <div class="nav-dot" onclick="currentSlide(9)"></div>
                </div>
            </div>
        </div>
        
        <div class="property-overview">
            <div class="feature-item">
                <div class="feature-icon"><i data-lucide="home"></i></div>
                <div class="feature-value">96.6 m²</div>
                <div class="feature-label">Nettowohnfläche</div>
            </div>
            <div class="feature-item">
                <div class="feature-icon"><i data-lucide="door-open"></i></div>
                <div class="feature-value">3.5</div>
                <div class="feature-label">Zimmer</div>
            </div>
            <div class="feature-item">
                <div class="feature-icon"><i data-lucide="bath"></i></div>
                <div class="feature-value">2</div>
                <div class="feature-label">Badezimmer</div>
            </div>
            <div class="feature-item">
                <div class="feature-icon"><i data-lucide="sun"></i></div>
                <div class="feature-value">50.4 m²</div>
                <div class="feature-label">Terrasse</div>
            </div>
        </div>
        
        <div class="property-details">
            <h3><i data-lucide="building-2" style="width: 20px; height: 20px; vertical-align: text-bottom;"></i> Immobilienbeschreibung</h3>
            <p>Erleben Sie das Gefühl von zeitlosem Luxus und innovativem Design in Ihrer neuen 3,5-Zimmer-Penthouse-Wohnung im Herzen von Frenkendorf. Dieses einmalige Cubus-Modell bietet beste Aussichten mit modernstem Wohnkomfort und flexibler Raumaufteilung.</p>
            
            <div class="amenities-grid">
                <div class="amenity-item">
                    <i data-lucide="home" class="amenity-icon"></i>
                    <div class="amenity-content">Geräumige, lichtdurchflutete Wohn- und Essbereiche</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="chef-hat" class="amenity-icon"></i>
                    <div class="amenity-content">Offene, moderne Küche mit Induktionskochfeld</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="air-vent" class="amenity-icon"></i>
                    <div class="amenity-content">Dampfabzug und Kombi-Steamer</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="bed" class="amenity-icon"></i>
                    <div class="amenity-content">Zwei Schlafzimmer mit modernen Accessoires</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="sun" class="amenity-icon"></i>
                    <div class="amenity-content">50,4m² grosse Terrasse für Grillabende</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="move-vertical" class="amenity-icon"></i>
                    <div class="amenity-content">Lift im Gebäude</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="view" class="amenity-icon"></i>
                    <div class="amenity-content">Balkon zusätzlich zur Terrasse</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="leaf" class="amenity-icon"></i>
                    <div class="amenity-content">Wärmepumpe (nachhaltige Technologie)</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="blinds" class="amenity-icon"></i>
                    <div class="amenity-content">Elektrische Rafflamellenstoren</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="square" class="amenity-icon"></i>
                    <div class="amenity-content">Hochwertige Holz-Alu-Fenster</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="car" class="amenity-icon"></i>
                    <div class="amenity-content">Tiefgaragenplatz (inbegriffen)</div>
                </div>
                
                <div class="amenity-item">
                    <i data-lucide="warehouse" class="amenity-icon"></i>
                    <div class="amenity-content">Carport (inbegriffen)</div>
                </div>
            </div>
        </div>


        <div class="form-section">
            <div class="form-header">
                <h2></i> INTERESSE BEKUNDEN</h2>
                <p>Füllen Sie das Formular aus → Erhalten Sie sofort einen Anruf von Sarah</p>
            </div>

            <form method="POST" action="/submit">
                <div class="form-group">
                    <label for="prenom">Vorname *</label>
                    <input type="text" id="prenom" name="prenom" required 
                           placeholder="Ihr Vorname">
                </div>

                <div class="form-group">
                    <label for="nom">Nachname *</label>
                    <input type="text" id="nom" name="nom" required 
                           placeholder="Ihr Nachname">
                </div>

                <div class="form-group">
                    <label for="telephone">Telefonnummer *</label>
                    <input type="tel" id="telephone" name="telephone" required 
                           placeholder="+41764528399 oder 0764528399"
                           pattern="(\\+41|0)[0-9]{9}">
                </div>

                <div class="form-group">
                    <label for="email">E-Mail-Adresse *</label>
                    <input type="email" id="email" name="email" required 
                           placeholder="ihre.email@beispiel.com">
                </div>

                <div class="form-group">
                    <label for="budget">Ihr Budget *</label>
                    <select id="budget" name="budget" required>
                        <option value="">Wählen Sie Ihr Budget</option>
                        <option value="Bis CHF 500'000">Bis CHF 500'000</option>
                        <option value="CHF 500'000 - 800'000">CHF 500'000 - 800'000</option>
                        <option value="CHF 800'000 - 1'200'000">CHF 800'000 - 1'200'000</option>
                        <option value="CHF 1'200'000 - 2'000'000" selected>CHF 1'200'000 - 2'000'000</option>
                        <option value="CHF 2'000'000 - 3'000'000">CHF 2'000'000 - 3'000'000</option>
                        <option value="CHF 3'000'000+">CHF 3'000'000+</option>
                    </select>
                </div>

                <div class="warning-box" style="background-color: rgba(242, 248, 255, 0.8); border: 1px solid rgb(0, 32, 52); color: rgb(15, 15, 15);">
                    <p><strong><i data-lucide="phone" style="width: 16px; height: 16px; vertical-align: text-bottom;"></i> Bestätigung und Anruf</strong></p>
                    <p><i data-lucide="target" style="width: 16px; height: 16px; vertical-align: text-bottom;"></i> Nach dem Absenden erhalten Sie einen sofortigen Anruf von Sarah von Avendo AG.</p>
                    <p><i data-lucide="message-circle" style="width: 16px; height: 16px; vertical-align: text-bottom;"></i> Sarah spricht auf <strong>Schweizerdeutsch</strong> und fragt, ob Sie noch interessiert sind.</p>
                    <p><i data-lucide="clock" style="width: 16px; height: 16px; vertical-align: text-bottom;"></i> Der Anruf erfolgt innerhalb von 10 Sekunden nach dem Absenden.</p>
                </div>

                <button type="submit" class="submit-btn">
                    <i data-lucide="phone-call" style="width: 20px; height: 20px; vertical-align: text-bottom;"></i> INTERESSE BEKUNDEN & ANRUF ERHALTEN
                </button>
            </form>
        </div>
        
        <div style="text-align: center; padding: 40px 0; border-top: 1px solid #ddd; margin-top: 40px;">
            <div style="font-size: 1.5rem; font-weight: 600; color: #666; margin-bottom: 10px;">Demo provided by <a href="https://nextgen-voice.tech" target="_blank" style="color: #3498db; text-decoration: none;">nextgen-voice.tech</a></div>
        </div>
    </div>

    <script>
        // Carousel functionality
        let currentSlideIndex = 0;
        const slides = document.querySelectorAll('.carousel-slide');
        const dots = document.querySelectorAll('.nav-dot');
        
        function showSlide(index) {
            // Hide all slides
            slides.forEach(slide => slide.classList.remove('active'));
            dots.forEach(dot => dot.classList.remove('active'));
            
            // Show current slide
            slides[index].classList.add('active');
            dots[index].classList.add('active');
        }
        
        function changeSlide(direction) {
            currentSlideIndex += direction;
            
            if (currentSlideIndex >= slides.length) {
                currentSlideIndex = 0;
            } else if (currentSlideIndex < 0) {
                currentSlideIndex = slides.length - 1;
            }
            
            showSlide(currentSlideIndex);
        }
        
        function currentSlide(index) {
            currentSlideIndex = index - 1;
            showSlide(currentSlideIndex);
        }
        
        // Auto-slide every 5 seconds
        setInterval(() => {
            changeSlide(1);
        }, 5000);
        
        // Keyboard navigation
        document.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowLeft') {
                changeSlide(-1);
            } else if (e.key === 'ArrowRight') {
                changeSlide(1);
            }
        });

        // Form validation
        document.querySelector('form').addEventListener('submit', function(e) {
            const phone = document.getElementById('telephone').value;
            if (!phone.match(/(\\+41|0)[0-9]{9}/)) {
                alert('Ungültiges Telefonformat. Verwenden Sie +41XXXXXXXXX oder 0XXXXXXXXX');
                e.preventDefault();
                return false;
            }
            
            if (confirm('Interesse bestätigen?\\n\\nSie erhalten in wenigen Sekunden einen Anruf von Sarah unter der Nummer: ' + phone)) {
                // Loading anzeigen
                document.querySelector('.submit-btn').innerHTML = 'ANRUF WIRD EINGELEITET...';
                document.querySelector('.submit-btn').disabled = true;
                return true;
            } else {
                e.preventDefault();
                return false;
            }
        });
    </script>
    
    <!-- Initialiser les icônes Lucide -->
    <script>
        lucide.createIcons();
    </script>
</body>
</html>
"""

# Template de confirmation
CONFIRMATION_TEMPLATE = """
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Anruf Gestartet - Avendo AG</title>
    <link rel="icon" type="image/x-icon" href="/public/favicon.ico">
    <script src="https://unpkg.com/lucide@latest/dist/umd/lucide.js"></script>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
            text-align: center;
        }
        .container {
            background-color: white;
            padding: 40px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .success {
            color: #28a745;
            font-size: 24px;
            margin-bottom: 20px;
        }
        .error {
            color: #dc3545;
            font-size: 24px;
            margin-bottom: 20px;
        }
        .info-box {
            background-color: #e8f4fd;
            border: 1px solid #b3d9ff;
            padding: 20px;
            border-radius: 5px;
            margin: 20px 0;
        }
        .btn {
            background: linear-gradient(135deg, rgb(0, 194, 42), rgb(0, 220, 50));
            color: rgb(250, 250, 250);
            padding: 15px 30px;
            text-decoration: none;
            border-radius: 25px;
            display: inline-block;
            margin-top: 20px;
            font-weight: 600;
            transition: all 0.3s ease;
            box-shadow: 0 5px 15px rgba(0, 194, 42, 0.3);
        }
        
        .btn:hover {
            background: linear-gradient(135deg, rgb(0, 174, 37), rgb(0, 194, 42));
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(0, 194, 42, 0.4);
            text-decoration: none;
            color: rgb(250, 250, 250);
        }
    </style>
</head>
<body>
    <div class="container">
        {% if success %}
        <div class="success">
            <i data-lucide="phone-incoming" style="width: 32px; height: 32px; vertical-align: middle; margin-right: 10px;"></i>
            ANRUF ERFOLGREICH ERSTELLT!
        </div>
        
        <h2>
            <i data-lucide="phone-call" style="width: 24px; height: 24px; vertical-align: text-bottom; margin-right: 8px;"></i>
            Ihr Telefon wird jetzt klingeln
        </h2>
        
        <div class="info-box">
            <h3>
                <i data-lucide="clipboard-list" style="width: 20px; height: 20px; vertical-align: text-bottom; margin-right: 8px;"></i>
                An Sarah übermittelte Daten:
            </h3>
            <p>
                <i data-lucide="user" style="width: 16px; height: 16px; vertical-align: text-bottom; margin-right: 6px;"></i>
                <strong>Name:</strong> {{ form_data.prenom }} {{ form_data.nom }}
            </p>
            <p>
                <i data-lucide="phone" style="width: 16px; height: 16px; vertical-align: text-bottom; margin-right: 6px;"></i>
                <strong>Telefon:</strong> {{ form_data.telephone }}
            </p>
            <p>
                <i data-lucide="building" style="width: 16px; height: 16px; vertical-align: text-bottom; margin-right: 6px;"></i>
                <strong>Immobilie:</strong> 3.5 Zimmer Attika-Wohnung, Frenkendorf
            </p>
            <p>
                <i data-lucide="wallet" style="width: 16px; height: 16px; vertical-align: text-bottom; margin-right: 6px;"></i>
                <strong>Budget:</strong> {{ form_data.budget }}
            </p>
        </div>

        <div class="info-box">
            <h3>
                <i data-lucide="message-circle" style="width: 20px; height: 20px; vertical-align: text-bottom; margin-right: 8px;"></i>
                Sarah's Gesprächsablauf (auf Deutsch):
            </h3>
            <p>
                <i data-lucide="phone" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                1. "Guten Tag, hier ist Sarah von der Avendo AG."
            </p>
            <p>
                <i data-lucide="user-check" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                2. "Spreche ich mit {{ form_data.prenom }} {{ form_data.nom }}?"
            </p>
            <p>
                <i data-lucide="home" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                3. "Ich rufe Sie wegen der modernen 3.5-Zimmer Attika-Wohnung in Frenkendorf an..."
            </p>
            <p>
                <i data-lucide="heart" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                4. "Zunächst möchten wir wissen, ob Sie noch immer interessiert sind?"
            </p>
            <p>
                <i data-lucide="help-circle" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                5. "Haben Sie Fragen zur Immobilie?"
            </p>
            <p>
                <i data-lucide="calendar" style="width: 14px; height: 14px; vertical-align: text-bottom; margin-right: 6px;"></i>
                6. "Ich kann Ihnen folgende Besichtigungstermine anbieten: Montag den ersten September, Mittwoch den dritten September oder Freitag den fünften September."
            </p>
        </div>

        <p>
            <i style="width: 16px; height: 16px; vertical-align: text-bottom; margin-right: 6px;"></i>
            <strong>Anruf ID:</strong> {{ call_id }}
        </p>
        
        {% else %}
        <div class="error">ANRUF KONNTE NICHT ERSTELLT WERDEN</div>
        
        <div class="info-box">
            <h3>Mögliche Ursachen:</h3>
            <ul style="text-align: left;">
                <li>Agent avendo_outbound_caller.py nicht gestartet</li>
                <li>Azure/LiveKit Konfigurationsproblem</li>
                <li>Ungültige Telefonnummer</li>
                <li>Netzwerkproblem</li>
            </ul>
            
            <h3>Lösungen:</h3>
            <ol style="text-align: left;">
                <li>Überprüfen Sie, dass der Agent läuft: <code>python avendo_outbound_caller.py</code></li>
                <li>Warten Sie bis der Agent vollständig initialisiert ist</li>
                <li>Versuchen Sie eine neue Anfrage</li>
            </ol>
        </div>
        
        {% endif %}
        
        <a href="/" class="btn">
            <i style="width: 18px; height: 18px; vertical-align: text-bottom; margin-right: 6px;"></i>
            Neues Interesse bekunden
        </a>
    </div>
    
    {% if success %}
    <script>
        // Auto-refresh de la page toutes les 5 secondes pendant 1 minute
        let refreshCount = 0;
        const maxRefresh = 12; // 12 * 5s = 60s
        
        function autoRefresh() {
            refreshCount++;
            if (refreshCount <= maxRefresh) {
                setTimeout(() => {
                    console.log(`Refresh ${refreshCount}/${maxRefresh} - Appel en cours...`);
                    autoRefresh();
                }, 5000);
            }
        }
        
        // Démarrer le suivi
        autoRefresh();
        
        // Nachricht in der Konsole anzeigen
        console.log('Anruf wird verfolgt. Ihr Telefon sollte jetzt klingeln!');
    </script>
    {% endif %}
    
    <!-- Initialiser les icônes Lucide -->
    <script src="https://unpkg.com/lucide@latest/dist/umd/lucide.js"></script>
    <script>
        lucide.createIcons();
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    """Page d'accueil avec formulaire"""
    return render_template_string(HTML_TEMPLATE)

@app.route('/public/<filename>')
def uploaded_file(filename):
    """Servir les images depuis le dossier public"""
    return send_from_directory('public', filename)

@app.route('/submit', methods=['POST'])
def submit_form():
    """Traitement du formulaire et déclenchement de l'appel"""
    try:
        # Récupération des données du formulaire
        form_data = {
            'prenom': request.form.get('prenom', '').strip(),
            'nom': request.form.get('nom', '').strip(),
            'telephone': request.form.get('telephone', '').strip(),
            'budget': request.form.get('budget', '').strip(),
            'email': request.form.get('email', '').strip()
        }
        
        # Validation basique
        required_fields = ['prenom', 'nom', 'telephone', 'budget', 'email']
        missing_fields = [field for field in required_fields if not form_data[field]]
        
        if missing_fields:
            return jsonify({
                'error': f'Champs manquants: {", ".join(missing_fields)}'
            }), 400
        
        # Validation format téléphone
        import re
        if not re.match(r'(\+41|0)[0-9]{9}', form_data['telephone']):
            return jsonify({
                'error': 'Format de téléphone invalide'
            }), 400
        
        # Lancement de l'appel asynchrone
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(make_avendo_outbound_call(form_data))
            
            if result:
                return render_template_string(
                    CONFIRMATION_TEMPLATE, 
                    success=True, 
                    form_data=form_data, 
                    call_id=result.sip_call_id
                )
            else:
                return render_template_string(
                    CONFIRMATION_TEMPLATE, 
                    success=False, 
                    form_data=form_data
                )
        finally:
            loop.close()
            
    except Exception as e:
        print(f"❌ Erreur lors du traitement: {e}")
        return render_template_string(
            CONFIRMATION_TEMPLATE, 
            success=False, 
            form_data=form_data if 'form_data' in locals() else {}
        )

@app.route('/test')
def test():
    """Page de test simple"""
    return """
    <h1>🧪 Test Avendo AG</h1>
    <p>Interface web opérationnelle !</p>
    <a href="/">Retour au formulaire</a>
    """

if __name__ == '__main__':
    print("🌐 Avendo AG Webserver startet")
    print("🏠 Immobilienanzeige verfügbar unter: http://localhost:8080")
    print("🧪 Testseite verfügbar unter: http://localhost:8080/test")
    print("⚠️  Stellen Sie sicher, dass avendo_outbound_caller.py läuft!")
    
    app.run(debug=False, port=8080, host='0.0.0.0')