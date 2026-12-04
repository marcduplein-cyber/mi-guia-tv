import gzip
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

# Fuentes públicas de EPG TDT España
URLS_EPG = [
    "https://raw.githubusercontent.com/davidmuma/EPG_dobleM/master/guiatv.xml.gz",
    "https://www.tdtchannels.com/epg/TV.xml.gz",
]

# Canales que queremos buscar (palabras clave)
CANALES_BUSCADOS = {
    "21 · La 1": ["la 1", "tve 1", "tve1"],
    "22 · La 2": ["la 2", "tve 2", "tve2"],
    "35 · TV3": ["tv3"],
    "30 · Canal 33": ["33", "canal 33", "el 33"],
    "5 · Antena 3": ["antena 3", "antena3"],
    "11 · Cuatro": ["cuatro"],
    "38 · La Sexta": ["lasexta", "la sexta"],
    "20 · La 7": ["la séptima", "la 7", "la septima"],
    "39 · Neox": ["neox"],
    "40 · Nova": ["nova"],
    "3 · Atreseries": ["atreseries"],
    "32 · 13": ["trece", "13"],
    "12 · Dkiss": ["dkiss"],
    "7 · BeMad": ["be mad", "bemad"],
    "24 · Mega": ["mega"],
    "13 · DMAX": ["dmax"],
    "16 · Energy": ["energy"],
    "18 · FDF": ["fdf", "factoría de ficción"],
    "28 · Squirrel": ["squirrel"],
    "29 · Squirrel 2": ["squirrel 2"],
    "8 · Boing": ["boing"],
    "10 · Clan": ["clan"],
    "14 · Divinity": ["divinity"],
    "41 · TeleDeporte": ["tdp", "teledeporte"],
    "17 · Esports3": ["esports3", "esports 3"],
    "23 · La2Cat": ["la2cat", "la 2 cat"],
    "26 · RealMadridTV": ["realmadridTV", "Real madrid tv"],
    "31 · Ten": ["ten", "ten"],
    "36 · Tele5": ["tele 5", "telecinco", "tele cinco"],
    "37 · Veo7": ["veo 7", "veo7"],
}

def descargar_xml():
    for url in URLS_EPG:
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=20) as response:
                datos = response.read()
                if url.endswith(".gz"):
                    datos = gzip.decompress(datos)
                return ET.fromstring(datos)
        except Exception as e:
            print(f"Fallo con {url}: {e}")
    return None


def parsear_fecha(fecha_str):
    # Formato típico XMLTV: 20261203223000 +0100
    match = re.match(r"(\d{14})\s*([+-]\d{4})?", fecha_str.strip())
    if not match:
        return None
    dt = datetime.strptime(match.group(1), "%Y%m%d%H%M%S")
    tz_str = match.group(2)
    if tz_str:
        sign = 1 if tz_str[0] == "+" else -1
        hours = int(tz_str[1:3])
        minutes = int(tz_str[3:5])
        tz = timezone(timedelta(hours=sign * hours, minutes=sign * minutes))
        return dt.replace(tzinfo=tz).timestamp()
    return dt.replace(tzinfo=timezone.utc).timestamp()


def main():
    root = descargar_xml()
    if root is None:
        print("No se pudo descargar ninguna guía.")
        return

    # Mapear IDs del XML a nuestros 5 canales
    mapa_ids = {}
    for channel in root.findall("channel"):
        cid = channel.get("id", "")
        nombres = [
            dn.text.lower().strip()
            for dn in channel.findall("display-name")
            if dn.text
        ]
        nombres.append(cid.lower())

        for nombre_bonito, keywords in CANALES_BUSCADOS.items():
            if nombre_bonito not in mapa_ids.values():
                for kw in keywords:
                    if any(
                        kw == n
                        or n.startswith(kw + " ")
                        or n.startswith(kw + ".")
                        for n in nombres
                    ):
                        mapa_ids[cid] = nombre_bonito
                        break

    resultado = {k: [] for k in CANALES_BUSCADOS.keys()}

    for prog in root.findall("programme"):
        cid = prog.get("channel")
        if cid in mapa_ids:
            nombre_canal = mapa_ids[cid]
            start_ts = parsear_fecha(prog.get("start", ""))
            stop_ts = parsear_fecha(prog.get("stop", ""))
            titulo_el = prog.find("title")
            desc_el = prog.find("desc")

            if start_ts and stop_ts and titulo_el is not None:
                resultado[nombre_canal].append({
                    "titulo": titulo_el.text,
                    "descripcion": (
                        desc_el.text
                        if desc_el is not None and desc_el.text
                        else ""
                    ),
                    "inicio": start_ts,
                    "fin": stop_ts,
                })

    # Ordenar programas por hora de inicio
    for canal in resultado:
        resultado[canal].sort(key=lambda x: x["inicio"])

    salida = {
        "actualizado": datetime.now(timezone.utc).timestamp(),
        "canales": resultado,
    }

    with open("programacion.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    print("Guía generada con éxito.")


if __name__ == "__main__":
    main()
