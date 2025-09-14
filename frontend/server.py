#!/usr/bin/env python3
"""
Serveur simple pour servir les fichiers statiques du frontend
Utilise le module http.server intégré de Python
"""

import http.server
import socketserver
import os
import sys
from pathlib import Path

class CORSHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Handler qui ajoute les headers CORS pour permettre les requêtes cross-origin"""
    
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        super().end_headers()
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

def run_server(port=8080, host='localhost'):
    """Lance le serveur HTTP simple"""
    
    # Changer vers le dossier frontend
    frontend_dir = Path(__file__).parent.absolute()
    os.chdir(frontend_dir)
    
    print(f"📁 Serveur web dans le dossier: {frontend_dir}")
    
    # Créer le serveur
    with socketserver.TCPServer((host, port), CORSHTTPRequestHandler) as httpd:
        print(f"🌐 Serveur frontend lancé sur http://{host}:{port}")
        print(f"🤖 Assurez-vous que l'API est lancée sur http://localhost:8000")
        print(f"⏹️  Appuyez sur Ctrl+C pour arrêter le serveur")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print(f"\n🛑 Serveur arrêté")

if __name__ == "__main__":
    # Paramètres par défaut
    port = 8080
    host = 'localhost'
    
    # Lecture des arguments de ligne de commande
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"❌ Port invalide: {sys.argv[1]}")
            sys.exit(1)
    
    if len(sys.argv) > 2:
        host = sys.argv[2]
    
    run_server(port, host)
