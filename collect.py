# Bibliothèque pour télécharger une page ou un fichier sur Internet
import requests
# Bibliothèque pour faire des pauses (attendre quelques secondes)
import time
# Outils pour lire et écrire des dates et des heures, en heure UTC
from datetime import datetime, timezone
# Outil pour manipuler des dossiers et des chemins de fichiers
from pathlib import Path
# Bibliothèque pour écrire des fichiers CSV (tableaux)
import csv

# Adresse du fichier JSON du Grand Lyon : l'état de toutes les stations Vélo'v
URL = "https://download.data.grandlyon.com/files/rdata/jcd_jcdecaux.jcdvelov/station_status.json"

# Les colonnes du fichier CSV, dans cet ordre
COLUMNS = [
    "timestamp_utc",               # heure du relevé
    "station_id",                  # numéro de la station
    "mechanical_bikes_available",  # vélos mécaniques disponibles
    "electric_bikes_available",    # vélos électriques disponibles
    "bikes_out_of_service",        # vélos en panne
    "docks_available",             # places libres pour rendre un vélo
    "docks_out_of_service",        # places en panne
    "can_rent",                    # 1 si on peut louer un vélo, sinon 0
    "can_return",                  # 1 si on peut rendre un vélo, sinon 0
    "last_reported_utc",           # dernière fois que la station a envoyé ses infos
]

# On essaie de télécharger jusqu'à 3 fois (essais numéro 0, 1 et 2)
for attempt in range(3):
    # On tente le téléchargement
    try:
        # On télécharge, en attendant au maximum 30 secondes
        reponse = requests.get(URL, timeout=30)
        # Si le serveur répond par une erreur (401, 500...), on la déclenche
        reponse.raise_for_status()
        # Le téléchargement a marché : on sort de la boucle
        break
    # Si le téléchargement a raté (serveur lent, coupure, erreur...)
    except requests.RequestException:
        # Si c'était le 3e essai, on abandonne et on affiche l'erreur
        if attempt == 2:
            raise
        # Sinon on attend 10 secondes avant de réessayer
        time.sleep(10)

# On transforme la réponse JSON en dictionnaire Python
content = reponse.json()

# On récupère la liste de toutes les stations
stations = content["data"]["stations"]

# Liste vide qui va recevoir les stations en service
stations_active = []

# Pour chaque station de la liste
for station in stations:
    # Si la station est installée (en service)
    if station["is_installed"]:
        # On la garde
        stations_active.append(station)


# Fonction qui compte les vélos d'un type (mécanique ou électrique) dans une station
def count_bikes(station, bike_type):
    # On regarde chaque type de vélo présent dans la station
    for vehicle in station["vehicle_types_available"]:
        # Si c'est le type qu'on cherche
        if vehicle["vehicle_type_id"] == bike_type:
            # On renvoie le nombre de vélos de ce type
            return vehicle["count"]
    # Si le type n'est pas trouvé, il y en a 0
    return 0


# Fonction qui transforme un nombre de secondes en date lisible (heure UTC)
def to_utc(secondes):
    # Exemple de résultat : 2026-12-25T06:00:00Z
    return datetime.fromtimestamp(secondes, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Fonction qui transforme une station en une ligne du fichier CSV
def station_to_row(station, timestamp_utc):
    # On renvoie un dictionnaire : nom de colonne -> valeur
    return {
        "timestamp_utc": timestamp_utc,                                  # heure du relevé
        "station_id": station["station_id"],                             # numéro de la station
        "mechanical_bikes_available": count_bikes(station, "mechanical"),  # vélos mécaniques
        "electric_bikes_available": count_bikes(station, "electrical"),    # vélos électriques
        "bikes_out_of_service": station["num_bikes_disabled"],           # vélos en panne
        "docks_available": station["num_docks_available"],               # places libres
        "docks_out_of_service": station["num_docks_disabled"],           # places en panne
        "can_rent": int(station["is_renting"]),                          # True/False devient 1/0
        "can_return": int(station["is_returning"]),                      # True/False devient 1/0
        "last_reported_utc": to_utc(station["last_reported"]),           # date lisible
    }

# L'heure actuelle en UTC : c'est l'heure du relevé
timestamp_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# On fabrique une ligne pour chaque station en service
rows = [station_to_row(station, timestamp_utc) for station in stations_active]

# Le dossier où sont rangés les fichiers CSV
DATA_FOLDER = Path("data")
# Le fichier du jour, par exemple data/2026-12-25.csv
file_path = DATA_FOLDER / f"{timestamp_utc[:10]}.csv"
# On crée le dossier data s'il n'existe pas encore
DATA_FOLDER.mkdir(exist_ok=True)
# On note si le fichier du jour n'existe pas encore (premier relevé du jour)
is_new_file = not file_path.exists()
# On ouvre le fichier en mode "a" : on ajoute à la fin sans rien effacer
with open(file_path, "a", newline="", encoding="utf-8") as csv_file:
    # Outil qui écrit des dictionnaires comme lignes CSV
    writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
    # Si c'est un nouveau fichier
    if is_new_file:
        # On écrit d'abord la ligne des noms de colonnes
        writer.writeheader()
    # On écrit toutes les lignes des stations
    writer.writerows(rows)

# On affiche un message dans le journal de GitHub Actions
print(f"{timestamp_utc}: {len(rows)} stations saved to {file_path}")
