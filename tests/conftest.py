"""Configuración de pytest: agrega el directorio ``api`` al path de importación."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
