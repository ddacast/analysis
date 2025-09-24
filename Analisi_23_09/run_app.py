# run_app.py (mettilo nella stessa cartella che contiene la cartella Analisi_23_09)
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))  # avvia dal root del progetto

from Analisi_23_09.app import run
if __name__ == "__main__":
    run()
